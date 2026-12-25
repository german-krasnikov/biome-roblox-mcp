"""TDD: DirectStudio polls list_tools and list_roblox_studios until Studio is ready."""
import json
import os
import sys
from pathlib import Path

import pytest
from mcp import StdioServerParameters
from roblox_mcp.bridge import RobloxBridge
from roblox_mcp.studio import DirectStudio, StudioError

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


@pytest.fixture
def two_windows(tmp_path, monkeypatch):
    """Window a is connected. Window b connects three polls later."""
    for key in list(os.environ):
        if key.startswith("BIOME_ROBLOX_"):
            monkeypatch.delenv(key, raising=False)
    file = tmp_path / "studio-state.json"
    file.write_text(json.dumps({
        "studios": [{"id": "a", "name": "Lobby"}],
        "late_studios": [{"id": "b", "name": "Arena"}],
        "late_delay": 3,
        "markers": {"a": None, "b": None},
        "places": {sid: {"target": {"Position": [0, 0, 0]}} for sid in ("a", "b")},
    }))
    return file


def _positions(file: Path) -> dict:
    places = json.loads(file.read_text())["places"]
    return {sid: place["target"]["Position"] for sid, place in places.items()}


@pytest.mark.asyncio
async def test_a_change_waits_for_the_window_with_the_given_id(two_windows, monkeypatch):
    monkeypatch.setenv("BIOME_ROBLOX_STUDIO_ID", "b")
    await _make_bridge(two_windows).set_property("target", "Position", [1, 2, 3])
    assert _positions(two_windows) == {"a": [0, 0, 0], "b": [1, 2, 3]}


@pytest.mark.asyncio
async def test_an_unknown_id_is_refused_after_the_wait(two_windows, monkeypatch):
    monkeypatch.setenv("BIOME_ROBLOX_STUDIO_ID", "gone")
    with pytest.raises(StudioError, match="does not match an open Studio session"):
        await _make_bridge(two_windows, session_wait=2).set_property("target", "Position", [1, 2, 3])
    assert json.loads(two_windows.read_text())["late_delay"] == 0, "gave up before the second window connected"
    assert _positions(two_windows) == {"a": [0, 0, 0], "b": [0, 0, 0]}


@pytest.mark.asyncio
async def test_a_change_needs_a_marker_or_an_id(two_windows):
    """One listed window does not prove that no other one is open."""
    bridge = _make_bridge(two_windows)
    with pytest.raises(StudioError, match="BIOME_ROBLOX_PROJECT_MARKER"):
        await bridge.set_property("target", "Position", [1, 2, 3])
    assert _positions(two_windows) == {"a": [0, 0, 0], "b": [0, 0, 0]}
    assert (await bridge.get_node_property("target", "Position"))["value"] == [0, 0, 0]


@pytest.mark.asyncio
@pytest.mark.parametrize("marker", ["lobby", "arena"])
async def test_a_marker_is_enough_and_refuses_another_place(two_windows, monkeypatch, marker):
    state = json.loads(two_windows.read_text())
    two_windows.write_text(json.dumps({**state, "markers": {"a": "lobby", "b": "arena"}}))
    monkeypatch.setenv("BIOME_ROBLOX_PROJECT_MARKER", marker)
    change = _make_bridge(two_windows).set_property("target", "Position", [1, 2, 3])
    if marker == "lobby":
        await change
    else:
        with pytest.raises(StudioError, match="marker does not match"):
            await change
    assert _positions(two_windows) == {"a": [1, 2, 3] if marker == "lobby" else [0, 0, 0], "b": [0, 0, 0]}


@pytest.mark.asyncio
@pytest.mark.parametrize("marker", [None, "lobby", "arena"])
async def test_doctor_names_every_window_that_connects(two_windows, monkeypatch, marker):
    """This is where people look up the ID, so a late window must not be missing."""
    if marker:
        monkeypatch.setenv("BIOME_ROBLOX_PROJECT_MARKER", marker)
    status = await _make_bridge(two_windows).probe_status()
    assert status["state"] == "Down"
    assert "a = Lobby, b = Arena" in status["message"]
