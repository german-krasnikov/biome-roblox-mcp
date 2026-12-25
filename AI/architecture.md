# Architecture

Bare file names are in [server/src/roblox_mcp/](../server/src/roblox_mcp/), [server/tests/](../server/tests/), [dsl/](../dsl/) or [scripts/](../scripts/). Setup, gates and limits are in [README.md](README.md).

## Processes and transports

```text
MCP client ── stdio ──> rbiome serve ─┐
                                      ├─ stdio MCP ─> StudioMCP ─> Roblox Studio (Luau, Edit)
terminal ──> rbiome call / doctor ────┘
```

- `rbiome` and `roblox-mcp` are the same entry point, `roblox_mcp.cli:main`.
- `rbiome serve` is the MCP server. `rbiome call` builds the same server object in process and invokes it, without a second Biome process.
- Every operation starts its own StudioMCP process and MCP session, then closes them (`bridge.py:35-44`, `studio.py:122-142`). Nothing is cached between calls.
- The StudioMCP child gets the MCP SDK's default environment (`HOME`, `PATH` and a few more), not your `BIOME_*` variables. A custom launcher cannot rely on them.
- The repository contains no Studio plugin and opens no network port of its own.

Default launcher (`studio.py:25-44`): on Windows, `Roblox\mcp.bat` under `LOCALAPPDATA` through `cmd.exe`; elsewhere, `/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP`. `BIOME_ROBLOX_MCP_COMMAND` replaces both.

## Entry points

`cli.py` passes `create_server`, `RobloxBridge`, `TOOL_SPECS` and the skill to `biome_mcp.cli.engine.engine_cli`. `server.py:21-25` builds the server with `biome_editor.engine_profile`.

| Subcommand | Needs Studio | Notes |
|---|---|---|
| `serve` | No, until a tool call | `--profile compact` (default, also for bare `rbiome`) or `full` |
| `list`, `describe`, `skills` | No | Read the local catalog and guide |
| `doctor` | Yes | Probe; exit 1 when the state is `Down` |
| `call` | Yes | `--json` for one machine-readable line. `--limit` caps rows in text output (default 50); it changes neither `--json` output nor the scan |
| `tree` | Not available | Fails with `Unknown tool get_scene_tree` |

The full profile lists `find_nodes`, `get_node_property` and `set_node_property`. The compact profile lists `discover_tools`, `tool_help`, `read_game_tool` and `edit_game_tool`; writes go through `edit_game_tool`, and `read_game_tool` refuses them. Both profiles also serve the `roblox-scene` skill, the prompts `batch_guide` and `namespace_guide`, and the resource `biome://catalog`.

## One write, end to end

`set_node_property` with `node_id`, `property` and `value`:

1. `_generated.py:72-87`: strict argument types, then `bridge.set_property` through `call_studio`.
2. `runtime.py:9-17`: a `ValueError` becomes an MCP tool error; a result is returned as JSON text and structured content.
3. `bridge.py:91-110`: property allowlist and write access, then the value check for its type.
4. `bridge.py:39-60`: read the marker, connect, call `list_roblox_studios`, choose the session.
5. `bridge.py:24-28`: arguments become JSON, every byte a `\ddd` escape in a Luau string, followed by `scene.luau`.
6. `studio.py:150-176`: call `execute_luau` with `studio_id`, data model `Edit` and the code. Argument names are taken from the advertised schema, and a call that does not fit the schema is refused.
7. `scene.luau`, in this order:
   - marker (`:42-44`) and Edit mode (`:45-47`);
   - depth-first scan of `Workspace` (`:55-96`);
   - truncated scan, duplicate ID or missing ID stops here (`:82-105`);
   - `BasePart` check (`:106-108`);
   - if the value differs, write it inside a `ChangeHistoryService` recording (`:109-127`);
   - read the property again (`:128-134`);
   - return `BIOME_STUDIO_RESULT=` followed by JSON (`:136-138`).
8. `studio.py:87-111`: find that prefix in the reply and return `data`, or raise the script's error.

Reads follow the same path with operation `get`. `find_nodes` uses operation `find` and needs no unique ID. `doctor` uses `probe` and returns `state`, `engine`, `place`, `place_id` and `studio_id` (`bridge.py:62-67`).

## Module map

| File | Owns |
|---|---|
| `__init__.py` | Empty package marker |
| `cli.py` | Entry point |
| `server.py` | Server construction and the agent guide |
| `runtime.py` | Tool result and error wrapping |
| `bridge.py` | Validation, session selection, script assembly |
| `studio.py` | Launcher, MCP client, reply parsing, `StudioError` |
| `scene.luau` | Everything that runs inside Studio |
| `_generated.py` | `TOOL_SPECS`, `register_all`, `PROPERTIES`, `PLAYTEST` |
| `fake_studio.py` | Test double for StudioMCP; does not run Luau |
| `play_acceptance.py` | Live Play scenario, save and file checks |
| `independent_probe.luau` | Live-test observer, separate from `scene.luau` |
| `test_stdio.py` | Both profiles and the CLI against the fake: tool names, refusals, the other place stays untouched |
| `test_demo_files.py` | `make_demo.py` output, checked by `check_saved_demo.py` |
| `test_play_acceptance.py` | Live-harness verdicts, Stop and save guards, without Studio |
| `test_live.py` | Opt-in scenario and reopen check in a real Studio |

