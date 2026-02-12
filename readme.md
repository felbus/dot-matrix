# iDotMatrix Client (Mac)

Python client for iDotMatrix 32x32 pixel displays over Bluetooth.

**Python version:** 3.11.9

**Important:** Make sure nothing else is connected to the iDotMatrix display (phone app, other BLE clients, etc.) or the connection will fail.

## Install Requirements

```bash
source py/bin/activate
pip install -r requirements.txt
```

## set_text2.py

Renders text as a clean image and sends it to the display over Bluetooth. Short text is sent as a static centered image; longer text automatically scrolls as a GIF.

Uses a built-in 5x7 pixel font by default, with an optional TrueType mode.

```bash
# Basic usage
python3 set_text2.py "Hello"

# Colored text (R-G-B)
python3 set_text2.py "Alert!" --color 255-0-0

# Slower scroll speed (ms per frame, default 100)
python3 set_text2.py "Long scrolling message" --speed 150

# TrueType font instead of pixel font
python3 set_text2.py "Fancy" --truetype --font-size 12

# Preview locally without sending to device
python3 set_text2.py "Test" --preview
```

**Options:**

| Flag | Description | Default |
|------|-------------|---------|
| `--color` | Text color as `R-G-B` | `255-255-255` (white) |
| `--speed` | Scroll speed in ms per frame | `100` |
| `--truetype` | Use TrueType font | off (pixel font) |
| `--font-size` | Font size for TrueType mode | `10` |
| `--address` | Device BLE address | hardcoded default |
| `--preview` | Save preview image/gif to disk | off |

## calendar_daemon.py

Long-running daemon that polls Google Calendar and displays meeting alerts on the iDotMatrix with tiered urgency colors:

- **Green** (5-10 min out) — meeting name in green text
- **Orange** (1-5 min out) — meeting name in orange text
- **Red** (<1 min / just started) — white text on red background

When no meetings are upcoming, it displays a background image (`bits.png` by default).

Requires Google Calendar API credentials (`credentials.json` and `token.json`). On first run, it will open a browser for OAuth authentication.

```bash
# Start the daemon
python3 calendar_daemon.py

# With a specific device address
python3 calendar_daemon.py --address <BLE_ADDRESS>

# With a custom background image
python3 calendar_daemon.py --background my_image.png
```

**Options:**

| Flag | Description | Default |
|------|-------------|---------|
| `--address` | Device BLE address | `IDOTMATRIX_ADDRESS` env var or hardcoded default |
| `--background` | Path to idle background image | `bits.png` |

The daemon checks every 5 minutes when idle and every 30 seconds when there's an active alert. It only re-sends to the display when the alert state changes.
