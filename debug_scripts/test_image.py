"""Send an image to the iDotMatrix display with proper BLE timing."""
import asyncio
import io
import struct
import sys
from PIL import Image
from bleak import BleakClient

ADDRESS = "09F88510-9A7E-9BC5-24DC-FC0F782ECA50"
UUID_WRITE = "0000fa02-0000-1000-8000-00805f9b34fb"
PIXEL_SIZE = 32


async def main():
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <image_path>")
        sys.exit(1)

    img = Image.open(sys.argv[1]).convert("RGB")
    if img.size != (PIXEL_SIZE, PIXEL_SIZE):
        img = img.resize((PIXEL_SIZE, PIXEL_SIZE), Image.LANCZOS)
        print(f"Resized to {PIXEL_SIZE}x{PIXEL_SIZE}")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    png_data = buf.getvalue()
    print(f"PNG size: {len(png_data)} bytes")

    async with BleakClient(ADDRESS) as client:
        print(f"Connected: {client.is_connected}")

        # Step 1: Reset image mode (disable then re-enable)
        await client.write_gatt_char(UUID_WRITE, bytearray([5, 0, 4, 1, 0]), response=True)
        await asyncio.sleep(0.3)
        await client.write_gatt_char(UUID_WRITE, bytearray([5, 0, 4, 1, 1]), response=True)
        print("Image mode reset")
        await asyncio.sleep(0.5)

        # Step 2: Build image payload chunks (matching library protocol)
        png_chunks = [png_data[i:i + 4096] for i in range(0, len(png_data), 4096)]
        total_len = len(png_data) + len(png_chunks)
        idk_bytes = struct.pack("h", total_len)
        png_len_bytes = struct.pack("i", len(png_data))

        for i, chunk in enumerate(png_chunks):
            header = idk_bytes + bytearray([0, 0, 2 if i > 0 else 0]) + png_len_bytes
            payload = header + chunk
            print(f"Sending chunk {i}: {len(payload)} bytes (header={len(header)}, data={len(chunk)})")

            # Send this chunk respecting MTU, with response=True for reliability
            mtu = client.mtu_size - 3  # ATT overhead
            for j in range(0, len(payload), mtu):
                part = payload[j:j + mtu]
                await client.write_gatt_char(UUID_WRITE, part, response=True)

            await asyncio.sleep(0.2)

        print("Done! Check your display.")

asyncio.run(main())
