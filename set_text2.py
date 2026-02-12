"""Clean text rendering for 32x32 iDotMatrix displays.

Renders text as an image (static) or scrolling GIF (if too long to fit).
Bypasses the built-in text protocol for much cleaner output.

Usage:
    python3 set_text2.py "Hello"
    python3 set_text2.py "Meeting with Alex at 2pm"
    python3 set_text2.py "Red alert" --color 255-0-0
    python3 set_text2.py "Slow scroll" --speed 150
"""
import argparse
import asyncio
import io
import struct
import zlib
from PIL import Image, ImageDraw, ImageFont
from bleak import BleakClient, BleakScanner

DEVICE_ADDRESS = "09F88510-9A7E-9BC5-24DC-FC0F782ECA50"
PIXEL_SIZE = 32
UUID_WRITE_DATA = "0000fa02-0000-1000-8000-00805f9b34fb"

# 5x7 pixel font — 1px strokes, designed for LED matrices
PIXEL_FONT = {
    'A': ["01110","10001","10001","11111","10001","10001","10001"],
    'B': ["11110","10001","10001","11110","10001","10001","11110"],
    'C': ["01110","10001","10000","10000","10000","10001","01110"],
    'D': ["11100","10010","10001","10001","10001","10010","11100"],
    'E': ["11111","10000","10000","11110","10000","10000","11111"],
    'F': ["11111","10000","10000","11110","10000","10000","10000"],
    'G': ["01110","10001","10000","10111","10001","10001","01110"],
    'H': ["10001","10001","10001","11111","10001","10001","10001"],
    'I': ["01110","00100","00100","00100","00100","00100","01110"],
    'J': ["00111","00010","00010","00010","00010","10010","01100"],
    'K': ["10001","10010","10100","11000","10100","10010","10001"],
    'L': ["10000","10000","10000","10000","10000","10000","11111"],
    'M': ["10001","11011","10101","10101","10001","10001","10001"],
    'N': ["10001","10001","11001","10101","10011","10001","10001"],
    'O': ["01110","10001","10001","10001","10001","10001","01110"],
    'P': ["11110","10001","10001","11110","10000","10000","10000"],
    'Q': ["01110","10001","10001","10001","10101","10010","01101"],
    'R': ["11110","10001","10001","11110","10100","10010","10001"],
    'S': ["01111","10000","10000","01110","00001","00001","11110"],
    'T': ["11111","00100","00100","00100","00100","00100","00100"],
    'U': ["10001","10001","10001","10001","10001","10001","01110"],
    'V': ["10001","10001","10001","10001","01010","01010","00100"],
    'W': ["10001","10001","10001","10101","10101","10101","01010"],
    'X': ["10001","10001","01010","00100","01010","10001","10001"],
    'Y': ["10001","10001","01010","00100","00100","00100","00100"],
    'Z': ["11111","00001","00010","00100","01000","10000","11111"],
    'a': ["00000","00000","01110","00001","01111","10001","01111"],
    'b': ["10000","10000","10110","11001","10001","10001","11110"],
    'c': ["00000","00000","01110","10000","10000","10001","01110"],
    'd': ["00001","00001","01101","10011","10001","10001","01111"],
    'e': ["00000","00000","01110","10001","11111","10000","01110"],
    'f': ["00110","01001","01000","11100","01000","01000","01000"],
    'g': ["00000","01111","10001","10001","01111","00001","01110"],
    'h': ["10000","10000","10110","11001","10001","10001","10001"],
    'i': ["00100","00000","01100","00100","00100","00100","01110"],
    'j': ["00010","00000","00110","00010","00010","10010","01100"],
    'k': ["10000","10000","10010","10100","11000","10100","10010"],
    'l': ["01100","00100","00100","00100","00100","00100","01110"],
    'm': ["00000","00000","11010","10101","10101","10001","10001"],
    'n': ["00000","00000","10110","11001","10001","10001","10001"],
    'o': ["00000","00000","01110","10001","10001","10001","01110"],
    'p': ["00000","00000","11110","10001","11110","10000","10000"],
    'q': ["00000","00000","01101","10011","01111","00001","00001"],
    'r': ["00000","00000","10110","11001","10000","10000","10000"],
    's': ["00000","00000","01110","10000","01110","00001","11110"],
    't': ["01000","01000","11100","01000","01000","01001","00110"],
    'u': ["00000","00000","10001","10001","10001","10011","01101"],
    'v': ["00000","00000","10001","10001","10001","01010","00100"],
    'w': ["00000","00000","10001","10001","10101","10101","01010"],
    'x': ["00000","00000","10001","01010","00100","01010","10001"],
    'y': ["00000","00000","10001","10001","01111","00001","01110"],
    'z': ["00000","00000","11111","00010","00100","01000","11111"],
    '0': ["01110","10001","10011","10101","11001","10001","01110"],
    '1': ["00100","01100","00100","00100","00100","00100","01110"],
    '2': ["01110","10001","00001","00010","00100","01000","11111"],
    '3': ["11111","00010","00100","00010","00001","10001","01110"],
    '4': ["00010","00110","01010","10010","11111","00010","00010"],
    '5': ["11111","10000","11110","00001","00001","10001","01110"],
    '6': ["00110","01000","10000","11110","10001","10001","01110"],
    '7': ["11111","00001","00010","00100","01000","01000","01000"],
    '8': ["01110","10001","10001","01110","10001","10001","01110"],
    '9': ["01110","10001","10001","01111","00001","00010","01100"],
    ' ': ["00000","00000","00000","00000","00000","00000","00000"],
    '.': ["00000","00000","00000","00000","00000","01100","01100"],
    ',': ["00000","00000","00000","00000","00110","00100","01000"],
    '!': ["00100","00100","00100","00100","00100","00000","00100"],
    '?': ["01110","10001","00001","00010","00100","00000","00100"],
    ':': ["00000","01100","01100","00000","01100","01100","00000"],
    ';': ["00000","01100","01100","00000","01100","00100","01000"],
    '-': ["00000","00000","00000","11111","00000","00000","00000"],
    '+': ["00000","00100","00100","11111","00100","00100","00000"],
    '=': ["00000","00000","11111","00000","11111","00000","00000"],
    '/': ["00001","00010","00010","00100","01000","01000","10000"],
    '(': ["00010","00100","01000","01000","01000","00100","00010"],
    ')': ["01000","00100","00010","00010","00010","00100","01000"],
    '@': ["01110","10001","10111","10101","10110","10000","01110"],
    '#': ["01010","01010","11111","01010","11111","01010","01010"],
    '%': ["11001","11001","00010","00100","01000","10011","10011"],
    '&': ["01100","10010","10100","01000","10101","10010","01101"],
    "'": ["00100","00100","00000","00000","00000","00000","00000"],
    '"': ["01010","01010","00000","00000","00000","00000","00000"],
    '_': ["00000","00000","00000","00000","00000","00000","11111"],
    '*': ["00000","00100","10101","01110","10101","00100","00000"],
    '<': ["00010","00100","01000","10000","01000","00100","00010"],
    '>': ["01000","00100","00010","00001","00010","00100","01000"],
}
CHAR_W = 5
CHAR_H = 7
CHAR_SPACING = 1


