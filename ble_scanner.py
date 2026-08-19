"""
Discover BeeWi BLE light bulbs and print detailed information.

Requirements:
    pip install bleak

Run:
    python discover_beewi.py

What it does:
1. Scans nearby BLE devices.
2. Connects to each candidate.
3. Checks for BeeWi-specific GATT services/characteristics.
4. Reads model/manufacturer/firmware information when available.
5. Prints the complete GATT service tree.

This was written for BeeWi BBL-series bulbs such as the BBL227.
"""

import asyncio
from typing import Optional
from bleak import BleakClient, BleakScanner, BLEDevice


BEEWI_SERVICE_UUID = "a8b3fff0-4834-4051-89d0-3de95cddd318"

CONTROL_UUID = "a8b3fff1-4834-4051-89d0-3de95cddd318"
STATUS_UUID = "a8b3fff2-4834-4051-89d0-3de95cddd318"

MODEL_UUID = "00002a24-0000-1000-8000-00805f9b34fb"
SERIAL_UUID = "00002a25-0000-1000-8000-00805f9b34fb"
FIRMWARE_UUID = "00002a26-0000-1000-8000-00805f9b34fb"
HARDWARE_UUID = "00002a27-0000-1000-8000-00805f9b34fb"
SOFTWARE_UUID = "00002a28-0000-1000-8000-00805f9b34fb"
MANUFACTURER_UUID = "00002a29-0000-1000-8000-00805f9b34fb"

DEVICE_TYPE_UUID = "a8b3ffe1-4834-4051-89d0-3de95cddd318"
PAIRED_STATE_UUID = "a8b3ffe2-4834-4051-89d0-3de95cddd318"


async def read_text(client: BleakClient, uuid: str) -> Optional[str]:
    try:
        data = await client.read_gatt_char(uuid)
        return data.decode("utf-8", errors="replace").rstrip("\x00").strip()
    except Exception:
        return None


def _get_all_characteristic_uuids(client: BleakClient) -> set[str]:
    return {
        characteristic.uuid.lower()
        for service in client.services
        for characteristic in service.characteristics
    }


def get_all_service_uuids(client: BleakClient) -> set[str]:
    return {
        service.uuid.lower()
        for service in client.services
    }


async def _identify_beewi(client: BleakClient) -> tuple[str, list[str], str, str]:
    services = get_all_service_uuids(client)
    characteristics = _get_all_characteristic_uuids(client)

    score = 0
    reasons = []

    if BEEWI_SERVICE_UUID in services:
        score += 3
        reasons.append("BeeWi proprietary service found")

    if CONTROL_UUID in characteristics:
        score += 2
        reasons.append("BeeWi control characteristic found")

    if STATUS_UUID in characteristics:
        score += 2
        reasons.append("BeeWi status characteristic found")

    model = await read_text(client, MODEL_UUID)
    manufacturer = await read_text(client, MANUFACTURER_UUID)

    if model and model.lower().startswith("beewi"):
        score += 3
        reasons.append(f"Model identifies as {model}")

    if manufacturer and manufacturer.lower() == "voxland":
        score += 1
        reasons.append("Manufacturer is Voxland")

    if score >= 8:
        confidence = "DEFINITE"
    elif score >= 5:
        confidence = "PROBABLE"
    elif score >= 3:
        confidence = "POSSIBLE"
    else:
        confidence = "NO"

    return confidence, reasons, model, manufacturer


async def _get_device_information(client: BleakClient) -> dict[str, str]:
    print("\nDevice information")
    print("------------------")

    fields = [
        ("Serial", SERIAL_UUID),
        ("Firmware", FIRMWARE_UUID),
        ("Hardware", HARDWARE_UUID),
        ("Software", SOFTWARE_UUID),
    ]

    available_fields = {
        char.uuid.lower()
        for service in client.services
        for char in service.characteristics
    }
    device_information = {}
    for name, uuid in fields:
        if uuid in available_fields:
            value = await read_text(client, uuid)

            if value:
                print(f"{name:13}: {value}")
                device_information[name] = value
    beewi_information = await _get_beewi_information(client, available_fields)
    device_information.update(beewi_information)

    return device_information