Server profiles, discovery and the CLI come from the pinned packages `biome-editor-core` and `biome-mcp`, which are not in this tree.

## Invariants

- One fixed script does the reading and writing, not StudioMCP's own inspector: names do not tell siblings apart, and the inspector returns more than one property.
- The caller never supplies Luau. User data enters Studio only through the byte-escaped JSON line, and `execute_luau` is not exposed as a tool.
- Invalid arguments are refused before a StudioMCP process starts.
- `run()` in `scene.luau` never yields: guards, scan and write happen in one execution.
- Marker and Edit checks come before any scan or write.
- With several sessions and no ID, refuse. Never pick the first one.
- No write without proven uniqueness. A truncated scan refuses even after a match.
- The reply holds what Studio reports, not an echo of the request.
- `independent_probe.luau` shares no traversal or property code with `scene.luau`, so a live test does not check the adapter with itself.
- The live harness stops Play only in the place its guards accept (`play_acceptance.py:51-86`).

## Failure behaviour

| Condition | Message starts with | Source |
|---|---|---|
| No launcher | `StudioMCP is not installed at its default path` | `studio.py:43` |
| Bad `BIOME_ROBLOX_MCP_COMMAND` | `BIOME_ROBLOX_MCP_COMMAND must be` | `studio.py:31`, `:35` |
| Over 20 seconds | `StudioMCP timed out` | `studio.py:117-118` |
| Tool missing or schema changed | `StudioMCP does not advertise`, `StudioMCP has an incompatible` | `studio.py:152-157` |
| StudioMCP error result | `StudioMCP rejected the request` | `studio.py:48-50` |
| Unknown session-list format | `Unexpected StudioMCP session-list response`, `StudioMCP instance entry`, `Unrecognized StudioMCP instance entry` | `studio.py:61-84` |
| No session | `No Studio sessions are connected` | `bridge.py:47` |
| Unknown ID | `BIOME_ROBLOX_STUDIO_ID does not match` | `bridge.py:51` |
| Several sessions, no ID | `Multiple Studio sessions are open` (lists up to five IDs) | `bridge.py:55-56` |
| Bad glob, limit, ID, property or value | `Name glob`, `limit`, `BiomeId`, `Unsupported property for this operation`, or the property name | `bridge.py:19`, `:72`, `:84`, `:99-109` |
| Wrong argument type | `1 validation error for call[` | `_generated.py` types |
| Launcher does not start | The OS error, for example `[Errno 2]` | `studio.py:139-142` |
| Other place | `BiomeProject marker does not match the selected place` | `scene.luau:43` |
| Place is running | `Edit mode required` | `scene.luau:46` |
| Duplicate or missing ID | `BiomeId is ambiguous in Workspace`, `No Workspace descendant has this BiomeId` | `scene.luau:84`, `:104` |
| Scan limit on get or set | `Workspace scan limit exceeded` | `scene.luau:101` |
| Not a part | `This property requires a BasePart` | `scene.luau:107` |
| Undo step cannot start | `Could not start Studio undo recording; no change made` | `scene.luau:118` |
| No result line, or one of 70,000 characters or more | `StudioMCP did not return a valid result` | `studio.py:101-111` |

- Messages from StudioMCP and Luau are cut to 360 characters.
- A failed `rbiome call` exits 1 and writes to stderr. An error from the bridge or Studio follows a log line that contains `Error calling tool`.
- After a timeout or a lost reply, you do not know whether the write happened. Read the value first. Writes set absolute values, so repeating one is safe.

## Extension points

**A new property.** Add a row to `studio-properties.core-data` and regenerate. A new type also needs the type set in `generate.py:38`, a value check in `bridge.py:91-110` and JSON conversion in `scene.luau:111-113` and `:129-133`.

Trap: `scene.luau:106` infers the target class from the type. `string` means any instance; every other type means `BasePart`. A writable string property of a part, or a boolean on something that is not a part, needs an explicit flag.

**A new tool.**

1. Add a `TOOL` block with `FORWARD`, `FUNC` and `LEVEL ALWAYS` to `roblox-tools.biome`. The forward generator accepts `str`, `int`, `float` and `Any` arguments.
2. Add the `FUNC` method to `RobloxBridge` and an `operation` branch to `scene.luau` and `fake_studio.py`.
3. Regenerate, then update the name list in `test_stdio.py` and the guide in `server.py`.

Trap: `test_stdio.py` requires the full profile to equal `public_vocabulary("roblox")` from `biome_editor.public_names`, which lists these three tools. A fourth tool needs a change in the shared core and a new pin in `server/pyproject.toml`, `server/uv.lock` and `dsl/biome.project`.

**Another transport or timeout.** `RobloxBridge` accepts a `DirectStudio`, which accepts `StdioServerParameters` and `timeout` (`bridge.py:32-33`, `studio.py:122-125`).

**Saved-file checker.** `check_saved_demo.py` reads string attributes and `Part` items from XML places. It rejects other attribute types on the objects it inspects.
