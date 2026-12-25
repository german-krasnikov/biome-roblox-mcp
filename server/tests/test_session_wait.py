"""TDD: DirectStudio polls list_tools and list_roblox_studios until Studio is ready."""
import json
import os
import sys
from pathlib import Path

import pytest
from mcp import StdioServerParameters
from roblox_mcp.bridge import RobloxBridge
from roblox_mcp.studio import DirectStudio

STUB = Path(__file__).with_name("fake_studio.py")


def _make_bridge(state_file: Path, session_wait: float = 5) -> RobloxBridge:
    process = StdioServerParameters(command=sys.executable, args=[str(STUB), str(state_file)])
    return RobloxBridge(DirectStudio(process, session_wait=session_wait))


@pytest.mark.asyncio
async def test_bridge_waits_for_delayed_tool_and_session(tmp_path, monkeypatch):
    """Bridge succeeds even when list_roblox_studios and sessions appear after several polls."""
    for key in list(os.environ):
        if key.startswith("BIOME_ROBLOX_"):
            monkeypatch.delenv(key, raising=False)
    state = {
        "studios": [{"id": "a", "name": "Example"}],
        "markers": {"a": None},
        "places": {"a": {}},
        "tool_list_delay": 2,
        "session_delay": 1,
    }
    file = tmp_path / "studio-state.json"
    file.write_text(json.dumps(state))
    result = await _make_bridge(file).probe_status()
    assert result["state"] == "Up", f"expected Up but got: {result}"


@pytest.mark.asyncio
async def test_bridge_fails_closed_when_session_never_arrives(tmp_path, monkeypatch):
    """Bridge raises StudioError (state=Down) when no Studio session appears within session_wait."""
    for key in list(os.environ):
        if key.startswith("BIOME_ROBLOX_"):
            monkeypatch.delenv(key, raising=False)
    state = {
        "studios": [{"id": "a", "name": "Example"}],
        "markers": {"a": None},
        "places": {"a": {}},
        "session_delay": 999,  # will never return sessions within session_wait=0
    }
    file = tmp_path / "studio-state.json"
    file.write_text(json.dumps(state))
    # session_wait=0 → no polling allowed → must fail immediately
    result = await _make_bridge(file, session_wait=0).probe_status()
    assert result["state"] == "Down"
    assert "No Studio sessions" in result["message"]