def render_text_pixel(text, color=(255, 255, 255), bg_color=(0, 0, 0)):
    """Render text using the built-in 5x7 pixel font. 1px strokes, perfect for LED."""
    # Calculate total width
    total_w = len(text) * (CHAR_W + CHAR_SPACING) - CHAR_SPACING
    if total_w < 1:
        total_w = PIXEL_SIZE

    img_width = max(total_w + 2, PIXEL_SIZE)
    img = Image.new("RGB", (img_width, PIXEL_SIZE), bg_color)

    # Center vertically
    y_offset = (PIXEL_SIZE - CHAR_H) // 2
    x = 1  # 1px left padding

    for ch in text:
        glyph = PIXEL_FONT.get(ch, PIXEL_FONT.get(ch.upper(), PIXEL_FONT.get('?')))
        if glyph is None:
            x += CHAR_W + CHAR_SPACING
            continue
        for row_idx, row in enumerate(glyph):
            for col_idx, pixel in enumerate(row):
                if pixel == '1':
                    px = x + col_idx
                    py = y_offset + row_idx
                    if 0 <= px < img_width and 0 <= py < PIXEL_SIZE:
                        img.putpixel((px, py), color)
        x += CHAR_W + CHAR_SPACING

    return img


def render_text_truetype(text, color=(255, 255, 255), font_size=10):
    """Render text using TrueType font (thicker strokes, anti-alias disabled)."""
    font_path = "./fonts/Rain-DRM3.otf"
    try:
        font = ImageFont.truetype(font_path, font_size)
    except OSError:
        font = ImageFont.load_default()

    tmp = Image.new("1", (1, 1))
    tmp_draw = ImageDraw.Draw(tmp)
    bbox = tmp_draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    img_width = max(text_width + 2, PIXEL_SIZE)
    bw = Image.new("1", (img_width, PIXEL_SIZE), 0)
    draw = ImageDraw.Draw(bw)

    y = (PIXEL_SIZE - text_height) // 2 - bbox[1]
    draw.text((1, y), text, fill=1, font=font)

    img = Image.new("RGB", (img_width, PIXEL_SIZE), (0, 0, 0))
    colored = Image.new("RGB", (img_width, PIXEL_SIZE), color)
    img.paste(colored, mask=bw)
    return img


