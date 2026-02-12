# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Python client for iDotMatrix 32x32 LED pixel displays over Bluetooth (BLE). Two main entry points: `set_text2.py` for one-shot text display and `calendar_daemon.py` for continuous Google Calendar alerts. Debug/troubleshooting scripts live in `Debug_Scripts/`.

## Setup

Python 3.11.9 with a virtualenv named `py`:

```bash
source py/bin/activate
pip install -r requirements.txt
```

No automated tests, linting, or formatting tools are configured.

## Running

```bash
# Send text to the display
python3 set_text2.py "Hello"
python3 set_text2.py "Alert!" --color 255-0-0
python3 set_text2.py "Test" --preview    # save to disk instead of sending

# Start the calendar daemon
python3 calendar_daemon.py
python3 calendar_daemon.py --address <BLE_ADDRESS> --background my_bg.png
```

The device address defaults to a hardcoded UUID. Override with `--address` or `IDOTMATRIX_ADDRESS` env var. Nothing else can be connected to the display (phone app, etc.) or BLE will fail.

## Architecture

```
calendar_daemon.py  →  google_calendar.py   (OAuth + Calendar API)
                    →  set_text2.py          (text rendering + BLE send)
                    →  bleak                 (BLE transport)

set_text2.py        →  bleak                 (standalone CLI, no other local deps)

google_calendar.py  →  google-auth/oauthlib  (standalone OAuth wrapper)
```

**set_text2.py** — Renders text to a PIL Image using a built-in 5x7 pixel font (or optional TrueType via `fonts/Rain-DRM3.otf`). If the text fits in 32px, sends a static PNG; if wider, generates a scrolling GIF. Handles the raw BLE protocol: chunking payloads at 4096 bytes, respecting MTU, writing to GATT characteristic `0000fa02`.

**calendar_daemon.py** — Synchronous polling loop that calls `asyncio.run()` per BLE operation. Queries Google Calendar for events in a [-5min, +10min] window and picks the most urgent one. Tiered alert colors: green (5-10min), orange (1-5min), red (<1min/started). Shows `bits.png` background when idle. Caches display state to avoid redundant BLE sends. Checks every 5min idle / 30sec during alerts.

**google_calendar.py** — OAuth 2.0 wrapper. Reads `credentials.json`, caches tokens in `token.json`. First run opens a browser for auth. Exports `authenticate()` used by the daemon.

## BLE Protocol Details

- Write characteristic: `0000fa02-0000-1000-8000-00805f9b34fb`
- Image upload: header `[total_len(2), 0, 0, chunk_flag, png_len(4)]` + PNG data in 4096-byte chunks
- GIF upload: 16-byte header with file length + CRC32 checksum, then chunked data
- Image mode reset sequence: write `[5,0,4,1,0]` then `[5,0,4,1,1]` before sending images
- Chunk flag: `0x00` for first chunk, `0x02` for subsequent

## Key Dependencies

- `bleak` — BLE communication (macOS CoreBluetooth via pyobjc)
- `pillow` — image/GIF rendering
- `google-api-python-client` + `google-auth-oauthlib` — Calendar API
- `idotmatrix==0.0.9` — pinned; not directly used by current code but installed

## Files

- `credentials.json` / `token.json` — Google OAuth (gitignored, must exist locally)
- `bits.png` — idle background image for the daemon
- `fonts/Rain-DRM3.otf` — optional TrueType font (SIL licensed)
- `Debug_Scripts/` — BLE scanning, connection testing, image upload testing
