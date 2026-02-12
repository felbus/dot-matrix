#!/usr/bin/env python3
"""Fetch the next accepted Google Calendar event."""

import os
import datetime
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_FILE = os.path.join(SCRIPT_DIR, "credentials.json")
TOKEN_FILE = os.path.join(SCRIPT_DIR, "token.json")


def authenticate():
    """Authenticate with Google and return credentials."""
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())
    return creds


def get_next_accepted_event():
    """Return the next calendar event the user has accepted (or is the organizer of)."""
    creds = authenticate()
    service = build("calendar", "v3", credentials=creds)

    now = datetime.datetime.utcnow().isoformat() + "Z"

    events_result = service.events().list(
        calendarId="primary",
        timeMin=now,
        maxResults=10,
        singleEvents=True,
        orderBy="startTime",
    ).execute()

    events = events_result.get("items", [])

    for event in events:
        # Check if user has accepted (or is organizer with no explicit response)
        attendees = event.get("attendees", [])
        if not attendees:
            # No attendees means it's a personal event — always show
            return event

        for attendee in attendees:
            if attendee.get("self", False):
                status = attendee.get("responseStatus", "")
                if status in ("accepted", "tentative"):
                    return event
                break  # found self, no need to check other attendees

    return None


def format_event(event):
    """Format an event into a readable string."""
    summary = event.get("summary", "No title")

    start = event["start"]
    if "dateTime" in start:
        dt = datetime.datetime.fromisoformat(start["dateTime"])
        time_str = dt.strftime("%H:%M")
        date_str = dt.strftime("%a %d %b")
        when = f"{date_str} at {time_str}"
    else:
        # All-day event
        when = f"All day: {start['date']}"

    return summary, when


def main():
    event = get_next_accepted_event()
    if event:
        summary, when = format_event(event)
        print(f"Next event: {summary}")
        print(f"When: {when}")
    else:
        print("No upcoming accepted events found.")


if __name__ == "__main__":
    main()
