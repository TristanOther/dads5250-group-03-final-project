"""Read-only primary calendar availability, served over local MCP stdio."""

import re
from datetime import datetime, timezone
from typing import Any

from google.auth.exceptions import GoogleAuthError
from googleapiclient.discovery import build
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .calendar_auth import AuthenticationError, get_credentials

mcp = FastMCP("DADS5250 Calendar")
_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
    r"(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def _utc(value):
    if not isinstance(value, str) or not _TIMESTAMP.fullmatch(value):
        raise ValueError
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _interval(start, end):
    return {"start": start.isoformat(), "end": end.isoformat()}


def _unknown(code, message):
    return {"status": "unknown", "error": {"code": code, "message": message}}


def _availability(response, start, end):
    # A successful HTTP request can still carry per-calendar errors.
    primary = response["calendars"]["primary"]
    if any(item.get("errors", []) != [] or "error" in item for item in (response, primary)):
        return _unknown("calendar_unavailable", "Primary calendar unavailable.")
    for key, expected in (("timeMin", start), ("timeMax", end)):
        if key in response and _utc(response[key]) != expected:
            raise ValueError
    if not isinstance(primary["busy"], list):
        raise ValueError
    periods = []
    for item in primary["busy"]:
        left = max(start, _utc(item["start"]))
        right = min(end, _utc(item["end"]))
        if left >= right:
            raise ValueError
        periods.append((left, right))

    merged = []
    for left, right in sorted(periods):
        if merged and left <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], right))
        else:
            merged.append((left, right))
    free = []
    cursor = start
    for left, right in merged:
        if cursor < left:
            free.append(_interval(cursor, left))
        cursor = right
    if cursor < end:
        free.append(_interval(cursor, end))
    return {
        "status": "ok", "calendar": "primary", "timezone": "UTC",
        "range": _interval(start, end),
        "busy": [_interval(*period) for period in merged], "free": free,
    }


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
def get_calendar_availability(start: str, end: str) -> dict[str, Any]:
    """Check primary calendar busy and free intervals for [start, end).

    Supply ISO timestamps with Z or explicit offsets, e.g. 2027-01-04T09:00:00-05:00.
    Results use UTC. Only status 'ok' establishes availability.
    """
    try:
        lower, upper = _utc(start), _utc(end)
        if lower >= upper:
            raise ValueError
    except (ValueError, OverflowError):
        return _unknown("invalid_range", "Use ordered ISO timestamps with UTC offsets.")

    try:
        credentials = get_credentials()
        with build("calendar", "v3", credentials=credentials, cache_discovery=False) as api:
            response = api.freebusy().query(body={
                "timeMin": lower.isoformat(), "timeMax": upper.isoformat(),
                "timeZone": "UTC", "items": [{"id": "primary"}],
            }).execute()
    except AuthenticationError as error:
        return _unknown("authentication", str(error))
    except GoogleAuthError:
        return _unknown("authentication", "Run python -m src.calendar_auth.")
    except Exception:
        return _unknown("api_error", "Google Calendar request failed.")
    try:
        return _availability(response, lower, upper)
    except (KeyError, AttributeError, TypeError, ValueError, OverflowError):
        return _unknown("invalid_response", "Incomplete or invalid calendar response.")


if __name__ == "__main__":
    mcp.run(transport="stdio")
