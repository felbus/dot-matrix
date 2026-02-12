"""Test BLE connection to iDotMatrix device."""
import asyncio
from bleak import BleakClient, BleakScanner

ADDRESS = "09F88510-9A7E-9BC5-24DC-FC0F782ECA50"


async def main():
    print(f"Scanning for device {ADDRESS}...")
    device = await BleakScanner.find_device_by_address(ADDRESS, timeout=10)
    if not device:
        print("Device not found. Is Bluetooth on? Is the display powered?")
        return

    print(f"Found: {device.name}")
    print("Connecting (10s timeout)...")

    try:
        async with BleakClient(device, timeout=10) as client:
            print(f"Connected: {client.is_connected}")
            print("Services:")
            for service in client.services:
                for char in service.characteristics:
                    print(f"  {char.uuid}  {char.properties}")
            print("\nConnection works! Press Ctrl+C to disconnect.")
            while True:
                await asyncio.sleep(1)
    except asyncio.TimeoutError:
        print("Connection timed out.")
    except Exception as e:
        print(f"Connection failed: {e}")


if __name__ == "__main__":
    asyncio.run(main())
