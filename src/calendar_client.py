"""Async entry point for a future agent. No server or browser starts on import."""

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

_SERVER = StdioServerParameters(
    command=sys.executable,
    args=["-m", "src.calendar_server"],
    cwd=str(Path(__file__).resolve().parents[1]),
)


async def get_calendar_availability(start: str, end: str) -> dict:
    """Return structured tool output, failing closed on transport errors."""
    async def call():
        async with stdio_client(_SERVER) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                return await session.call_tool(
                    "get_calendar_availability", {"start": start, "end": end}
                )

    try:
        result = await asyncio.wait_for(call(), timeout=45)
        data = result.structuredContent
        if not result.isError and isinstance(data, dict):
            if data.get("status") == "unknown":
                return data
            if data.get("status") == "ok" and all(
                isinstance(data.get(key), list) for key in ("busy", "free")
            ):
                return data
    except Exception:
        pass
    return {"status": "unknown", "error": {
        "code": "mcp_error", "message": "Calendar tool unavailable."
    }}
