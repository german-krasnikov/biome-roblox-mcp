# Biome MCP for Roblox Studio

A Biome editor adapter for the official local StudioMCP transport. It exposes three generated engine commands through the shared compact/full MCP profiles and the shared engine CLI.

| Command | Scope |
| --- | --- |
| `find_nodes` | Find Workspace descendants by name glob. `*` and `?` work, with ASCII case folding. Returns at most 50 rows and reports truncation. |
| `get_node_property` | Read a single supported Edit property by a unique string `BiomeId` attribute. |
| `set_node_property` | Write and read back one supported Edit property with Studio undo recording. Does not save or publish. |

Use the returned `node_id` to distinguish same-named instances. Untagged instances are visible but not addressable for property tools. IDs must be unique across Workspace. Ambiguous IDs, oversized scans, and unavailable Studio sessions fail closed.

## Install and connect

Install from this checkout and run the CLI from any directory.

```sh
uv tool install /absolute/path/to/biome-roblox-mcp/server
rbiome list
rbiome describe find_nodes
rbiome skills roblox-scene
```

Open a place in Roblox Studio. In Assistant settings, find MCP Servers and enable **Studio as MCP server**. The bridge defaults to the official StudioMCP executable on macOS and the Roblox MCP launcher on Windows. Set `BIOME_ROBLOX_MCP_COMMAND` to a JSON command array for a non-default installation. [Roblox Studio MCP setup](https://create.roblox.com/docs/studio/mcp)

```sh
rbiome doctor
rbiome call find_nodes '{"pattern":"Mov*","limit":10}' --json
rbiome call get_node_property '{"node_id":"target","property":"Position"}' --json
rbiome call set_node_property '{"node_id":"target","property":"Position","value":[12.375,2,0]}' --json
```

If more than one Studio is connected, set `BIOME_ROBLOX_STUDIO_ID` explicitly. `doctor` reports ambiguity and candidate IDs. Set `BIOME_ROBLOX_PROJECT_MARKER` for operations that must target a particular place. The adapter checks this value against the selected Studio's Workspace `BiomeProject` attribute inside every Edit operation. It never writes to the first of several sessions by default.

**One-shot CLI behaviour (measured 2026-12-05).** Each `rbiome call` starts a fresh StudioMCP process and waits up to 15 s for the tool catalog and Studio session to appear within that one connection. Measured with Studio open and MCP enabled: 10 of 10 one-shot `get_node_property` calls succeeded, each in 3.6–4.6 s (avg ~4 s). Before this fix: 1 of 7 succeeded without a background host. If you run many quick one-shot calls in a loop, each will incur the ~4 s startup wait. For high-frequency automation, keep one long-lived StudioMCP process running in the background: `(sleep 3600 | /Applications/RobloxStudio.app/Contents/MacOS/StudioMCP) &`. With that process alive, calls complete in under 1 s because Studio is already registered. The MCP server (`rbiome serve`) holds its connection open for the whole session and is unaffected.

For MCP clients, configure the command `rbiome` with `serve --profile compact` or `serve --profile full`. Compact exposes shared discovery and read/write dispatch. Full exposes the three native names. `roblox-mcp` is an alias for `rbiome`. The shared CLI's `tree` command requires an engine tree surface, which Roblox does not register.

The property source is [studio-properties.core-data](dsl/studio-properties.core-data). The editor adapter uses fixed internal Luau because names alone do not distinguish sibling instances, and the native inspector returns more than a single property. The caller cannot supply Luau, and returned rows and scan depth are bounded. `Name` and `ClassName` are read-only. Writable properties apply to `BasePart`: `Position`, `Size`, `Anchored`, `CanCollide`, and `Transparency`. Coordinates are JSON arrays and properties use Roblox capitalization.

## Local demo and acceptance

Generate a disposable copy with its own marker for each run. Do not copy your baseline demo into a second open Studio with the same marker.

```sh
python3 scripts/make_demo.py test-project/Acceptance.rbxlx
```

1. Open that file in Studio and enable Studio MCP. Set `BIOME_ROBLOX_PROJECT_MARKER` to the value printed by the generator. Use `rbiome doctor` to find the connected ID, then set `BIOME_ROBLOX_STUDIO_ID` explicitly. For a targeting negative control, open a second demo generated separately and point the adapter at its ID while retaining the original marker. An Edit call should be rejected.
2. Run `BIOME_ROBLOX_LIVE=1 uv run --project server pytest -c server/pyproject.toml -s server/tests/test_live.py -k studio_stdio`. It writes a fresh coordinate through Biome MCP stdio and reads both instances independently in Edit and Server. It starts Play, moves the player above the coin twice so normal physics drives collection, checks that the score changes from 0 to 1 without a second increment, stops Play, and confirms Edit state. Successful output includes `Verified Studio Edit change` and `BIOME_DEMO_PLAY_OK`. If `execute_luau` already holds a ChangeHistory recording (the normal case in Studio 2026+), the adapter applies the property directly into that recording so undo still works; `GetCanUndo()` returns true and `ChangeHistoryService:Undo()` restores the original value.
3. To exercise native save, set `BIOME_ROBLOX_PLACE=test-project/Acceptance.rbxlx` before step 2. The harness checks the baseline file and marker, then requires a matching Studio name and a local PlaceId before native save and independent on-disk verification. If the file variable was omitted, save the copy locally in Studio. Run `python3 scripts/check_saved_demo.py test-project/Acceptance.rbxlx "$BIOME_ROBLOX_PROJECT_MARKER" EXPECTED_X`. As a negative control the same command against a baseline with unchanged coordinates must fail.
4. Close the saved copy in Studio, reopen it (on macOS, `open -a RobloxStudio test-project/Acceptance.rbxlx`), refresh the Studio ID if necessary, then run `BIOME_ROBLOX_LIVE=1 BIOME_ROBLOX_REOPENED_X=EXPECTED_X uv run --project server pytest -c server/pyproject.toml -s server/tests/test_live.py -k reopened`. It requires `BIOME_DEMO_REOPEN_OK` from independent Edit reads. A manual Command Bar fallback is available in [verify_demo.luau](scripts/verify_demo.luau).

The initial installation was checked against official StudioMCP initialization. The Studio sign-in screen prevented acquiring a live place and tool catalog on the initial machine. The tests with a simulated Studio subprocess exercise Biome full and compact stdio, session selection, marker mismatch, stable IDs, and input validation, but do not count as a Studio write, saved/reopened place, or playtest.

## Develop

`dsl/roblox-tools.biome` owns the public catalog, effects, typed arguments, and native dispatch. `dsl/studio-properties.core-data` owns the property allowlist and write types. `dsl/playtest.core-data` declares demo selectors and independent playtest expectations. Python provides the official stdio transport and type codecs. The Luau binding owns native traversal, property mutation, and Studio undo recording. Generate the runtime from the pinned sibling `biome-dsl` and `biome-game-engine-core-mcp` checkouts listed in [biome.project](dsl/biome.project). Do not edit the generated Python module.

```sh
python3 dsl/generate.py
python3 dsl/generate.py --check
uv run --project server pytest -c server/pyproject.toml -n 3 --dist load
uv run --project server ruff check server dsl scripts
```
