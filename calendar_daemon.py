#!/usr/bin/env python3
"""Calendar daemon for iDotMatrix: shows bits.png idle background with tiered meeting alerts."""

import argparse
import asyncio
import datetime
import io
import logging
import os
import struct
import time

from bleak import BleakClient, BleakScanner
from PIL import Image

from google_calendar import authenticate
from set_text2 import render_text, send_to_device, DEVICE_ADDRESS, UUID_WRITE_DATA

from googleapiclient.discovery import build

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("calendar_daemon")

IDLE_INTERVAL = 300       # 5 minutes between checks when idle
ALERT_INTERVAL = 30       # 30 seconds between checks when alerting
ALERT_WINDOW = 10         # look ahead 10 minutes for events
PIXEL_SIZE = 32
DEVICE_NAME_PREFIX = "IDM-"
MAX_CONNECT_ATTEMPTS = 3

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKGROUND_IMAGE = os.path.join(SCRIPT_DIR, "bits.png")


def fetch_events():
    """Fetch all relevant events: upcoming (next 10 min) + recently started (last 5 min).

    Returns list of (event, mins_until_start) tuples sorted by start time.
    mins_until_start is negative for events that have already started.
    """
    creds = authenticate()
    service = build("calendar", "v3", credentials=creds, cache_discovery=False)

    now = datetime.datetime.now(datetime.timezone.utc)
    # Look back 5 min (to catch recently started meetings) and forward 10 min
    time_min = (now - datetime.timedelta(minutes=5)).isoformat()
    time_max = (now + datetime.timedelta(minutes=ALERT_WINDOW)).isoformat()

    events_result = service.events().list(
        calendarId="primary",
        timeMin=time_min,
        timeMax=time_max,
        maxResults=10,
        singleEvents=True,
        orderBy="startTime",
    ).execute()

    results = []
    for event in events_result.get("items", []):
        # Skip all-day events
        if "dateTime" not in event.get("start", {}):
            continue

        # Check acceptance status
        attendees = event.get("attendees", [])
        if attendees:
            accepted = False
            for attendee in attendees:
                if attendee.get("self", False):
                    if attendee.get("responseStatus", "") in ("accepted", "tentative"):
                        accepted = True
                    break
            if not accepted:
                continue

        start_dt = datetime.datetime.fromisoformat(event["start"]["dateTime"])
        mins_until = (start_dt - now).total_seconds() / 60.0
        results.append((event, mins_until))

    return results


def pick_most_urgent(events):
    """Given list of (event, mins_until) tuples, pick the most urgent one to display.

    Priority:
    - Events in red zone (started <2 min ago or starting in <1 min) are most urgent
    - Then orange zone (1-5 min)
    - Then green zone (5-10 min)
    - Events started >2 min ago are ignored

    Within the same tier, the soonest event wins.
    """
    def urgency(mins_until):
        if mins_until < -2:
            return -1       # expired, ignore
        elif mins_until <= 1:
            return 3        # red — most urgent
        elif mins_until <= 5:
            return 2        # orange
        elif mins_until <= ALERT_WINDOW:
            return 1        # green
        else:
            return 0        # outside window

    best = None
    best_urgency = -1
    best_mins = float('inf')

    for event, mins_until in events:
        u = urgency(mins_until)
        if u < 0:
            continue
        # Higher urgency wins; within same urgency, closer to now wins
        if u > best_urgency or (u == best_urgency and abs(mins_until) < abs(best_mins)):
            best = (event, mins_until)
            best_urgency = u
            best_mins = mins_until

    return best


async def find_device(address):
    """Find device by address, falling back to name prefix scan."""
    device = await BleakScanner.find_device_by_address(address, timeout=10)
    if device:
        return device
    log.info("Address scan failed, trying name prefix scan...")
    devices = await BleakScanner.discover(timeout=10, return_adv=True)
    for key, (dev, adv) in devices.items():
        if adv.local_name and adv.local_name.startswith(DEVICE_NAME_PREFIX):
            return dev
    return None


async def connect_to_device(address):
    """Find and connect to device with retries. Returns BleakClient or None."""
    for attempt in range(1, MAX_CONNECT_ATTEMPTS + 1):
        log.info("Scanning for device (attempt %d/%d)...", attempt, MAX_CONNECT_ATTEMPTS)
        device = await find_device(address)
        if device:
            client = BleakClient(device, timeout=15)
            await client.connect()
            log.info("Connected: %s", device.name or device.address)
            return client
        log.warning("Device not found, waiting 5s...")
        await asyncio.sleep(5)
    log.error("Device not found after %d attempts.", MAX_CONNECT_ATTEMPTS)
    return None


