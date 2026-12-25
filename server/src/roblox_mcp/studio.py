"""Target the official Roblox Studio MCP process using its advertised schema."""
from __future__ import annotations

import json
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import CallToolResult, TextContent

LIST = "list_roblox_studios"
RUN = "execute_luau"
# Max seconds to wait for Studio to register its session within one connection.
SESSION_WAIT_SECS: float = 15.0
# `doctor` shows people which window to name, so it also waits for windows that connect after the first one.
OTHER_WINDOWS_WAIT_SECS: float = 3.0
# Poll interval when waiting for catalog or session readiness.
SESSION_POLL_INTERVAL: float = 0.5
RESULT_PREFIX = "BIOME_STUDIO_RESULT="
MAC_STUDIO_MCP = "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP"


class StudioError(ValueError):
    """Actionable error surfaced to MCP and the shared CLI."""


def command() -> StdioServerParameters:
    custom = os.environ.get("BIOME_ROBLOX_MCP_COMMAND")
    if custom:
        try:
            parts = json.loads(custom)
        except ValueError as exc:
            raise StudioError("BIOME_ROBLOX_MCP_COMMAND must be a JSON command array") from exc
        if not isinstance(parts, list) or not parts or not all(
            isinstance(part, str) and part and "\x00" not in part for part in parts
        ):
            raise StudioError("BIOME_ROBLOX_MCP_COMMAND must be a nonempty JSON string array")
        return StdioServerParameters(command=parts[0], args=parts[1:])
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA")
        if local and (batch := Path(local) / "Roblox" / "mcp.bat").is_file():
            return StdioServerParameters(command="cmd.exe", args=["/d", "/c", str(batch)])
    elif Path(MAC_STUDIO_MCP).is_file():
        return StdioServerParameters(command=MAC_STUDIO_MCP)
    raise StudioError("StudioMCP is not installed at its default path. Install Roblox Studio "
                      "or set BIOME_ROBLOX_MCP_COMMAND to its JSON command array.")


def result_payloads(result: CallToolResult) -> list:
    if result.is_error:
        message = next((item.text for item in result.content if isinstance(item, TextContent)), "")
        raise StudioError(f"StudioMCP rejected the request: {message[:360] or 'unspecified error'}")
    payloads = [result.structured_content] if result.structured_content is not None else []
    for item in result.content:
        if isinstance(item, TextContent):
            try:
                payloads.append(json.loads(item.text))
            except ValueError:
                payloads.append(item.text)
    return payloads


def studio_instances(result: CallToolResult) -> list[dict]:
    for payload in result_payloads(result):
        if isinstance(payload, dict):
            if payload.get("success") is False:
                raise StudioError(str(payload.get("error", "Could not list Studio sessions"))[:360])
            payload = next((payload[key] for key in ("studios", "instances", "result", "data")
                            if isinstance(payload.get(key), list)), None)
        if isinstance(payload, list):
            rows = {}
            for row in payload:
                if not isinstance(row, dict):
                    raise StudioError("Unrecognized StudioMCP instance entry")
                sid = next((row[key] for key in ("studio_id", "studioId", "id")
                            if isinstance(row.get(key), str) and row[key]), None)
                if sid is None:
                    raise StudioError("StudioMCP instance entry has no Studio ID")
                name = str(row.get("name", row.get("place_name", "")))[:128]
                rows[sid] = {"studio_id": sid, "name": name}
            return list(rows.values())
        if isinstance(payload, str) and (
            "no roblox studio" in payload.lower() or "no studio instances" in payload.lower()
        ):
            return []
    raise StudioError("Unexpected StudioMCP session-list response. Check the installed Studio version.")


