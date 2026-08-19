# BeeWi Lightbulb Controller

A command-line controller and Bluetooth Low Energy (BLE) discovery tool for
BeeWi BBL-series bulbs, including the BBL227.

## Requirements

- Windows with Bluetooth support
- Python 3.10 or newer
- A BeeWi-compatible bulb nearby

## Installation

Create and activate a virtual environment, then install the project:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

For linting and tests, install the development extras instead:

```powershell
python -m pip install -r requirements-dev.txt
```

## Configure the bulb address

Set `ADDRESS` near the top of `beewi.py` to the Bluetooth address of your
bulb. Use the scanner first if you need to discover it.

## Usage

Run the controller from a source checkout:

```powershell
python beewi.py on
python beewi.py brightness 50
python beewi.py color purple
python beewi.py rgb 255 100 0
python beewi.py white --warmth 70 --brightness 50
python beewi.py status
```

Once installed, the same commands are available through the `beewi` command:

```powershell
beewi colors
beewi toggle
```

Discover nearby compatible bulbs:

```powershell
python ble_scanner.py
# or, after installation
beewi-scan
```

## Development

```powershell
python -m pytest
python -m ruff check .
```

The tests only cover logic that does not require Bluetooth hardware.
