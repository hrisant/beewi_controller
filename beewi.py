"""
BeeWi BBL227 command-line controller for Windows.

Requirements:
    pip install bleak

Examples:
    python beewi.py on
    python beewi.py off
    python beewi.py toggle

    python beewi.py brightness 50

    python beewi.py color red
    python beewi.py color orange
    python beewi.py color purple

    python beewi.py rgb 255 100 0

    python beewi.py white
    python beewi.py warmth 70
    python beewi.py white --warmth 70 --brightness 50

    python beewi.py colors
    python beewi.py status

Notes:
- Brightness is entered as 0-100%.
- Warmth is entered as 0-100%:
      0   = cold white
      100 = warm white
- RGB values are 0-255 for red, green and blue.
- Named colors are just convenient RGB presets.
"""

import argparse
import asyncio
import sys

from bleak import BleakClient

ADDRESS = "C4:BE:84:DD:B4:B6"

CONTROL_UUID = "a8b3fff1-4834-4051-89d0-3de95cddd318"
STATUS_UUID = "a8b3fff2-4834-4051-89d0-3de95cddd318"


COLORS = {
    "red":       (255, 0, 0),
    "green":     (0, 255, 0),
    "blue":      (0, 0, 255),
    "yellow":    (255, 255, 0),
    "orange":    (255, 100, 0),
    "purple":    (128, 0, 255),
    "pink":      (255, 50, 120),
    "cyan":      (0, 255, 255),
    "turquoise": (0, 180, 180),
    "lime":      (120, 255, 0),
}


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def frame(*payload):
    """
    BeeWi command frame:
        55 <payload...> 0D 0A
    """
    return bytes([0x55, *payload, 0x0D, 0x0A])


def brightness_level(percent):
    """
    Convert user-friendly 0-100% brightness
    to the BeeWi bulb's discrete internal levels.
    """
    percent = clamp(percent, 0, 100)

    if percent == 0:
        return 0x02

    step = round(percent / 10)
    step = clamp(step, 1, 10)

    return step + 1


def warmth_level(percent):
    """
    Convert user-friendly warmth:
        0   = cold white
        100 = warm white

    to the bulb's discrete internal levels.
    """
    percent = clamp(percent, 0, 100)

    if percent == 0:
        return 0x02

    step = round(percent / 10)
    step = clamp(step, 1, 10)

    return step + 1


async def write_command(client, command):
    await client.write_gatt_char(
        CONTROL_UUID,
        command,
        response=True,
    )


async def read_status(client):
    data = await client.read_gatt_char(STATUS_UUID)

    if len(data) < 5:
        print("Unexpected status:", data.hex(" "))
        return

    power = bool(data[0])

    mode_temp = data[1] & 0x0F
    brightness_raw = (data[1] & 0xF0) >> 4

    is_white = 0x02 <= mode_temp <= 0x0B

    if brightness_raw >= 2:
        brightness = round((brightness_raw - 1) * 10)
        brightness = clamp(brightness, 0, 100)
    else:
        brightness = 0

    if is_white:
        warmth = round((mode_temp - 1) * 10)
        warmth = clamp(warmth, 0, 100)
    else:
        warmth = None

    r, g, b = data[2], data[3], data[4]

    print(f"Power:      {'ON' if power else 'OFF'}")
    print(f"Mode:       {'WHITE' if is_white else 'COLOR'}")
    print(f"Brightness: {brightness}%")

    if is_white:
        print(f"Warmth:     {warmth}%")
    else:
        print(f"RGB:        {r}, {g}, {b}")

    print(f"Raw:        {data.hex(' ')}")


def show_colors():
    print("Available color presets:\n")

    for name, (r, g, b) in COLORS.items():
        print(f"  {name:10} RGB({r:3}, {g:3}, {b:3})")


