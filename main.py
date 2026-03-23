import glob
import html
import json
import os
import re
from datetime import date, datetime, timedelta

import recurring_ical_events
from dateutil import tz
from icalendar import Calendar

# --- Configuration ---
# Location of your calcure calendar files
CALENDAR_PATH = os.path.expanduser("~/.config/calcure/calendars")
# File to store the URL of the next meeting for the on-click script
NEXT_MEETING_URL_FILE = "/tmp/next_meeting_url"
# How many upcoming events to show in the tooltip
TOOLTIP_EVENT_COUNT = 5
# --- End Configuration ---


def find_meeting_url(text):
    """Finds the first URL in a string."""
    if not text:
        return None
    # Regex to find URLs
    url_regex = r'https?://[^\s<>"]+|www\.[^\s<>"]+'
    match = re.search(url_regex, text)
    return match.group(0) if match else None


def format_timedelta(td):
    """Formats a timedelta object into a human-readable string."""
    minutes = int(td.total_seconds() / 60)
    if minutes <= 1:
        return "now"
    if minutes < 60:
        return f"in {minutes}m"
    hours, minutes = divmod(minutes, 60)
    return f"in {hours}h {minutes}m"


def load_events():
    """Loads all events from the calendar files, expanding recurrences."""
    events = []
    local_tz = tz.gettz()
    now = datetime.now(local_tz)
    window_end = now + timedelta(days=7)

    if not os.path.isdir(CALENDAR_PATH):
        return []

    for filepath in glob.glob(
        os.path.join(CALENDAR_PATH, "**", "*.ics"), recursive=True
    ):
        with open(filepath, "r") as f:
            cal = Calendar.from_ical(f.read())

        for component in recurring_ical_events.of(cal).between(now, window_end):
            dtstart = component.get("dtstart").dt
            # If it's a plain date (all-day event), convert to midnight local time
            if type(dtstart) is date:
                dtstart = datetime.combine(dtstart, datetime.min.time())
                dtstart = dtstart.replace(tzinfo=local_tz)
            elif dtstart.tzinfo is None or dtstart.tzinfo.utcoffset(dtstart) is None:
                dtstart = dtstart.replace(tzinfo=local_tz)
            else:
                dtstart = dtstart.astimezone(local_tz)

            events.append(
                {
                    "summary": component.get("summary"),
                    "start": dtstart,
                    "description": component.get("description"),
                    "location": component.get("location"),
                }
            )

    # Sort events by start time
    return sorted(events, key=lambda e: e["start"].timestamp())


def main():
    """Main function to generate Waybar output."""

    all_events = load_events()
    now = datetime.now(tz.gettz())

    upcoming_events = [
        e
        for e in all_events
        if e["start"] > now
        # TODO: and e["start"] - now < timedelta(days=1)
    ]

    waybar_output = {
        "text": "✔ ",
        "tooltip": "No upcoming meetings today.",
        "class": "idle",
    }
    next_meeting_url = ""

    if upcoming_events:
        next_event = upcoming_events[0]

        time_diff = next_event["start"] - now
        if time_diff > timedelta(days=1):
            print(json.dumps(waybar_output))
            return

        # Prioritize location for the meeting URL, fall back to description
        url = find_meeting_url(next_event.get("location")) or find_meeting_url(
            next_event.get("description")
        )

        if url:
            next_meeting_url = url
            waybar_output["class"] = "active"
        else:
            waybar_output["class"] = "no-url"

        waybar_output["text"] = (
            f" {next_event['summary']} {format_timedelta(time_diff)}"
        )

        # Create tooltip with upcoming events
        tooltip_lines = ["Upcoming Meetings:"]
        for event in upcoming_events[:TOOLTIP_EVENT_COUNT]:
            start_time = event["start"].strftime("%H:%M")
            tooltip_lines.append(f"<b>{start_time}</b>: {html.escape(str(event['summary'] or ''))}")
        waybar_output["tooltip"] = "\n".join(tooltip_lines)

    # Write the next meeting URL to a temp file for the on-click script
    with open(NEXT_MEETING_URL_FILE, "w") as f:
        f.write(next_meeting_url)

    print(json.dumps(waybar_output))


if __name__ == "__main__":
    main()
