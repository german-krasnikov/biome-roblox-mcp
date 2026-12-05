"""Live Studio scenario orchestration. Expectations originate in playtest.core-data."""
import asyncio
import subprocess
import sys
import time
from pathlib import Path

from roblox_mcp._generated import PLAYTEST
from roblox_mcp.bridge import script
from roblox_mcp.studio import StudioError, result_payloads

SCENARIO = PLAYTEST["SCENARIO"]
EXPECT = PLAYTEST["EXPECT"]
BODY = Path(__file__).with_name("independent_probe.luau").read_text()


def assert_snapshot(data, target, *, playing, collected):
    positions = data["positions"]
    assert positions.get(SCENARIO["target_id"]) == target, f"target: {positions}"
    assert positions.get(SCENARIO["control_id"]) == EXPECT["unchanged_control"], f"control: {positions}"
    assert data["running"] is playing, f"wrong game mode: {data}"
    score = EXPECT["collected_score" if collected else "initial_score"]
    assert data["score"] == score, f"wrong score: {data}"
    assert data["can_touch"] is not collected, f"wrong token touch state: {data}"


async def observe(direct, studio_id, marker, *, model="Edit", touch=False):
    return await direct.execute(
        studio_id,
        script({"marker": marker, "score_name": SCENARIO["score_name"],
                "token_name": SCENARIO["token_name"], "touch": touch}, BODY),
        datamodel_type=model,
    )


async def await_snapshot(getter, ready, *, timeout=10):
    until = time.monotonic() + timeout
    last = None
    while time.monotonic() < until:
        try:
            last = await getter()
        except StudioError as exc:
            last = exc
        else:
            if ready(last):
                return last
        await asyncio.sleep(0.25)
    raise AssertionError(f"Studio did not reach the expected mode/state: {last}")


async def play_test(direct, studio_id, marker, target):
    async def server_snapshot():
        return await observe(direct, studio_id, marker, model="Server")

    async def edit_snapshot():
        return await observe(direct, studio_id, marker)

    # Guard the selected window before a native lifecycle operation.
    assert_snapshot(await edit_snapshot(), target, playing=False, collected=False)
    requested_play = False
    try:
        # Mark the attempt before sending it. A lost reply can still leave Studio playing.
        requested_play = True
        result_payloads(await direct.call("start_stop_play", {"studio_id": studio_id, "is_start": True}))
        pre = await await_snapshot(server_snapshot, lambda row: row["running"] and row["player_ready"])
        assert_snapshot(pre, target, playing=True, collected=False)
        await observe(direct, studio_id, marker, model="Server", touch=True)
        picked = await await_snapshot(server_snapshot, lambda row: row["score"] != EXPECT["initial_score"])
        assert_snapshot(picked, target, playing=True, collected=True)
        await observe(direct, studio_id, marker, model="Server", touch=True)
        await asyncio.sleep(1.25)
        assert_snapshot(await server_snapshot(), target, playing=True, collected=True)
    finally:
        if requested_play:
            # Refuse to stop a different place. If Start never took effect, no Stop is needed.
            try:
                playing = await server_snapshot()
            except StudioError:
                assert_snapshot(await edit_snapshot(), target, playing=False, collected=False)
            else:
                if playing["running"]:
                    result_payloads(await direct.call(
                        "start_stop_play", {"studio_id": studio_id, "is_start": False},
                    ))
    after = await await_snapshot(edit_snapshot, lambda row: not row["running"])
    assert_snapshot(after, target, playing=False, collected=False)



def validate_save_target(path, place_id, studio_name):
    assert type(place_id) is int and place_id == 0, "save requires a local place with PlaceId 0"
    assert path.suffix.casefold() == ".rbxlx", "save requires an explicit .rbxlx file"
    studio_name = studio_name.strip().replace("\\", "/")
    assert Path(studio_name).name.casefold() in {path.name.casefold(), path.stem.casefold()}, (
        f"Studio display name does not match the disposable file name: {studio_name!r}"
    )


def check_saved(path, marker, x):
    checker = Path(__file__).resolve().parents[2] / "scripts" / "check_saved_demo.py"
    subprocess.run([sys.executable, str(checker), str(path), marker, str(x)], check=True)