def result_frame(result: CallToolResult) -> dict:
    def strings(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for key in ("result", "output", "text", "value", "data"):
                yield from strings(value.get(key))
        elif isinstance(value, list):
            for item in value:
                yield from strings(item)

    for payload in result_payloads(result):
        for candidate in strings(payload):
            _, sep, tail = candidate.partition(RESULT_PREFIX)
            if sep and len(tail) < 70_000:
                try:
                    row, _ = json.JSONDecoder().raw_decode(tail)
                except ValueError:
                    continue
                if isinstance(row, dict) and row.get("ok") is False:
                    raise StudioError(str(row.get("error", "Edit operation failed"))[:360])
                if isinstance(row, dict) and isinstance(row.get("data"), dict):
                    return row["data"]
    raise StudioError("StudioMCP did not return a valid result. Check that the selected Studio "
                      "has an open place and Edit mode is available.")


def underlying_error(exc: Exception) -> str:
    if isinstance(exc, ExceptionGroup) and exc.exceptions:
        return underlying_error(exc.exceptions[0])
    if isinstance(exc, TimeoutError):
        return "StudioMCP timed out. Check Studio and the MCP toggle."
    return (str(exc) or type(exc).__name__)[:360]


class DirectStudio:
    def __init__(
        self,
        process: StdioServerParameters | None = None,
        *,
        timeout: float = 20,
        session_wait: float = SESSION_WAIT_SECS,
        other_windows_wait: float = OTHER_WINDOWS_WAIT_SECS,
    ):
        self.process = process
        self.timeout = timeout
        self.session_wait = session_wait
        self.other_windows_wait = other_windows_wait

    @asynccontextmanager
    async def connected(self, studio_id: str | None = None):
        # Allow time for connection + catalog polling + session polling.
        total_timeout = self.timeout + 2 * self.session_wait
        try:
            with anyio.fail_after(total_timeout):
                async with (
                    stdio_client(self.process or command()) as (reader, writer),
                    ClientSession(reader, writer) as session,
                ):
                    await session.initialize()
                    tools = await session.list_tools()
                    catalog = {tool.name: tool.input_schema for tool in tools.tools}
                    # Poll until LIST appears in the tool catalog (startup race).
                    deadline = time.monotonic() + self.session_wait
                    while LIST not in catalog and time.monotonic() < deadline:
                        await anyio.sleep(SESSION_POLL_INTERVAL)
                        tools = await session.list_tools()
                        catalog = {tool.name: tool.input_schema for tool in tools.tools}
                    studio_session = StudioSession(session, catalog)
                    # Poll until the wanted Studio instance, or any, registers with StudioMCP.
                    if LIST in catalog and self.session_wait > 0:
                        await studio_session.wait_for_session(self.session_wait, studio_id)
                    yield studio_session
        except Exception as exc:
            if isinstance(exc, StudioError):
                raise
            raise StudioError(underlying_error(exc)) from exc


class StudioSession:
    def __init__(self, session, catalog: dict[str, dict]):
        self.session = session
        self.catalog = catalog

    async def call(self, name: str, args: dict) -> CallToolResult:
        schema = self.catalog.get(name)
        if not schema:
            raise StudioError(f"StudioMCP does not advertise {name}. Enable MCP and open a place.")
        required = set(schema.get("required", []))
        if not required <= args.keys() or not args.keys() <= schema.get("properties", {}).keys():
            raise StudioError(f"StudioMCP has an incompatible {name} schema: "
                              f"expected {', '.join(sorted(args)) or '(no arguments)'}")
        result = await self.session.call_tool(name, args)
        if not isinstance(result, CallToolResult):
            raise StudioError(f"Unsupported StudioMCP result type for {name}")
        return result

    async def instances(self) -> list[dict]:
        return studio_instances(await self.call(LIST, {}))

    async def wait_for_session(self, timeout: float, studio_id: str | None = None) -> list[dict]:
        """Poll list_roblox_studios until the wanted session, or any, appears or timeout expires."""
        deadline = time.monotonic() + timeout
        while True:
            rows = await self.instances()
            if any(studio_id in (None, row["studio_id"]) for row in rows):
                return rows
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                if rows:
                    raise StudioError("BIOME_ROBLOX_STUDIO_ID does not match an open Studio session.")
                raise StudioError(
                    "No Studio sessions are connected. Open a place and enable Studio as MCP server."
                )
            await anyio.sleep(min(SESSION_POLL_INTERVAL, remaining))

    async def all_sessions(self, wait: float) -> list[dict]:
        """List the sessions after giving late windows time to connect."""
        deadline = time.monotonic() + wait
        while True:
            rows = await self.instances()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return rows
            await anyio.sleep(min(SESSION_POLL_INTERVAL, remaining))

    async def edit(self, studio_id: str, code: str) -> dict:
        return await self.execute(studio_id, code, datamodel_type="Edit")

    async def execute(self, studio_id: str, code: str, *, datamodel_type: str) -> dict:
        fields = self.catalog.get(RUN, {}).get("properties", {})
        code_arg = next((key for key in ("code", "script", "luau_code") if key in fields), "code")
        model_arg = next((key for key in ("datamodel_type", "data_model_type")
                          if key in fields), "datamodel_type")
        return result_frame(await self.call(RUN, {
            "studio_id": studio_id, model_arg: datamodel_type, code_arg: code,
        }))