async def execute(args):
    if args.command == "colors":
        show_colors()
        return

    print(f"Connecting to BeeWi at {ADDRESS}...")

    async with BleakClient(ADDRESS, timeout=20.0) as client:
        if not client.is_connected:
            raise RuntimeError("Could not connect to bulb")

        if args.command == "on":
            await write_command(
                client,
                frame(0x10, 0x01),
            )
            print("Light ON")

        elif args.command == "off":
            await write_command(
                client,
                frame(0x10, 0x00),
            )
            print("Light OFF")

        elif args.command == "toggle":
            status = await client.read_gatt_char(STATUS_UUID)

            if status[0]:
                await write_command(
                    client,
                    frame(0x10, 0x00),
                )
                print("Light OFF")
            else:
                await write_command(
                    client,
                    frame(0x10, 0x01),
                )
                print("Light ON")

        elif args.command == "brightness":
            level = brightness_level(args.percent)

            await write_command(
                client,
                frame(0x12, level),
            )

            print(
                f"Brightness set to approximately "
                f"{args.percent}%"
            )

        elif args.command == "color":
            name = args.name.lower()

            if name not in COLORS:
                available = ", ".join(COLORS.keys())
                raise ValueError(
                    f"Unknown color '{name}'. "
                    f"Available colors: {available}"
                )

            r, g, b = COLORS[name]

            await write_command(
                client,
                frame(0x13, r, g, b),
            )

            print(
                f"Color set to {name}: "
                f"RGB({r}, {g}, {b})"
            )

        elif args.command == "rgb":
            r = clamp(args.red, 0, 255)
            g = clamp(args.green, 0, 255)
            b = clamp(args.blue, 0, 255)

            await write_command(
                client,
                frame(0x13, r, g, b),
            )

            print(
                f"Color set to RGB({r}, {g}, {b})"
            )

        elif args.command == "white":
            # Switch to white mode.
            await write_command(
                client,
                frame(0x14, 0x80, 0x80, 0x80),
            )

            if args.warmth is not None:
                level = warmth_level(args.warmth)

                await asyncio.sleep(0.1)

                await write_command(
                    client,
                    frame(0x11, level),
                )

            if args.brightness is not None:
                level = brightness_level(args.brightness)

                await asyncio.sleep(0.1)

                await write_command(
                    client,
                    frame(0x12, level),
                )

            message = "White mode"

            if args.warmth is not None:
                message += f", warmth {args.warmth}%"

            if args.brightness is not None:
                message += f", brightness {args.brightness}%"

            print(message)

        elif args.command == "warmth":
            # Make sure the bulb is in white mode first.
            await write_command(
                client,
                frame(0x14, 0x80, 0x80, 0x80),
            )

            await asyncio.sleep(0.1)

            level = warmth_level(args.percent)

            await write_command(
                client,
                frame(0x11, level),
            )

            print(
                f"White warmth set to approximately "
                f"{args.percent}% "
                f"(0=cold, 100=warm)"
            )

        elif args.command == "status":
            await read_status(client)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="beewi",
        description="Control a BeeWi BBL227 smart bulb over Bluetooth.",
    )

    sub = parser.add_subparsers(
        dest="command",
        required=True,
    )

    sub.add_parser(
        "on",
        help="Turn the bulb on",
    )

    sub.add_parser(
        "off",
        help="Turn the bulb off",
    )

    sub.add_parser(
        "toggle",
        help="Toggle the bulb on/off",
    )

    sub.add_parser(
        "status",
        help="Show current bulb state",
    )

    sub.add_parser(
        "colors",
        help="Show available named color presets",
    )

    p = sub.add_parser(
        "brightness",
        help="Set brightness from 0 to 100",
    )

    p.add_argument(
        "percent",
        type=int,
        choices=range(0, 101),
        metavar="0-100",
    )

    p = sub.add_parser(
        "color",
        help="Set a named color preset",
    )

    p.add_argument(
        "name",
        help="Color name, e.g. red, orange, purple",
    )

    p = sub.add_parser(
        "rgb",
        help="Set a custom RGB color",
    )

    p.add_argument(
        "red",
        type=int,
        choices=range(0, 256),
        metavar="R",
    )

    p.add_argument(
        "green",
        type=int,
        choices=range(0, 256),
        metavar="G",
    )

    p.add_argument(
        "blue",
        type=int,
        choices=range(0, 256),
        metavar="B",
    )

    p = sub.add_parser(
        "white",
        help="Switch to white mode",
    )

    p.add_argument(
        "--warmth",
        type=int,
        choices=range(0, 101),
        metavar="0-100",
        help="0=cold white, 100=warm white",
    )

    p.add_argument(
        "--brightness",
        type=int,
        choices=range(0, 101),
        metavar="0-100",
        help="Brightness percentage",
    )

    p = sub.add_parser(
        "warmth",
        help="Set white warmth from 0 to 100",
    )

    p.add_argument(
        "percent",
        type=int,
        choices=range(0, 101),
        metavar="0-100",
    )

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    try:
        asyncio.run(execute(args))
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
