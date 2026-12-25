# Maintainer guide

This repository is a Biome adapter for Roblox Studio, built on Roblox's local StudioMCP server. It has three commands: `find_nodes`, `get_node_property` and `set_node_property`, and it addresses an instance by its `BiomeId` attribute. An optional project marker makes every Studio call refuse a place whose `Workspace` attribute `BiomeProject` differs.

## Where things live

| Path | Content |
|---|---|
| [server/src/roblox_mcp/](../server/src/roblox_mcp/) | Runtime: CLI, MCP server, bridge, StudioMCP transport, the Luau script |
| [server/tests/](../server/tests/) | Offline tests, a fake StudioMCP, opt-in live tests |
| [server/pyproject.toml](../server/pyproject.toml), `server/uv.lock` | Package, pinned core dependency, locked versions |
| [dsl/](../dsl/) | Tool catalog, property and playtest data, generator, content lock |
| [scripts/](../scripts/) | Demo place generator, saved-file checker, manual Luau check |
| [.github/workflows/verify.yml](../.github/workflows/verify.yml) | CI: content lock, lint, offline tests |
| [docs/assets/](../docs/assets/) | Images of the start page |
| `test-project/` | Your disposable places. Ignored by Git, like every `*.rbxl` and `*.rbxlx` file |

## Which file owns which fact

| Fact | Owner | Change together with |
|---|---|---|
| Tool names, arguments, effects, descriptions, bridge method | [roblox-tools.biome](../dsl/roblox-tools.biome) | Regenerate; `test_stdio.py` lists the names |
| Property allowlist, types, read or write | [studio-properties.core-data](../dsl/studio-properties.core-data) | Type set in `generate.py`, codecs in `bridge.py`, conversion in `scene.luau` |
| Argument validation, row limit range, ID and glob length | `bridge.py` | Argument descriptions in `roblox-tools.biome`; `scene.luau` repeats the 128 limit on the IDs it returns |
| Glob rules, scan limits, place and Edit guards, undo, read-back | `scene.luau` | Nothing generated |
| Guide text served to agents | `server.py`, `BATCH_SKILL` | Names `Position` and `Size` |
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

The content lock hashes six files in `dsl/`, including `generate.py` itself, and `_generated.py`. If you change one of them without regenerating, CI fails. Do not edit hashes by hand. So without the compiler you cannot change a tool, a property, the live-scenario values or the core revision: CI stays red until someone regenerates.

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
uv run --project server --locked pytest -c server/pyproject.toml -q server/tests --ignore=server/tests/test_live.py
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

The test command reports 10 passed. If you let pytest collect `test_live.py` too, it reports 10 passed and 2 skipped. None of these tests runs `scene.luau`: `fake_studio.py` stands in for Studio and has its own copy of the marker check. The [live test](#live-acceptance) covers `find_nodes` and reading and writing `Position` in the right place. Nothing automated covers duplicate IDs, scan limits, the `BasePart` refusal, the Edit mode refusal, undo, `doctor` or the other properties. Check by hand the one you change.

Regeneration, only after a change in `dsl/`:

```sh
python3 dsl/generate.py
python3 dsl/generate.py --check
```

It needs Node, a `biome-game-engine-core-mcp` checkout beside this repository and the `biome-dsl` compiler, each at the revision in `dsl/biome.project`. The compiler is not public, so tests and lint are the gates you can run without it. `BIOME_DSL_ROOT` points to another compiler checkout and `BIOME_NODE` to another Node binary.

## Environment variables

| Name | Read in | Meaning |
|---|---|---|
| `BIOME_ROBLOX_MCP_COMMAND` | `studio.py` | JSON string array that replaces the StudioMCP launcher |
| `BIOME_ROBLOX_STUDIO_ID` | `bridge.py` | Studio session to use. Required when several are open. Empty means unset |
| `BIOME_ROBLOX_PROJECT_MARKER` | `bridge.py` | Expected `Workspace` attribute `BiomeProject`. Unset means no check. Empty is an error |
| `BIOME_ROBLOX_LIVE` | `test_live.py` | `1` enables the live tests |
| `BIOME_ROBLOX_PLACE` | `test_live.py` | Disposable `.rbxlx` file to check and save |
| `BIOME_ROBLOX_REOPENED_X` | `test_live.py` | Enables the reopen test with this expected X |
| `BIOME_DSL_ROOT`, `BIOME_NODE` | `generate.py` | Compiler checkout and Node binary |

The server reads the first three from its own process. For an MCP client, set them in the client's server entry.

## Live acceptance

`verify.yml` says the live instructions are in the README; they are here. No completed run is recorded in this repository. The steps come from the test code and need a signed-in Roblox Studio. Use only disposable places: the test edits, plays and can save the one you select.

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

   The test moves `target` to a new X through Biome over stdio and reads both `Mover` parts in Edit and Server. It starts Play, puts the player above the coin twice, expects a score of 1, stops Play and checks Edit state again. Note the printed `expectedX`. Success prints `BIOME_DEMO_PLAY_OK`.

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

## Known limits

Behaviour inside Studio is read from the source here. No run in a real Studio confirms it.

- Three commands, on `Workspace` descendants only. No create, delete, reparent, script editing, play control, save or publish.
- Writes: `Position`, `Size`, `Anchored`, `CanCollide`, `Transparency` on a `BasePart`. Reads: those, plus `Name` and `ClassName` on any instance.
- `Position` and `Size` take three numbers from -1000000 to 1000000, and `Size` values must be positive. `Transparency` is 0 to 1. `Anchored` and `CanCollide` take JSON booleans.
- An instance needs a string attribute `BiomeId`, 1 to 128 UTF-8 bytes, unique in `Workspace`. No command adds it.
- The place check is off until you set a marker. A copied place file keeps its marker.
- The check covers this adapter only. A client that is also connected to [Roblox's MCP server](https://create.roblox.com/docs/studio/mcp) can change places through it.
- A scan stops after 10,000 instances or does not go below depth 32. `find_nodes` then returns `truncated: true`; property reads and writes are refused.
- `find_nodes` returns 25 rows by default and 50 at most, with no positions. It also returns `truncated: true` when more instances match than `limit`. Its glob folds ASCII case only.
- One operation has 20 seconds, including the start of a new StudioMCP process.
- A change opens one undo step, and is not made if the step cannot start. A request equal to the current value writes nothing and opens none.
- The reply is read from the object after the write, so it can differ from the request if Studio adjusts the value.
- The compact `edit_game_tool` description comes from the shared library and mentions `execute_batch`. This adapter registers no such tool.
- Windows launcher, session-list format and the `start_stop_play` and `save_place` arguments have not been exercised against Studio.

## Other files

- [architecture.md](architecture.md): processes, one request end to end, invariants, failures, extension points.
- [README.md](../README.md): the page for users.