def render_text(text, color=(255, 255, 255), bg_color=(0, 0, 0), font_size=10, use_truetype=False):
    """Render text. Uses pixel font by default, truetype if requested."""
    if use_truetype:
        return render_text_truetype(text, color, font_size)
    return render_text_pixel(text, color, bg_color=bg_color)


def image_to_png_bytes(img):
    """Convert PIL Image to PNG bytes."""
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


def create_image_payloads(png_data):
    """Create iDotMatrix image upload payloads from PNG data."""
    chunk_size = 4096
    chunks = [png_data[i:i + chunk_size] for i in range(0, len(png_data), chunk_size)]
    idk = len(png_data) + len(chunks)
    idk_bytes = struct.pack("h", idk)
    png_len_bytes = struct.pack("i", len(png_data))
    payloads = bytearray()
    for i, chunk in enumerate(chunks):
        payload = idk_bytes + bytearray([0, 0, 2 if i > 0 else 0]) + png_len_bytes + chunk
        payloads.extend(payload)
    return payloads


def create_scrolling_gif(text_img, speed=100):
    """Create a scrolling GIF from a wide text image. Returns GIF bytes."""
    frames = []
    total_width = text_img.width

    # Scroll from right edge to left edge
    # Start with blank, text scrolls in from right, scrolls out to left
    padded_width = total_width + PIXEL_SIZE * 2
    padded = Image.new("RGB", (padded_width, PIXEL_SIZE), (0, 0, 0))
    padded.paste(text_img, (PIXEL_SIZE, 0))

    step = 2
    for x in range(0, padded_width - PIXEL_SIZE, step):
        frame = padded.crop((x, 0, x + PIXEL_SIZE, PIXEL_SIZE))
        frames.append(frame.copy())

    buf = io.BytesIO()
    frames[0].save(
        buf,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        loop=0,
        duration=speed,
        disposal=2,
    )
    buf.seek(0)
    return buf.getvalue()


def create_gif_payloads(gif_data, chunk_size=4096):
    """Create iDotMatrix GIF upload payloads."""
    header = bytearray([255, 255, 1, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255, 5, 0, 13])
    header[5:9] = len(gif_data).to_bytes(4, byteorder="little")
    header[9:13] = zlib.crc32(gif_data).to_bytes(4, byteorder="little")

    gif_chunks = [gif_data[i:i + chunk_size] for i in range(0, len(gif_data), chunk_size)]
    payloads = []
    for i, chunk in enumerate(gif_chunks):
        h = bytearray(header)
        h[4] = 2 if i > 0 else 0
        chunk_len = len(chunk) + len(h)
        h[0:2] = chunk_len.to_bytes(2, byteorder="little")
        payloads.append(h + chunk)
    return payloads


