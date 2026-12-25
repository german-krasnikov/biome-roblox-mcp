# Maintainer guide

This repository is a Biome adapter for Roblox Studio, built on Roblox's local StudioMCP server. It has six commands. `get_scene_tree`, `find_nodes` and `get_place_snapshot` read a place without IDs; `list_components`, `get_node_property` and `set_node_property` address one instance by its `BiomeId` attribute, and only the last one writes. An optional project marker makes every Studio call refuse a place whose `Workspace` attribute `BiomeProject` differs.

## Where things live

| Path | Content |
|---|---|
| [server/src/roblox_mcp/](../server/src/roblox_mcp/) | Runtime: CLI, MCP server, bridge, StudioMCP transport, the Luau script |
| [server/tests/](../server/tests/) | Offline tests, a fake StudioMCP, opt-in live tests |
| [server/pyproject.toml](../server/pyproject.toml), `server/uv.lock` | Package, pinned core dependency, locked versions |
| [dsl/](../dsl/) | Tool catalog, property, snapshot and playtest data, generator, content lock |
| [scripts/](../scripts/) | Demo place generator, saved-file checker, manual Luau check |
| [.github/workflows/verify.yml](../.github/workflows/verify.yml) | CI: content lock, lint, offline tests |
| [docs/assets/](../docs/assets/) | Images of the start page |
| `test-project/` | Your disposable places. Ignored by Git, like every `*.rbxl` and `*.rbxlx` file |

## Which file owns which fact

| Fact | Owner | Change together with |
|---|---|---|
| Tool names, arguments, effects, descriptions, bridge method | [roblox-tools.biome](../dsl/roblox-tools.biome) | Regenerate; `public_vocabulary("roblox")` in the pinned core must hold the same names; `test_stdio.py` checks both |
| Property allowlist, types, read or write | [studio-properties.core-data](../dsl/studio-properties.core-data) | Type set in `generate.py`, codecs in `bridge.py`, conversion in `scene.luau` |
| Classes and properties in a snapshot | [studio-snapshot.core-data](../dsl/studio-snapshot.core-data) | A new value type needs a case in `typedValue`, a new service an entry in the root list, both in `scene.luau` |
| Argument validation, row limit range, ID and glob length | `bridge.py` | Argument descriptions in `roblox-tools.biome`; `scene.luau` repeats the 128 limit on the IDs it returns |
| Glob rules, scan limits, place and Edit guards, undo, read-back, snapshot services and page size | `scene.luau` | Nothing generated |
| Time limits: 20 seconds for work, 15 seconds each for the tool list and the session, 3 for other windows in `doctor` | `studio.py`: `timeout`, `SESSION_WAIT_SECS`, `OTHER_WINDOWS_WAIT_SECS` | [README.md](../README.md) names the sum, 50 seconds |
| Guide text served to agents | `server.py`, `BATCH_SKILL` | Names `Position` and `Size`; does not mention the tree, `list_components` or the snapshot |
| Live scenario selectors and expected values | [playtest.core-data](../dsl/playtest.core-data) | `make_demo.py`, `check_saved_demo.py`, `verify_demo.luau`, `test_play_acceptance.py`, `test_demo_files.py` and the examples in `server.py` repeat the values |
| Refusal message, demo part names and values shown to users | `scene.luau`, `make_demo.py` | `fake_studio.py` and `test_stdio.py` keep their own copy of the message; [README.md](../README.md); the SVG text in `docs/assets/`, edited by hand (no generator here) |
| Core revision | `server/pyproject.toml` | `server/uv.lock` and the `CONSTRUCTS` line in `dsl/biome.project` |
| Compiler revision | `TOOLCHAIN` line in `dsl/biome.project` | `dsl/project.lock` |
| Package version 0.1.0, Python 3.11 or newer | `server/pyproject.toml` | Run `uv lock --project server`, because CI uses `--locked`. CI runs Python 3.12 and uv 0.12.1 |

## Generated files: never edit

| File | Written by |
|---|---|
| `server/src/roblox_mcp/_generated.py` | `dsl/generate.py` |
| `dsl/content-lock.json` | `dsl/generate.py` |
| `dsl/project.lock` | The DSL compiler |
| `server/uv.lock` | `uv lock --project server` |

