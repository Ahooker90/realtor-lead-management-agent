"""
Realtor Tools MCP server

Tools:
1. check_availability:
   - Check Google Calendar availability for a time range.
   - Respects time zone (default America/Chicago).
   - Enforces business hours.
   - Enforces a buffer around existing events (default 15 minutes).

2. book_meeting_if_available:
   - Book an event only if the time slot is free,
     within business hours, and passes buffer rules.

3. request_human_transfer:
   - Signal that the call should be transferred to a human
     (your call system, e.g. Vapi, performs the actual transfer).

Transport: Streamable HTTP (shttp), suitable for Vapi.
"""

from __future__ import annotations

from typing import Optional, Dict, Any, List
from datetime import datetime, time, timedelta

from mcp.server.fastmcp import FastMCP

from google.oauth2 import service_account
from googleapiclient.discovery import build

from dateutil import parser as dt_parser
import os
try:
    # Python 3.9+
    from zoneinfo import ZoneInfo
except ImportError:
    # For older Pythons, install backports.zoneinfo
    from backports.zoneinfo import ZoneInfo  # type: ignore

from dotenv import load_dotenv
load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Path to your Google service account JSON key file.
SERVICE_ACCOUNT_FILE = os.getenv("SERVICE_ACCOUNT_FILE", "service-account.json")

# Calendar to use; "primary" or a specific calendar ID/email.
DEFAULT_CALENDAR_ID = os.getenv("DEFAULT_CALENDAR_ID", "primary")

# Default time zone (business logic & display)
DEFAULT_TIMEZONE = os.getenv("DEFAULT_TIMEZONE", "America/Chicago")

# Scopes required for read/write access to Google Calendar
SCOPES = ["https://www.googleapis.com/auth/calendar"]

# Phone number to transfer calls to (E.164 format recommended)
REALTOR_PHONE_NUMBER = os.getenv("REALTOR_PHONE_NUMBER", "+1234567890")

# ---------------------------------------------------------------------------
# Google Calendar client helper
# ---------------------------------------------------------------------------

_calendar_service = None

DELEGATED_USER = os.getenv("DELEGATED_USER_EMAIL", "your-email@example.com")

def get_calendar_service():
    global _calendar_service
    if _calendar_service is None:
        creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE,
            scopes=SCOPES,
        ).with_subject(DELEGATED_USER)  # <- important: impersonate user

        _calendar_service = build("calendar", "v3", credentials=creds)
    return _calendar_service


# ---------------------------------------------------------------------------
# Utility: Datetime parsing & business-hour checks
# ---------------------------------------------------------------------------


def parse_with_timezone(iso_str: str, timezone_name: str) -> datetime:
    """
    Parse an ISO 8601 datetime string, attaching timezone if naive.

    - If iso_str has no timezone, we assume timezone_name.
    - If iso_str has a timezone, we respect it.
    """
    dt = dt_parser.isoparse(iso_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(timezone_name))
    return dt


def parse_business_time(t: str) -> time:
    """
    Parse "HH:MM" into a datetime.time.
    """
    return datetime.strptime(t, "%H:%M").time()


def within_business_hours(
    start_dt: datetime,
    end_dt: datetime,
    timezone_name: str,
    business_start: str,
    business_end: str,
) -> bool:
    """
    Check if [start_dt, end_dt] is within business hours in timezone_name.

    We require:
    - start & end on the same local day
    - start >= business_start
    - end   <= business_end
    """
    tz = ZoneInfo(timezone_name)

    local_start = start_dt.astimezone(tz)
    local_end = end_dt.astimezone(tz)

    # Must be same local day
    if local_start.date() != local_end.date():
        return False

    bh_start = parse_business_time(business_start)
    bh_end = parse_business_time(business_end)

    if local_start.time() < bh_start:
        return False
    if local_end.time() > bh_end:
        return False

    return True