async def send_to_device(client, text_img, speed=100):
    """Send rendered text to the device as image or scrolling GIF."""
    if text_img.width <= PIXEL_SIZE:
        # Static image — fits on screen, preserve background color from source
        bg_pixel = text_img.getpixel((0, 0))
        img = Image.new("RGB", (PIXEL_SIZE, PIXEL_SIZE), bg_pixel)
        # Center horizontally
        x = (PIXEL_SIZE - text_img.width) // 2
        img.paste(text_img, (x, 0))
        png_data = image_to_png_bytes(img)
        payload = create_image_payloads(png_data)
        print(f"Sending static image ({len(png_data)} bytes)...")
        # Reset image mode for reliable display
        await client.write_gatt_char(UUID_WRITE_DATA, bytearray([5, 0, 4, 1, 0]), response=True)
        await asyncio.sleep(0.3)
        await client.write_gatt_char(UUID_WRITE_DATA, bytearray([5, 0, 4, 1, 1]), response=True)
        await asyncio.sleep(0.5)
        chunk_size = client.mtu_size - 3 if hasattr(client, 'mtu_size') else 20
        for i in range(0, len(payload), chunk_size):
            await client.write_gatt_char(UUID_WRITE_DATA, payload[i:i + chunk_size], response=True)
        await asyncio.sleep(0.2)
        print("Done!")
    else:
        # Scrolling GIF
        print(f"Text is {text_img.width}px wide, creating scrolling GIF...")
        gif_data = create_scrolling_gif(text_img, speed=speed)
        payloads = create_gif_payloads(gif_data)
        print(f"Sending GIF ({len(gif_data)} bytes, {len(payloads)} chunks)...")
        chunk_size = 20
        try:
            chunk_size = client.services.get_characteristic(UUID_WRITE_DATA).max_write_without_response_size
        except Exception:
            pass
        for j, payload in enumerate(payloads):
            for i in range(0, len(payload), chunk_size):
                await client.write_gatt_char(UUID_WRITE_DATA, payload[i:i + chunk_size], response=True)
            await asyncio.sleep(0.01)
            print(f"  Chunk {j + 1}/{len(payloads)} sent")
        print("Done!")


async def main():
    parser = argparse.ArgumentParser(description="Clean text for 32x32 iDotMatrix")
    parser.add_argument("text", help="Text to display")
    parser.add_argument("--color", default="255-255-255", help="Text color R-G-B (default: 255-255-255)")
    parser.add_argument("--speed", type=int, default=100, help="Scroll speed in ms per frame (default: 100)")
    parser.add_argument("--font-size", type=int, default=10, help="Font size for truetype mode (default: 10)")
    parser.add_argument("--truetype", action="store_true", help="Use TrueType font instead of pixel font")
    parser.add_argument("--address", default=DEVICE_ADDRESS, help="Device BLE address")
    parser.add_argument("--preview", action="store_true", help="Save preview image/gif to disk instead of sending")
    args = parser.parse_args()

    r, g, b = [int(x) for x in args.color.split("-")]
    text_img = render_text(args.text, color=(r, g, b), font_size=args.font_size, use_truetype=args.truetype)
    print(f"Rendered: {text_img.width}x{text_img.height}px")

    if args.preview:
        if text_img.width <= PIXEL_SIZE:
            preview = Image.new("RGB", (PIXEL_SIZE, PIXEL_SIZE), (0, 0, 0))
            x = (PIXEL_SIZE - text_img.width) // 2
            preview.paste(text_img, (x, 0))
            preview.save("preview.png")
            print("Saved preview.png")
        else:
            gif_data = create_scrolling_gif(text_img, speed=args.speed)
            with open("preview.gif", "wb") as f:
                f.write(gif_data)
            print("Saved preview.gif")
        return

    print(f"Connecting to {args.address}...")
    device = await BleakScanner.find_device_by_address(args.address, timeout=10)
    if not device:
        print("Device not found. Make sure it's powered on and not connected to your phone.")
        return

    async with BleakClient(device, timeout=15) as client:
        print(f"Connected: {device.name or device.address}")
        await send_to_device(client, text_img, speed=args.speed)


if __name__ == "__main__":
    asyncio.run(main())