The content lock hashes seven files in `dsl/`, including `generate.py` itself, and `_generated.py`. If you change one of them without regenerating, CI fails. Do not edit hashes by hand. So without the compiler you cannot change a tool, a property, a snapshot class, the live-scenario values or the core revision: CI stays red until someone regenerates.

## Commands

Run them from the repository root. They need [uv](https://docs.astral.sh/uv/), Git and, on the first run, network access to GitHub and PyPI.

```sh
uv sync --project server --locked
uv run --project server rbiome list
uv run --project server rbiome describe set_node_property
```

Test local changes with `uv run --project server`. An `rbiome` installed with `uv tool install` is a copy, resolved without `uv.lock`. Restart `serve` after an edit; it loads `scene.luau` once, at start.

The gates CI runs, without a Studio:

```sh
uv run --project server --locked ruff check dsl scripts server/src server/tests
uv run --project server --locked pytest -c server/pyproject.toml -q server/tests --ignore=server/tests/test_live.py -n 3 --dist load
uv run --no-project --python '>=3.11' python - <<'EOF'
import hashlib, json, pathlib, tomllib
lock = json.loads(pathlib.Path("dsl/content-lock.json").read_text())
for name, digest in {**lock["sources"], **lock["targets"]}.items():
    assert digest == "sha256:" + hashlib.sha256(pathlib.Path(name).read_bytes()).hexdigest(), name
core, = (p for p in tomllib.loads(pathlib.Path("server/uv.lock").read_text())["package"]
         if p["name"] == "biome-editor-core")
line, = (l for l in pathlib.Path("dsl/biome.project").read_text().splitlines()
         if l.startswith("CONSTRUCTS EXT "))
assert line.split()[-1] == core["source"]["git"].split("#")[-1], "core pins differ"
EOF
```

The test command reports 37 passed. If you let pytest collect `test_live.py` too, it reports 37 passed and 2 skipped. None of these tests runs `scene.luau`: `fake_studio.py` stands in for Studio and has its own copy of the marker check, the tree limit and the snapshot pages. The [live test](#live-acceptance) covers `find_nodes` and reading and writing `Position` in the right place. Nothing automated covers, in the real script, the tree, `list_components`, the snapshot, duplicate IDs, scan limits, the `BasePart` refusal, the Edit mode refusal, undo, `doctor` or the other properties. Check by hand the one you change.

Regeneration, only after a change in `dsl/`:

```sh
python3 dsl/generate.py
python3 dsl/generate.py --check
```

It needs Node, a `biome-game-engine-core-mcp` checkout beside this repository and the `biome-dsl` compiler, whose tool files must equal the `TOOLCHAIN` revision in `dsl/biome.project`. The compiler is not public, so tests and lint are the gates you can run without it. `BIOME_DSL_ROOT` points to another compiler checkout and `BIOME_NODE` to another Node binary.

## Environment variables

| Name | Read in | Meaning |
|---|---|---|
| `BIOME_ROBLOX_MCP_COMMAND` | `studio.py` | JSON string array that replaces the StudioMCP launcher |
| `BIOME_ROBLOX_STUDIO_ID` | `bridge.py` | Studio session to use, waited for up to 15 seconds. Required when several are open. Empty means unset |
| `BIOME_ROBLOX_PROJECT_MARKER` | `bridge.py` | Expected `Workspace` attribute `BiomeProject`. Unset means no check, and then a change needs the ID. Empty is an error |
| `BIOME_ROBLOX_LIVE` | `test_live.py` | `1` enables the live tests |
| `BIOME_ROBLOX_PLACE` | `test_live.py` | Disposable `.rbxlx` file to check and save |
| `BIOME_ROBLOX_REOPENED_X` | `test_live.py` | Enables the reopen test with this expected X |
| `BIOME_DSL_ROOT`, `BIOME_NODE` | `generate.py` | Compiler checkout and Node binary |

The server reads the first three from its own process. For an MCP client, set them in the client's server entry.

## Live acceptance

`verify.yml` says the live instructions are in the README; they are here. They need a signed-in Roblox Studio. What has passed so far is under [Runs in a real Studio](#runs-in-a-real-studio). Use only disposable places: the test edits, plays and can save the one you select.

A marker you chose yourself, such as `lobby` from the quick start, does not work here. The live tests require a generated one: `biome-demo-` and 32 hexadecimal digits.

1. Generate a place without `--marker`. The script needs Python 3.10 or newer (`zip(strict=True)`), hence the `uv run` form.

   ```sh
   uv run --no-project --python '>=3.10' scripts/make_demo.py test-project/Acceptance.rbxlx
   export BIOME_ROBLOX_PROJECT_MARKER=biome-demo-...   # the printed value
   ```

2. Open the file in Studio and enable Studio as MCP server. Read the session ID and set it; the tests require it even with one window.

   ```sh
   uv run --project server rbiome doctor
   export BIOME_ROBLOX_STUDIO_ID=...                   # studio_id from the reply
   ```

3. Optional negative control: generate a second place under another name and open it too. Read from it while your marker still names the first. `BIOME_ROBLOX_STUDIO_ID= uv run --project server rbiome doctor` lists the open IDs.

   ```sh
   BIOME_ROBLOX_STUDIO_ID=SECOND_ID uv run --project server rbiome call get_node_property '{"node_id":"target","property":"Position"}'
   ```

   It must fail with `BiomeProject marker does not match the selected place`.

4. Run the scenario. Set `BIOME_ROBLOX_PLACE` first if you want the harness to save the file and check it on disk.

   ```sh
   export BIOME_ROBLOX_PLACE=test-project/Acceptance.rbxlx   # optional
   BIOME_ROBLOX_LIVE=1 uv run --project server pytest -c server/pyproject.toml -s server/tests/test_live.py -k studio_stdio
   ```

   The test moves `target` to a new X through Biome over stdio and reads both `Mover` parts in Edit and Server. It starts Play, puts the player above the coin twice, expects a score of 1, stops Play and checks Edit state again. Note the printed `expectedX`, after `Verified Studio Edit change`. Success prints `BIOME_DEMO_PLAY_OK`.

5. If you did not set `BIOME_ROBLOX_PLACE`, check the file yourself. Run the command once before you save: it must fail with `Saved positions differ`. Save in Studio and run it again: it prints `BIOME_DEMO_FILE_OK`.

   ```sh
   uv run --no-project --python '>=3.10' scripts/check_saved_demo.py test-project/Acceptance.rbxlx "$BIOME_ROBLOX_PROJECT_MARKER" EXPECTED_X
   ```

6. Close the place and reopen it (macOS: `open -a RobloxStudio test-project/Acceptance.rbxlx`). Read the session ID again if it changed, then:

   ```sh
   BIOME_ROBLOX_LIVE=1 BIOME_ROBLOX_REOPENED_X=EXPECTED_X uv run --project server pytest -c server/pyproject.toml -s server/tests/test_live.py -k reopened
   ```

   Success prints `BIOME_DEMO_REOPEN_OK`.

Before the harness saves, it requires PlaceId 0, an `.rbxlx` path and a Studio session named after the file (`play_acceptance.py`, `validate_save_target`).

Manual fallback: [verify_demo.luau](../scripts/verify_demo.luau) in Studio's Command Bar. Set its `expectedX` to the value of your run first; the file holds 12.375. Run it in Edit (`BIOME_DEMO_EDIT_OK`) or in Server during Play (`BIOME_DEMO_PLAY_OK`). It does not check the marker.

## Runs in a real Studio

These are the maintainer's notes from the commits named below. No log, Studio version or test place is kept in this repository.

| Date | Commit | What ran | Result |
|---|---|---|---|
| December 5, 2026 | `705c030` | `test_live.py -k studio_stdio` on a disposable place | Passed through the write and Play. Save and reopen are not mentioned |
| December 5, 2026 | `705c030` | Undo after `set_node_property` | The original value came back |
| December 5, 2026 | `705c030` | Ten one-shot `rbiome call get_node_property` | 10 of 10 passed, 3.6 to 4.6 seconds each. Without the session wait: 1 of 7 |
| December 6, 2026 | `63fa23e` | `get_place_snapshot` on a copy of an obby place | One page with 50 instances and seven script sources |

Not recorded: the marker refusal, the Edit mode refusal, save and reopen, several open windows, Windows, a call through an AI client.

## Known limits

Unless the table above covers it, behaviour inside Studio is read from the source.

- Six commands. All but the snapshot see `Workspace` only. No create, delete, reparent, script editing, play control, save or publish.
- Writes: `Position`, `Size`, `Anchored`, `CanCollide`, `Transparency` on a `BasePart`. `get_node_property` reads those, plus `Name` and `ClassName` on any instance.
- `Position` and `Size` take three numbers from -1000000 to 1000000, and `Size` values must be positive. `Transparency` is 0 to 1. `Anchored` and `CanCollide` take JSON booleans.
- An instance needs a string attribute `BiomeId`, 1 to 128 UTF-8 bytes, unique in `Workspace`. No command adds it.
- The place check is off until you set a marker. A copied place file keeps its marker, so two open copies pass the same check. Set `BIOME_ROBLOX_STUDIO_ID` then.
- The check covers this adapter only. A client that is also connected to [Roblox's MCP server](https://create.roblox.com/docs/studio/mcp) can change places through it.
- A scan stops after 10,000 instances or does not go below depth 32. `find_nodes` then returns `truncated: true`; `list_components`, property reads and writes are refused.
- `get_scene_tree` returns depth 3 and 200 nodes by default, 10 and 500 at most, breadth first, counting the root. `truncated` reports the node cap only, not levels cut off by `depth`. Text output asks for 50 nodes instead of 200, in `rbiome tree`, `rbiome call` and the compact profile. Use JSON output, or raise `--limit` (`limit` in the compact profile); `max_nodes` alone still prints 50 rows.
- The tree is not split into pages. A reply of 70,000 characters or more fails with `StudioMCP did not return a valid result`. 500 nodes with names of 80 and IDs of 37 characters are too many; 200 of them fit.
- Of the options of `rbiome tree`, only `--json`, `--depth`, `--limit`, `--fields`, `--etag` and `--if-none-match` fit this adapter. `--root`, `--children`, `--summary`, `--ids` and `--no-ids` fail. For a subtree, use `rbiome call get_scene_tree '{"root":"Folder1/SubFolder"}'`.
- `root` is a name path below `Workspace`, at most 128 bytes, and takes the first child with each name. `Workspace` itself is not part of it, and a name that contains `/` cannot be reached.
- `list_components` returns `Position`, `Size`, `Anchored` and `Transparency` for a part, and names and classes of its direct children, without their IDs.
- Text output, the default of `rbiome call` and the compact profile, shows 50 rows and 16,000 bytes of a snapshot. Ask for JSON (`--json`, or `output: "json"`) to get a whole page.
- `get_place_snapshot` covers `Workspace`, `Lighting`, `ServerScriptService`, `StarterGui`, `ReplicatedStorage` and `StarterPlayerScripts`. It returns script source unless `include_source` is false, so secrets in scripts reach the client. It has no instance or depth limit and scans again for every page. Other services, such as `ServerStorage`, are left out. Classes that are not in `studio-snapshot.core-data`, such as `MeshPart`, come with empty `props`.
- Defect: `studio-snapshot.core-data` lists `Players` and `StarterPlayer`, but `scene.luau` never visits these two, so their values are missing.
- Defect: pages are cut near 55,000 characters, but an instance is never split. One whose JSON has about 70,000 characters or more makes its page fail with `StudioMCP did not return a valid result`. In JSON a newline, tab or quote counts twice, so a script can fail from about 60,000 characters.
- Without `BIOME_ROBLOX_STUDIO_ID` the session wait ends when the first Studio appears. A read then uses that window, even if another one connects later. A change is refused unless a marker or an ID is set. `doctor` waits three more seconds and lists every window that has connected by then. How far apart real windows connect is not measured.
- `find_nodes` returns 25 rows by default and 50 at most, with no positions. It also returns `truncated: true` when more instances match than `limit`. Its glob folds ASCII case only.
- One operation has 50 seconds, including the start of a new StudioMCP process: 20 for work and twice 15 for waiting. With no Studio connected it fails after about 15.
- Every operation starts StudioMCP again, also under `rbiome serve`, and pays the wait for Studio to join it. That was about 4 seconds per call in the run above.
- `execute_luau` normally holds an undo recording already, and a change is written into it. Otherwise the script opens its own, and makes no change if that cannot start. A request equal to the current value writes nothing.
- The reply is read from the object after the write, so it can differ from the request if Studio adjusts the value.
- The compact `edit_game_tool` description comes from the shared library and mentions `execute_batch`. This adapter registers no such tool.
- The Windows launcher and the `save_place` arguments have no recorded run against Studio.

## Other files

- [architecture.md](architecture.md): processes, one request end to end, invariants, failures, extension points.
- [README.md](../README.md): the page for users.
