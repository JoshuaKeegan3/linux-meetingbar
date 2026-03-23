#!/bin/bash
MEETING_URL_FILE="/tmp/next_meeting_url"

if [ -s "$MEETING_URL_FILE" ]; then
    URL=$(cat "$MEETING_URL_FILE")
    if [ -n "$URL" ]; then
        xdg-open "$URL" >/dev/null 2>&1
    fi
fi
