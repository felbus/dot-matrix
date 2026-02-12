"""Find, connect to, and send a test message to an iDotMatrix device."""
import asyncio
import subprocess
import sys
from bleak import BleakClient, BleakScanner

DEVICE_NAME_PREFIX = "IDM-"
KNOWN_ADDRESS = "09F88510-9A7E-9BC5-24DC-FC0F782ECA50"


async def find_device(attempt=1):
    """Scan for the device by known address or name prefix."""
    print(f"  Scanning for device (attempt {attempt})...")
    device = await BleakScanner.find_device_by_address(KNOWN_ADDRESS, timeout=10)
    if device:
        return device

    # fallback: scan for any IDM- device
    devices = await BleakScanner.discover(timeout=10, return_adv=True)
    for key, (dev, adv) in devices.items():
        if adv.local_name and adv.local_name.startswith(DEVICE_NAME_PREFIX):
            return dev
    return None


async def reset_bluetooth():
    """Restart the macOS Bluetooth daemon to clear stale state."""
    print("  Resetting Bluetooth daemon (your devices will reconnect)...")
    subprocess.run(["sudo", "pkill", "bluetoothd"], capture_output=True)
    await asyncio.sleep(3)


async def main():
    device = None

    # Attempt 1: scan directly
    print("\nStep 1: Looking for iDotMatrix device...")
    device = await find_device(attempt=1)

    # Attempt 2: reset bluetooth and retry
    if not device:
        print("\nStep 2: Device not found. Resetting Bluetooth daemon...")
        await reset_bluetooth()
        device = await find_device(attempt=2)

    # Attempt 3: one more try with longer wait
    if not device:
        print("\nStep 3: Still not found. Waiting a bit longer...")
        await asyncio.sleep(5)
        device = await find_device(attempt=3)

    if not device:
        print("\nFailed: Could not find the device after 3 attempts.")
        print("Make sure the display is powered on and nearby.")
        sys.exit(1)

    print(f"\nFound: {device.name or device.address}")
    print("Connecting...")

    try:
        async with BleakClient(device, timeout=15) as client:
            print(f"Connected: {client.is_connected}")

            # Show services to confirm it's an iDotMatrix device
            has_idm = False
            for service in client.services:
                for char in service.characteristics:
                    if "fa02" in char.uuid or "fa03" in char.uuid:
                        has_idm = True
            if has_idm:
                print("Confirmed iDotMatrix device!")
            else:
                print("Warning: connected but iDotMatrix services not found.")

            # Send a test text command via the idotmatrix library
            print("Sending test text...")
            from idotmatrix import Text
            await Text().setMode(
                text="Hello from Mac",
                font_size=16,
                text_mode=1,
                speed=95,
                text_color_mode=1,
                text_color=(255, 255, 255),
                text_bg_mode=0,
                text_bg_color=(0, 0, 0),
            )
            print("\nSuccess! Text sent to device.")
            print("Keeping connection alive. Press Ctrl+C to disconnect.")
            while True:
                await asyncio.sleep(1)

    except asyncio.TimeoutError:
        print("Connection timed out. The device may have stopped advertising.")
    except KeyboardInterrupt:
        print("\nDisconnected.")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    asyncio.run(main())