def ranges_overlap(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """
    Return True if [a_start, a_end] and [b_start, b_end] overlap.
    """
    latest_start = max(a_start, b_start)
    earliest_end = min(a_end, b_end)
    return latest_start < earliest_end


# ---------------------------------------------------------------------------
# MCP server setup
# ---------------------------------------------------------------------------

mcp = FastMCP("Realtor Tools", json_response=True)


# ---------------------------------------------------------------------------
# Tool 1: Check availability in a time range
# ---------------------------------------------------------------------------

@mcp.tool()
def check_availability(
    start_iso: str,
    end_iso: str,
    calendar_id: str = DEFAULT_CALENDAR_ID,
    timezone_name: str = DEFAULT_TIMEZONE,
    business_start: str = "09:00",
    business_end: str = "17:00",
    buffer_minutes: int = 15,
) -> Dict[str, Any]:
    """
    Check Google Calendar availability in a given time range, with:
    - Time zone handling
    - Business hour constraints
    - Buffer time around existing events

    Args:
        start_iso: Start of requested time range, ISO 8601 string.
        end_iso:   End of requested time range, ISO 8601 string.
        calendar_id: Google Calendar ID (default: primary).
        timezone_name: IANA timezone name (default: America/Chicago).
        business_start: Business open time in "HH:MM", local to timezone_name.
        business_end:   Business close time in "HH:MM", local to timezone_name.
        buffer_minutes: Minutes of buffer before/after existing events.

    Returns:
        {
          "available": bool,
          "constraints": {
              "business_hours_ok": bool,
              "reason": Optional[str],
          },
          "busy_slots": [
             {"start": "...", "end": "..."},
             ...
          ],
          "conflicting_slots": [
             {"start": "...", "end": "..."},
             ...
          ]
        }
    """
    try:
        tz = ZoneInfo(timezone_name)
    except Exception as e:
        return {
            "available": False,
            "constraints": {
                "business_hours_ok": False,
                "reason": f"Invalid timezone_name: {timezone_name} ({e})",
            },
            "busy_slots": [],
            "conflicting_slots": [],
        }

    requested_start = parse_with_timezone(start_iso, timezone_name)
    requested_end = parse_with_timezone(end_iso, timezone_name)

    if requested_end <= requested_start:
        return {
            "available": False,
            "constraints": {
                "business_hours_ok": False,
                "reason": "End time must be after start time.",
            },
            "busy_slots": [],
            "conflicting_slots": [],
        }

    # Check business hours in the target timezone
    bh_ok = within_business_hours(
        requested_start, requested_end, timezone_name, business_start, business_end
    )
    if not bh_ok:
        return {
            "available": False,
            "constraints": {
                "business_hours_ok": False,
                "reason": (
                    f"Requested time is outside business hours {business_start}-{business_end} "
                    f"in {timezone_name}."
                ),
            },
            "busy_slots": [],
            "conflicting_slots": [],
        }

    # Query slightly larger window so we can apply buffer around existing events.
    delta = timedelta(minutes=buffer_minutes)

    query_start = (requested_start - delta).astimezone(tz).isoformat()
    query_end = (requested_end + delta).astimezone(tz).isoformat()

    service = get_calendar_service()
    body = {
        "timeMin": query_start,
        "timeMax": query_end,
        "items": [{"id": calendar_id}],
    }

    freebusy_result = service.freebusy().query(body=body).execute()
    cal = freebusy_result["calendars"][calendar_id]
    busy_slots = cal.get("busy", [])

    conflicting_slots: List[Dict[str, Any]] = []

    for slot in busy_slots:
        busy_start_raw = slot.get("start")
        busy_end_raw = slot.get("end")

        if not busy_start_raw or not busy_end_raw:
            continue

        busy_start = dt_parser.isoparse(busy_start_raw)
        busy_end = dt_parser.isoparse(busy_end_raw)
        if busy_start.tzinfo is None:
            busy_start = busy_start.replace(tzinfo=tz)
        if busy_end.tzinfo is None:
            busy_end = busy_end.replace(tzinfo=tz)

        # Expand by buffer on both sides
        expanded_start = busy_start - delta
        expanded_end = busy_end + delta

        if ranges_overlap(requested_start, requested_end, expanded_start, expanded_end):
            conflicting_slots.append(
                {
                    "start": busy_start.isoformat(),
                    "end": busy_end.isoformat(),
                }
            )

    available = len(conflicting_slots) == 0

    constraints_info: Dict[str, Any] = {
        "business_hours_ok": True,
        "reason": None,
    }

    if not available:
        constraints_info["reason"] = (
            f"Requested time conflicts with existing events within a "
            f"{buffer_minutes}-minute buffer."
        )

    return {
        "available": available,
        "constraints": constraints_info,
        "busy_slots": busy_slots,
        "conflicting_slots": conflicting_slots,
    }


# ---------------------------------------------------------------------------
# Tool 2: Book a meeting *only if* that slot is free and valid
# ---------------------------------------------------------------------------

@mcp.tool()
def book_meeting_if_available(
    start_iso: str,
    end_iso: str,
    summary: str = "Realtor call",
    description: str = "",
    attendee_email: Optional[str] = None,
    calendar_id: str = DEFAULT_CALENDAR_ID,
    timezone_name: str = DEFAULT_TIMEZONE,
    business_start: str = "09:00",
    business_end: str = "17:00",
    buffer_minutes: int = 15,
) -> Dict[str, Any]:
    """
    Book a meeting on Google Calendar if:
    - Time range is available (with buffer),
    - Within business hours,
    - Time zone rules satisfied.

    Args:
        start_iso: Start datetime in ISO 8601.
        end_iso:   End datetime in ISO 8601.
        summary:   Event title.
        description: Event description/notes.
        attendee_email: Optional attendee email to invite.
        calendar_id: Calendar ID to use.
        timezone_name: IANA timezone name for business logic & display.
        business_start: Business open time (HH:MM) in timezone_name.
        business_end:   Business close time (HH:MM) in timezone_name.
        buffer_minutes: Buffer in minutes around existing events.

    Returns:
        If unavailable or invalid:
        {
          "success": false,
          "reason": "...",
          "availability": {...}
        }

        If created:
        {
          "success": true,
          "event": {
            "id": "...",
            "htmlLink": "...",
            "start": {...},
            "end": {...}
          }
        }
    """
    availability = check_availability(
        start_iso=start_iso,
        end_iso=end_iso,
        calendar_id=calendar_id,
        timezone_name=timezone_name,
        business_start=business_start,
        business_end=business_end,
        buffer_minutes=buffer_minutes,
    )

    if not availability["available"]:
        reason = availability.get("constraints", {}).get("reason") or "Time not available."
        return {
            "success": False,
            "reason": reason,
            "availability": availability,
        }

    service = get_calendar_service()

    # Ensure the event times are correctly localized
    start_dt = parse_with_timezone(start_iso, timezone_name)
    end_dt = parse_with_timezone(end_iso, timezone_name)

    event_body: Dict[str, Any] = {
        "summary": summary,
        "description": description,
        "start": {
            "dateTime": start_dt.isoformat(),
            "timeZone": timezone_name,
        },
        "end": {
            "dateTime": end_dt.isoformat(),
            "timeZone": timezone_name,
        },
    }

    if attendee_email:
        event_body["attendees"] = [{"email": attendee_email}]

    event = (
        service.events()
        .insert(calendarId=calendar_id, body=event_body, sendUpdates="all")
        .execute()
    )

    return {
        "success": True,
        "event": {
            "id": event.get("id"),
            "htmlLink": event.get("htmlLink"),
            "start": event.get("start"),
            "end": event.get("end"),
        },
    }


if __name__ == "__main__":

    mcp.run(transport="streamable-http")
