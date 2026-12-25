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
- Every operation starts its own StudioMCP process and MCP session, then closes them (`bridge.py:35-50`, `studio.py:129-170`), under `rbiome serve` too. Nothing is cached between calls.
- A new StudioMCP process does not know Studio at once. `connected()` polls every 0.5 seconds, up to 15 seconds for `list_roblox_studios` to be advertised and up to 15 for the session named by `BIOME_ROBLOX_STUDIO_ID`, or for a first one (`studio.py:156-165`).
- The StudioMCP child gets the MCP SDK's default environment (`HOME`, `PATH` and a few more), not your `BIOME_*` variables. A custom launcher cannot rely on them.
- The repository contains no Studio plugin and opens no network port of its own.

Default launcher (`studio.py:32-51`): on Windows, `Roblox\mcp.bat` under `LOCALAPPDATA` through `cmd.exe`; elsewhere, `/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP`. `BIOME_ROBLOX_MCP_COMMAND` replaces both.

## Entry points

`cli.py` passes `create_server`, `RobloxBridge`, `TOOL_SPECS` and the skill to `biome_mcp.cli.engine.engine_cli`. `server.py:21-25` builds the server with `biome_editor.engine_profile`.

| Subcommand | Needs Studio | Notes |
|---|---|---|
| `serve` | No, until a tool call | `--profile compact` (default, also for bare `rbiome`) or `full` |
| `list`, `describe`, `skills` | No | Read the local catalog and guide |
| `doctor` | Yes | Probe; exit 1 when the state is `Down` |
| `call` | Yes | `--json` for one machine-readable line. `--limit` caps rows in text output (default 50); it changes neither `--json` output nor the scan. Exception: in text output of `get_scene_tree` it also sets `max_nodes` |
| `tree` | Yes | Calls `get_scene_tree`. Several of its options do not fit this adapter; see [Known limits](README.md#known-limits) |

The full profile lists the six tools of `roblox-tools.biome`. The compact profile lists `discover_tools`, `tool_help`, `read_game_tool` and `edit_game_tool`; writes go through `edit_game_tool`, and `read_game_tool` refuses them. Both profiles also serve the `roblox-scene` skill, the prompts `batch_guide` and `namespace_guide`, and the resource `biome://catalog`.

## One write, end to end

`set_node_property` with `node_id`, `property` and `value`:

1. `_generated.py:119-125`: strict argument types, then `bridge.set_property` through `call_studio`.
2. `runtime.py:9-17`: a `ValueError` becomes an MCP tool error; a result is returned as JSON text and structured content.
3. `bridge.py:119-138`: property allowlist and write access, then the value check for its type.
4. `bridge.py:39-64`: read the marker and the ID, refuse a change that names neither, connect, wait for the named session (or any) in `list_roblox_studios`, choose the session.
5. `bridge.py:24-28`: arguments become JSON, every byte a `\ddd` escape in a Luau string, followed by `scene.luau`.
6. `studio.py:178-189`, `:223-230`: call `execute_luau` with `studio_id`, data model `Edit` and the code. Argument names are taken from the advertised schema, and a call that does not fit the schema is refused.
7. `scene.luau`, in this order:
   - marker (`:42-44`) and Edit mode (`:45-47`);
   - depth-first scan of `Workspace` (`:265-306`);
   - truncated scan, duplicate ID or missing ID stops here (`:293-315`);
   - `BasePart` check (`:341-343`);
   - if the value differs, write it into the `ChangeHistoryService` recording in progress, or open one for it (`:344-371`);
   - read the property again (`:372-378`);
   - return `BIOME_STUDIO_RESULT=` followed by JSON (`:380-382`).
8. `studio.py:94-118`: find that prefix in the reply and return `data`, or raise the script's error.

The other tools take the same path. Each operation has its own branch in `run()`, after the marker and Edit checks:

| Tool | Operation | In `scene.luau` | Needs a unique ID |
|---|---|---|---|
| `doctor` | `probe` | `:48-50` | No |
| `get_place_snapshot` | `snapshot` | `:51-215`: depth-first over six roots, then pages of about 55,000 characters | No |
| `get_scene_tree` | `tree` | `:216-260`: breadth-first from `root` | No |
| `find_nodes` | `find` | `:261-309`: shared scan | No |
| `list_components` | `components` | shared scan, then `:316-340` | Yes |
| `get_node_property` | `get` | shared scan, then `:372-378` | Yes |

The bridge sends the class list `SNAPSHOT_CLASSES` along with each snapshot request (`bridge.py:108-117`). `doctor` returns `state`, `engine`, `place`, `place_id` and `studio_id` (`bridge.py:66-71`).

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
| `_generated.py` | `TOOL_SPECS`, `register_all`, `PROPERTIES`, `PLAYTEST`, `SNAPSHOT_CLASSES` |
| `fake_studio.py` | Test double for StudioMCP; does not run Luau |
| `play_acceptance.py` | Live Play scenario, save and file checks |
| `independent_probe.luau` | Live-test observer, separate from `scene.luau` |
| `test_stdio.py` | Both profiles and the CLI against the fake: tool names, refusals, the other place stays untouched |
| `test_bridge.py` | Argument limits of the tree, `list_components` and the snapshot |
| `test_session_wait.py` | Waiting for a late tool list and session, and giving up |
| `test_snapshot.py` | Snapshot fields, omitted source and paging, against the fake's own copy of the logic |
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
- With several sessions listed and no ID, refuse.
- A change needs a marker or an ID. Windows connect one by one, so a single listed session does not prove that no other one is open.
- No property read or write without proven uniqueness. A truncated scan refuses even after a match.
- The reply holds what Studio reports, not an echo of the request.
- `independent_probe.luau` shares no traversal or property code with `scene.luau`, so a live test does not check the adapter with itself.
- The live harness stops Play only in the place its guards accept (`play_acceptance.py:51-86`).

## Failure behaviour

| Condition | Message starts with | Source |
|---|---|---|
| No launcher | `StudioMCP is not installed at its default path` | `studio.py:50` |
| Bad `BIOME_ROBLOX_MCP_COMMAND` | `BIOME_ROBLOX_MCP_COMMAND must be` | `studio.py:38`, `:42` |
| Over 50 seconds | `StudioMCP timed out` | `studio.py:124-125`, `:146` |
| Tool missing or schema changed | `StudioMCP does not advertise`, `StudioMCP has an incompatible` | `studio.py:180-185` |
| StudioMCP error result | `StudioMCP rejected the request` | `studio.py:55-57` |
| Unknown session-list format | `Unexpected StudioMCP session-list response`, `StudioMCP instance entry`, `Unrecognized StudioMCP instance entry` | `studio.py:68-91` |
| No session after 15 seconds | `No Studio sessions are connected` | `studio.py:205-207` |
| ID not listed within 15 seconds | `BIOME_ROBLOX_STUDIO_ID does not match` | `studio.py:204` |
| Change without marker and ID | `Say which place to change` | `bridge.py:46-49` |
| Several sessions, no ID | `Multiple Studio sessions are open` (lists up to five IDs with place names) | `bridge.py:59-60` |
| Bad glob, limit, ID, property or value | `Name glob`, `limit`, `BiomeId`, `Unsupported property for this operation`, or the property name | `bridge.py:20`, `:76`, `:88`, `:127-137` |
| Bad tree or snapshot argument | `depth`, `max_nodes`, `Root path`, `page must be` | `bridge.py:20`, `:97`, `:99`, `:110` |
| Wrong argument type | `1 validation error for call[` | `_generated.py` types |
| Launcher does not start | The OS error, for example `[Errno 2]` | `studio.py:167-170` |
| Other place | `BiomeProject marker does not match the selected place` | `scene.luau:43` |
| Place is running | `Edit mode required` | `scene.luau:46` |
| Duplicate or missing ID | `BiomeId is ambiguous in Workspace`, `No Workspace descendant has this BiomeId` | `scene.luau:294`, `:314` |
| Scan limit where an ID is needed | `Workspace scan limit exceeded` | `scene.luau:311` |
| Unknown `root` | `Root path segment not found` | `scene.luau:117`, `:224` |
| Snapshot page too high | `page out of range` | `scene.luau:207` |
| Not a part | `This property requires a BasePart` | `scene.luau:342` |
| Undo step cannot start | `Could not start Studio undo recording; no change made` | `scene.luau:361` |
| No result line, or one of 70,000 characters or more | `StudioMCP did not return a valid result` | `studio.py:108-118` |

- Messages from StudioMCP and Luau are cut to 360 characters.
- A failed `rbiome call` exits 1 and writes to stderr. An error from the bridge or Studio follows a log line that contains `Error calling tool`.
- After a timeout or a lost reply, you do not know whether the write happened. Read the value first. Writes set absolute values, so repeating one is safe.

## Extension points

**A new property.** Add a row to `studio-properties.core-data` and regenerate. A new type also needs the type set in `generate.py:38`, a value check in `bridge.py:119-138` and JSON conversion in `scene.luau:346-348` and `:373-377`.

Trap: `scene.luau:341` infers the target class from the type. `string` means any instance; every other type means `BasePart`. A writable string property of a part, or a boolean on something that is not a part, needs an explicit flag.

**A new tool.**

1. Add a `TOOL` block with `FORWARD`, `FUNC` and `LEVEL ALWAYS` to `roblox-tools.biome`. The forward generator accepts `str`, `int`, `float`, `bool` and `Any` arguments.
2. Add the `FUNC` method to `RobloxBridge` and an `operation` branch to `scene.luau` and `fake_studio.py`.
3. Regenerate, then update the name list in `test_stdio.py` and the guide in `server.py`.

Trap: `test_stdio.py` requires the full profile to equal `public_vocabulary("roblox")` from `biome_editor.public_names`, which lists these six tools. A seventh tool needs a change in the shared core and a new pin in `server/pyproject.toml`, `server/uv.lock` and `dsl/biome.project`.

**A new class in the snapshot.** Add a row to `studio-snapshot.core-data` and regenerate. Trap: a class outside the six root services stays invisible until `scene.luau:122-137` visits its service.

**Another transport or timeout.** `RobloxBridge` accepts a `DirectStudio`, which accepts `StdioServerParameters`, `timeout`, `session_wait` and `other_windows_wait` (`bridge.py:32-33`, `studio.py:129-141`).

**Saved-file checker.** `check_saved_demo.py` reads string attributes and `Part` items from XML places. It rejects other attribute types on the objects it inspects.
