"""Opt-in real Studio MCP integration. Open a freshly generated disposable demo first."""
import os
import re
import secrets
from pathlib import Path

import pytest
from play_acceptance import (
    EXPECT,
    SCENARIO,
    assert_snapshot,
    check_saved,
    observe,
    play_test,
    validate_save_target,
)
from roblox_mcp.studio import DirectStudio, result_payloads
from test_stdio import call, tool_session

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(os.environ.get("BIOME_ROBLOX_LIVE") != "1", reason="requires real Roblox Studio"),
]


def fixture():
    marker = os.environ.get("BIOME_ROBLOX_PROJECT_MARKER", "")
    studio_id = os.environ.get("BIOME_ROBLOX_STUDIO_ID", "")
    assert re.fullmatch(r"biome-demo-[0-9a-f]{32}", marker), "Use a fresh generated demo marker"
    assert studio_id, "Set BIOME_ROBLOX_STUDIO_ID to the disposable Studio session"
    return studio_id, marker


async def test_live_studio_stdio():
    studio_id, marker = fixture()
    original = EXPECT["initial_target"]
    # Fresh fractional value with exact binary representation.
    moved = [10 + secrets.randbelow(4000) / 256, *original[1:]]
    file_arg = os.environ.get("BIOME_ROBLOX_PLACE")
    file = Path(file_arg).resolve(strict=True) if file_arg else None
    if file is not None:
        check_saved(file, marker, original[0])
    async with DirectStudio(timeout=120).connected(studio_id) as direct:
        initial = await observe(direct, studio_id, marker)
        assert_snapshot(initial, original, playing=False, collected=False)
        if file is not None:
            rows = {row["studio_id"]: row["name"] for row in await direct.instances()}
            validate_save_target(file, initial["place_id"], rows[studio_id])
        async with tool_session("full", dict(os.environ)) as session:
            matches = await call(session, "find_nodes", {"pattern": SCENARIO["glob"]})
            assert {node["node_id"] for node in matches["nodes"]} == {
                SCENARIO["target_id"], SCENARIO["control_id"],
            }
            args = {"node_id": SCENARIO["target_id"], "property": "Position"}
            assert (await call(session, "get_node_property", args))["value"] == original
            await call(session, "set_node_property", {**args, "value": moved})
        assert_snapshot(await observe(direct, studio_id, marker), moved, playing=False, collected=False)
        print(f"Verified Studio Edit change. expectedX={moved[0]}")
        await play_test(direct, studio_id, marker, moved)
        print("BIOME_DEMO_PLAY_OK")
        if file is not None:
            current = await observe(direct, studio_id, marker)
            assert_snapshot(current, moved, playing=False, collected=False)
            rows = {row["studio_id"]: row["name"] for row in await direct.instances()}
            validate_save_target(file, current["place_id"], rows[studio_id])
            result_payloads(await direct.call("save_place", {"studio_id": studio_id}))
            check_saved(file, marker, moved[0])
        else:
            print("Save not requested. Save the disposable file in Studio to test reopen.")


async def test_live_reopened_place():
    expected = os.environ.get("BIOME_ROBLOX_REOPENED_X")
    if not expected:
        pytest.skip("run after saving and reopening with BIOME_ROBLOX_REOPENED_X set")
    studio_id, marker = fixture()
    async with DirectStudio().connected(studio_id) as direct:
        actual = await observe(direct, studio_id, marker)
    assert_snapshot(actual, [float(expected), *EXPECT["initial_target"][1:]],
                    playing=False, collected=False)
    print("BIOME_DEMO_REOPEN_OK")