async def send_background_image(client, image_path=BACKGROUND_IMAGE):
    """Send background image to the display using reliable BLE writes."""
    if not os.path.exists(image_path):
        log.error("Background image not found: %s", image_path)
        return

    img = Image.open(image_path).convert("RGB")
    if img.size != (PIXEL_SIZE, PIXEL_SIZE):
        img = img.resize((PIXEL_SIZE, PIXEL_SIZE), Image.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    png_data = buf.getvalue()

    # Reset image mode (disable then re-enable)
    await client.write_gatt_char(UUID_WRITE_DATA, bytearray([5, 0, 4, 1, 0]), response=True)
    await asyncio.sleep(0.3)
    await client.write_gatt_char(UUID_WRITE_DATA, bytearray([5, 0, 4, 1, 1]), response=True)
    await asyncio.sleep(0.5)

    # Build and send image payload
    chunks = [png_data[i:i + 4096] for i in range(0, len(png_data), 4096)]
    total_len = len(png_data) + len(chunks)
    idk_bytes = struct.pack("h", total_len)
    png_len_bytes = struct.pack("i", len(png_data))

    mtu = client.mtu_size - 3
    for i, chunk in enumerate(chunks):
        header = idk_bytes + bytearray([0, 0, 2 if i > 0 else 0]) + png_len_bytes
        payload = header + chunk
        for j in range(0, len(payload), mtu):
            await client.write_gatt_char(UUID_WRITE_DATA, payload[j:j + mtu], response=True)
        await asyncio.sleep(0.2)

    log.info("Background image sent.")


async def send_meeting_alert(client, event, mins_until):
    """Send a tiered color alert based on minutes until meeting."""
    summary = event.get("summary", "Meeting")

    if mins_until <= 0:
        # Meeting started — urgent red
        label = summary
        color = (255, 255, 255)
        bg_color = (255, 0, 0)
    elif mins_until <= 1:
        # Under 1 minute — red background + white text
        label = f"In <1m: {summary}"
        color = (255, 255, 255)
        bg_color = (255, 0, 0)
    elif mins_until <= 5:
        # 1-5 minutes — orange text
        label = f"In {int(mins_until)}m: {summary}"
        color = (255, 165, 0)
        bg_color = (0, 0, 0)
    else:
        # 5-10 minutes — green text
        label = f"In {int(mins_until)}m: {summary}"
        color = (0, 255, 0)
        bg_color = (0, 0, 0)

    tier_name = "RED" if bg_color[0] else ("ORANGE" if color[1] == 165 else "GREEN")
    log.info("Alert [%s]: %s", tier_name, label)
    text_img = render_text(label, color=color, bg_color=bg_color)
    await send_to_device(client, text_img, speed=100)


def main():
    parser = argparse.ArgumentParser(description="Calendar alert daemon for iDotMatrix")
    parser.add_argument(
        "--address",
        default=os.environ.get("IDOTMATRIX_ADDRESS", DEVICE_ADDRESS),
        help="Bluetooth address.",
    )
    parser.add_argument(
        "--background",
        default=BACKGROUND_IMAGE,
        help="Path to background image (default: bits.png)",
    )
    args = parser.parse_args()

    bg_image = args.background

    if not args.address:
        log.error("No device address. Set IDOTMATRIX_ADDRESS or use --address.")
        return

    log.info("Starting calendar daemon")
    log.info("  Device: %s", args.address)
    log.info("  Background: %s", bg_image)
    log.info("  Alert window: %d min, Idle check: %ds, Alert check: %ds",
             ALERT_WINDOW, IDLE_INTERVAL, ALERT_INTERVAL)

    last_display = None

    while True:
        try:
            log.info("Checking Google Calendar...")
            all_events = fetch_events()

            # Log everything we see
            for ev, m in all_events:
                s = ev.get("summary", "No title")
                if m < 0:
                    log.info("  '%s' started %.1f min ago", s, -m)
                else:
                    log.info("  '%s' in %.1f min", s, m)

            result = pick_most_urgent(all_events)

            if result is None:
                # Nothing to alert on — show background
                if last_display != "bg":
                    log.info("No active events, showing background image.")
                    asyncio.run(_send_bg(args.address, bg_image))
                    last_display = "bg"
                else:
                    log.info("No active events, background already showing.")
                sleep_time = IDLE_INTERVAL

            else:
                event, mins_until = result
                summary = event.get("summary", "Meeting")

                # Determine tier
                if mins_until <= 1:
                    tier = "red"
                elif mins_until <= 5:
                    tier = "orange"
                else:
                    tier = "green"

                eid = event.get("id", "")
                display_key = f"{tier}:{eid}:{int(mins_until)}"

                if last_display != display_key:
                    log.info("Displaying: [%s] '%s' (%.1f min)", tier.upper(), summary, mins_until)
                    asyncio.run(_send_alert(args.address, event, mins_until))
                    last_display = display_key
                else:
                    log.info("Alert unchanged, skipping re-send.")

                sleep_time = ALERT_INTERVAL

        except Exception:
            log.exception("Error during check")
            sleep_time = IDLE_INTERVAL

        time.sleep(sleep_time)


async def _send_bg(address, bg_image):
    """Connect and send background image."""
    client = await connect_to_device(address)
    if not client:
        return
    try:
        await send_background_image(client, bg_image)
    finally:
        await client.disconnect()


async def _send_alert(address, event, mins_until):
    """Connect and send meeting alert."""
    client = await connect_to_device(address)
    if not client:
        return
    try:
        await send_meeting_alert(client, event, mins_until)
    finally:
        await client.disconnect()


if __name__ == "__main__":
    main()
