"""Negative controls for the live acceptance verdicts, without Roblox Studio."""
import pytest
from play_acceptance import assert_snapshot

MOVED = [12.375, 2, 0]
EDIT = {"positions": {"target": MOVED, "control": [5, 2, 0]},
        "running": False, "score": 0, "can_touch": True}


def test_reject_stale_place():
    stale = {**EDIT, "positions": {**EDIT["positions"], "target": [-5, 2, 0]}}
    with pytest.raises(AssertionError, match="target"):
        assert_snapshot(stale, MOVED, playing=False, collected=False)


def test_reject_control_change():
    bad = {**EDIT, "positions": {**EDIT["positions"], "control": [1, 2, 0]}}
    with pytest.raises(AssertionError, match="control"):
        assert_snapshot(bad, MOVED, playing=False, collected=False)


def test_reject_duplicate_score_and_false_game_mode():
    assert_snapshot(EDIT, MOVED, playing=False, collected=False)
    valid = {**EDIT, "running": True, "score": 1, "can_touch": False}
    assert_snapshot(valid, MOVED, playing=True, collected=True)
    with pytest.raises(AssertionError, match="score"):
        assert_snapshot({**valid, "score": 2}, MOVED, playing=True, collected=True)
    with pytest.raises(AssertionError, match="mode"):
        assert_snapshot(valid, MOVED, playing=False, collected=False)
    with pytest.raises(AssertionError, match="token"):
        assert_snapshot({**valid, "can_touch": True}, MOVED, playing=True, collected=True)


@pytest.mark.asyncio
async def test_live_scenario_stops_play_after_runtime_regression(monkeypatch):
    from mcp_types import CallToolResult
    from play_acceptance import play_test

    class Model:
        def __init__(self):
            self.running = False
            self.score = 0
            self.calls = []

        async def call(self, tool, args):
            assert tool == "start_stop_play" and args["studio_id"] == "selected"
            self.running = args["is_start"]
            self.calls.append(self.running)
            return CallToolResult(content=[])

    model = Model()

    async def observe(direct, studio_id, marker, *, model="Edit", touch=False):
        assert studio_id == "selected" and marker == "chosen"
        assert (model == "Server") is direct.running
        if touch:
            direct.score = 2  # Game bug: one pickup was counted twice.
        return {**EDIT, "running": direct.running, "player_ready": direct.running,
                "score": direct.score, "can_touch": direct.score == 0}

    monkeypatch.setattr("play_acceptance.observe", observe)
    with pytest.raises(AssertionError, match="score"):
        await play_test(model, "selected", "chosen", MOVED)
    assert model.calls == [True, False]
    assert not model.running


@pytest.mark.parametrize(
    ("place_id", "name", "match"),
    [(1234, "Fixture.rbxlx", "local place"), (0, "Other.rbxlx", "file name")],
)
def test_save_refuses_nonlocal_or_other_place(place_id, name, match, tmp_path):
    from play_acceptance import validate_save_target

    with pytest.raises(AssertionError, match=match):
        validate_save_target(tmp_path / "Fixture.rbxlx", place_id, name)
