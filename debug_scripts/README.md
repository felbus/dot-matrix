# Debug Scripts

Utility scripts for troubleshooting Bluetooth connectivity and testing the iDotMatrix display.

Run all scripts from the project root with the virtual environment activated:

```bash
source py/bin/activate
```

**Important:** Make sure nothing else is connected to the iDotMatrix display (phone app, other BLE clients, etc.) or the connection will fail.

## scan_all_ble.py

Scans for all nearby Bluetooth Low Energy devices for 30 seconds and prints their address, RSSI signal strength, and name. Useful for confirming the display is powered on and discoverable.

```bash
python3 Debug_Scripts/scan_all_ble.py
```

## test_connect.py

Connects to the iDotMatrix by address and lists all BLE services and characteristics. Confirms the device is reachable and responding. Stays connected until you press Ctrl+C.

```bash
python3 Debug_Scripts/test_connect.py
```

## connect.py

Full connection test: scans for the device (by address or name prefix), connects, verifies iDotMatrix services are present, and sends a test text message using the `idotmatrix` library. If the first scan fails, it resets the macOS Bluetooth daemon and retries (may prompt for sudo password).

```bash
python3 Debug_Scripts/connect.py
```

## test_image.py

Sends a PNG image to the display. Resizes to 32x32 if needed. Useful for testing that image upload and BLE chunking work correctly.

```bash
python3 Debug_Scripts/test_image.py <image_path>
```
