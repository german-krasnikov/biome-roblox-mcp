"""Exercise both profiles over stdio with a subprocess transport fixture."""
import json
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from biome_editor.public_names import public_vocabulary
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

CLI = Path(sys.executable).with_name("rbiome")
STUB = Path(__file__).with_name("fake_studio.py")


@pytest.fixture
def upstream(tmp_path):
    state = {
        "studios": [{"id": "a", "name": "Example"}, {"id": "b", "name": "Example"}],
        "markers": {"a": "test-marker", "b": "other-marker"},
        "places": {
            sid: {"target": {"Position": [-5, 2, 0]}, "control": {"Position": [5, 2, 0]}}
            for sid in ("a", "b")
        },
    }
    file = tmp_path / "studio-state.json"
    file.write_text(json.dumps(state))
    command = json.dumps([sys.executable, str(STUB), str(file)])
    return file, {**os.environ, "BIOME_ROBLOX_MCP_COMMAND": command,
                  "BIOME_ROBLOX_STUDIO_ID": "a", "BIOME_ROBLOX_PROJECT_MARKER": "test-marker"}


@asynccontextmanager
async def tool_session(profile, env):
    parameters = StdioServerParameters(command=str(CLI), args=["serve", "--profile", profile], env=env)
    async with (
        stdio_client(parameters) as (read, write),
        ClientSession(read, write, read_timeout_seconds=60) as session,
    ):
        await session.initialize()
        yield session


async def call(session, tool, args):
    result = await session.call_tool(tool, args)
    assert not result.is_error, result
    data = result.structured_content
    if data is None:
        data = json.loads(result.content[0].text)
    assert isinstance(data, dict), result
    return data


@pytest.mark.asyncio
@pytest.mark.parametrize("profile", ["compact", "full"])
async def test_real_biome_stdio_with_mocked_upstream(profile, upstream):
    file, env = upstream
    async with tool_session(profile, env) as session:
        tools = {tool.name: tool for tool in (await session.list_tools()).tools}
        if profile == "full":
            assert set(tools) == set(public_vocabulary("roblox"))
        assert "execute_luau" not in tools
        if profile == "compact":
            assert "find_nodes" not in tools and "discover_tools" in tools
            discovery = await session.call_tool("discover_tools", {"query": "find_nodes"})
            assert "find_nodes" in discovery.content[0].text
        else:
            assert "find_nodes" in tools and "discover_tools" not in tools
            assert tools["find_nodes"].input_schema["properties"]["limit"]["default"] == 25
        async def invoke(tool, args, *, write=False):
            if profile == "compact":
                return await call(session, "edit_game_tool" if write else "read_game_tool",
                                  {"tool": tool, "args": args, "output": "json"})
            return await call(session, tool, args)

        rows = await invoke("find_nodes", {"pattern": "Mover"})
        assert {row["node_id"] for row in rows["nodes"]} == {"target", "control"}
        bounded = await invoke("find_nodes", {"pattern": "Mover", "limit": 1})
        assert len(bounded["nodes"]) == 1 and bounded["truncated"]
        args = {"node_id": "target", "property": "Position"}
        assert (await invoke("get_node_property", args))["value"] == [-5, 2, 0]
        if profile == "compact":
            forbidden = await session.call_tool("read_game_tool", {
                "tool": "set_node_property", "args": {**args, "value": [18, 2, 0]},
            })
            assert forbidden.is_error
        new = [18, 2, 0]
        assert (await invoke("set_node_property", {**args, "value": new}, write=True))["value"] == new
        assert (await invoke("get_node_property", args))["value"] == new
    state = json.loads(file.read_text())
    assert state["places"]["a"]["control"]["Position"] == [5, 2, 0]
    assert state["places"]["b"]["target"]["Position"] == [-5, 2, 0]


def test_cli_fail_closed_and_offline(tmp_path, upstream):
    file, env = upstream
    before = file.read_bytes()
    def cli(*args, environment=env):
        return subprocess.run([str(CLI), *args], env=environment, cwd=tmp_path,
                              capture_output=True, text=True, timeout=90, check=False)

    assert cli("list").stdout.split() == ["find_nodes", "get_node_property", "set_node_property"]
    assert "limit" in cli("describe", "find_nodes").stdout
    assert json.loads(cli("doctor").stdout)["studio_id"] == "a"
    no_target = cli("doctor", environment={**env, "BIOME_ROBLOX_STUDIO_ID": ""})
    assert no_target.returncode == 1 and "Multiple Studio sessions" in no_target.stdout
    args = json.dumps({"node_id": "target", "property": "Position", "value": [13, 2, 0]})
    bad = cli("call", "set_node_property", args, environment={**env, "BIOME_ROBLOX_STUDIO_ID": "b"})
    assert bad.returncode == 1 and "marker does not match" in bad.stderr
    malformed = cli("call", "set_node_property", args.replace("13", "true"))
    assert malformed.returncode == 1 and "three coordinates" in malformed.stderr
    bad_limit = cli("call", "find_nodes", '{"pattern":"*","limit":51}')
    assert bad_limit.returncode == 1 and "between 1 and 50" in bad_limit.stderr
    assert file.read_bytes() == before