async def _get_beewi_information(client: BleakClient, available_fields: set[str]):
    print("\nBeeWi-specific information")
    print("--------------------------")
    
    beewi_information = {}
    if STATUS_UUID in available_fields:
        status_raw = await client.read_gatt_char(STATUS_UUID)
        status = _decode_status(status_raw)
        beewi_information["Status"] = status
    if DEVICE_TYPE_UUID in available_fields:
        device_type_raw = await client.read_gatt_char(DEVICE_TYPE_UUID)
        if not device_type_raw:
            device_type = "unknown"
        else:
            device_type = "BeeWi Smart LED bulb" if device_type_raw[0] == 0x06 else f"Unknown device type ({device_type_raw[0]})"
        beewi_information["Device type"] = device_type
    if PAIRED_STATE_UUID in available_fields:
        paired_state_raw = await client.read_gatt_char(PAIRED_STATE_UUID)
        if not paired_state_raw:
            paired_state = "unknown"
        else:
            paired_state = "paired" if paired_state_raw[0] else "not paired"
        beewi_information["Paired state"] = paired_state
    return beewi_information

def _decode_status(data: bytearray):
    if len(data) < 5:
        raise ValueError(f"Unexpected status length: {len(data)}")

    power = data[0] == 1

    mode_temp = data[1] & 0x0F
    brightness_raw = (data[1] & 0xF0) >> 4

    is_white = 0x02 <= mode_temp <= 0x0B

    brightness = None
    if brightness_raw >= 2:
        brightness = min(100, (brightness_raw - 1) * 10)

    result = {
        "power": power,
        "mode": "white" if is_white else "color",
        "brightness": brightness,
    }

    if is_white:
        result["warmth"] = min(100, (mode_temp - 1) * 10)
    else:
        result["rgb"] = {
            "red": data[2],
            "green": data[3],
            "blue": data[4],
        }

    return result

    
async def _inspect_device(device: BLEDevice) -> dict[str, str]:
    print("\n" + "=" * 70)
    print(f"Device:  {device.name or '<unknown>'}")
    print(f"Address: {device.address}")

    try:
        async with BleakClient(device, timeout=10.0) as client:
            print("Connected: yes")

            confidence, reasons, model, manufacturer = await _identify_beewi(client)

            print(f"\nBeeWi identification: {confidence}")

            for reason in reasons:
                print(f"  - {reason}")

            if confidence == "NO":
                return None

            device_information = await _get_device_information(client)

            return {
                "device": device,
                "confidence": confidence,
                "model": model,
                "manufacturer": manufacturer,
                "device_information": device_information,
            }

    except Exception as e:
        print(f"Connection failed: {e}")
        return None


async def discover_devices() -> list[dict]:
    print("Scanning for BLE devices for 10 seconds...\n")

    devices = await BleakScanner.discover(timeout=10.0)

    print(f"Found {len(devices)} BLE devices: {devices}")

    found_beewi_bulbs: list[dict] = []

    for device in devices:
        result = await _inspect_device(device)

        if result is not None:
            found_beewi_bulbs.append(result)

    print("\n" + "=" * 70)

    if not found_beewi_bulbs:
        print("No BeeWi bulbs found.")
    
    else:
        print(f"Found {len(found_beewi_bulbs)} BeeWi device(s):")

        for device in found_beewi_bulbs:
            print(
                f"  {device['address']} "
                f"{device['name'] or '<unknown>'} "
                f"[{device['confidence']}]"
            )
    return found_beewi_bulbs

async def main():
    devices = await discover_devices()



if __name__ == "__main__":
    asyncio.run(main())