"""Continuous BLE scanner - watches for devices in real time for 30 seconds."""
import asyncio
from bleak import BleakScanner


seen = {}


def detection_callback(device, adv):
    if device.address not in seen:
        seen[device.address] = adv.local_name
        name = adv.local_name or "(unnamed)"
        rssi = adv.rssi or "?"
        print(f"  {device.address}  rssi={rssi}  {name}")


async def scan():
    print("Continuous BLE scan for 30 seconds...")
    print("Make sure your display is powered on (showing something on screen).\n")

    scanner = BleakScanner(detection_callback=detection_callback)
    await scanner.start()
    await asyncio.sleep(30)
    await scanner.stop()

    print(f"\nTotal devices seen: {len(seen)}")


if __name__ == "__main__":
    asyncio.run(scan())
