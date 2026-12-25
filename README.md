# Biome MCP for Roblox Studio

**Change the exact Roblox part you mean, and read the new value back.**

Roblox Studio MCP server and CLI for Claude Code, Codex, Cursor and other AI clients · macOS (Windows untested) · runs on your machine · free, MIT license

[![Two Roblox places, arena and lobby, each with two parts named Mover. A request meant only for lobby is refused in arena, where nothing moves. In lobby the part with the ID target moves past its twin to 12.375, 2, 0, and the twin stays.](docs/assets/film.svg)](#see-a-place-say-no)

Illustration of the documented commands. The project marker stays `lobby`; `BIOME_ROBLOX_STUDIO_ID` points at `arena` first, then at `lobby`. [Try the refusal yourself](#see-a-place-say-no).

Let your AI client read the object tree and the scripts of an open place. Give a part an ID, then move, resize, fade or anchor it. Set a project marker, and Biome refuses to work in a place that does not carry it. It uses Roblox's official Studio MCP server and adds no plugin.

[Quick start](#quick-start) · [Your own place](#use-it-in-your-own-place) · [Limits](#limits-and-safety) · [Biome or Roblox's own MCP](#roblox-studio-mcp-or-biome)

## Quick start

In a small demo place, you move one of two parts that share a name. You need Roblox Studio with a signed-in account, Git and [uv](https://docs.astral.sh/uv/getting-started/installation/), which downloads the right Python for you. The commands are for a macOS terminal.

**Early version.** The maintainer's [notes](AI/README.md#runs-in-a-real-studio) record a read, a move, an undo and a playtest in a real Studio on December 5, 2026. The refusal below is tested only against a simulated Studio, which also produced the replies shown here. Start with the demo place, not with your own game.

**1. Install the `rbiome` command and make the demo place.**

```sh
git clone https://github.com/german-krasnikov/biome-roblox-mcp.git
cd biome-roblox-mcp
uv tool install ./server
uv run --no-project --python '>=3.10' scripts/make_demo.py test-project/Lobby.rbxlx --marker lobby
export BIOME_ROBLOX_PROJECT_MARKER=lobby
```

`lobby` is the project marker, a name stored in the demo place. The last line tells Biome to work only in a place with that marker.

**`rbiome: command not found`?** Run `uv tool update-shell` and open a new terminal. Then return to this folder and repeat the `export` line.

**2. Open the place in Studio.** Close other Studio windows and open `test-project/Lobby.rbxlx`. In **Assistant**, open **… > Manage MCP Servers** or **… > Settings > MCP Servers**, depending on your version. Turn on **Enable Studio as MCP server**.

**3. Check the connection.**

```sh
rbiome doctor
```

Look for `"state": "Up"`. Each command needs a few seconds to reach Studio, and gives up after about 15 if no Studio is connected. **Not connecting?** With `"state": "Down"`, the `message` beside it gives the reason. Check that the switch from step 2 is on, that only one Studio window is open, and that it holds `Lobby.rbxlx`.

**4. Move the blue part.**

```sh
rbiome call set_node_property '{
  "node_id": "target",
  "property": "Position",
  "value": [12.375, 2, 0]
}' --json
```

The blue `Mover` jumps past its purple twin to 12.375, 2, 0. The reply holds the position read back from Studio:

```json
{"node_id":"target","property":"Position","value":[12.375,2,0]}
```

<details>
<summary>Several Studio windows, another Studio location, install without a clone</summary>

- **Several windows.** `rbiome doctor` lists up to five IDs with their place names in `message`. Set `BIOME_ROBLOX_STUDIO_ID` to the one you want, and Biome waits up to 15 seconds for that window. Without an ID, Biome uses the window that connects first. It changes a place there only if your marker fits, so two open copies of one place need the ID. A window can get a new ID when its place closes.
- **Another location.** Biome looks for Roblox's MCP server in `/Applications/RobloxStudio.app` on macOS and in `%LOCALAPPDATA%\Roblox\mcp.bat` on Windows. For any other path, set `BIOME_ROBLOX_MCP_COMMAND` to a JSON array such as `["/path/to/StudioMCP"]`.
- **No clone.** This installs the command without the demo place:

  ```sh
  uv tool install "git+https://github.com/german-krasnikov/biome-roblox-mcp.git#subdirectory=server"
  ```

</details>

## See a place say no

After the quick start, the open place carries the marker `lobby`. Now act as if you meant another place, and tell Biome to expect `arena`:

```sh
BIOME_ROBLOX_PROJECT_MARKER=arena \
rbiome call set_node_property \
  '{"node_id":"target","property":"Position","value":[-5,2,0]}' --json
```

The command fails with exit code 1, and the part stays where it is. The message ends with:

```text
BiomeProject marker does not match the selected place
```

Now run it again without the first line. Your terminal still expects `lobby`, so the part moves back to -5, 2, 0.

The check runs inside Studio, in the same script as the edit, before anything changes. It works only when you set a marker. Without a marker, Biome changes nothing unless you name the window with `BIOME_ROBLOX_STUDIO_ID`.

## Connect Claude Code, Codex or Cursor

For Claude Code or Codex, run one of these. The marker goes into the client's configuration, because an `export` in another terminal may not reach it.

**Claude Code**

```sh
claude mcp add --scope user roblox -e BIOME_ROBLOX_PROJECT_MARKER=lobby \
  -- rbiome serve --profile compact
```

**Codex**

```sh
codex mcp add roblox --env BIOME_ROBLOX_PROJECT_MARKER=lobby \
  -- rbiome serve --profile compact
```

<details>
<summary>Cursor and other clients that read an <code>mcpServers</code> block</summary>

For Cursor, put this into `~/.cursor/mcp.json`. If the file already has an `mcpServers` block, add only the `roblox` entry. This entry has not been tried in Cursor yet.

```json
{
  "mcpServers": {
    "roblox": {
      "command": "rbiome",
      "args": ["serve", "--profile", "compact"],
      "env": { "BIOME_ROBLOX_PROJECT_MARKER": "lobby" }
    }
  }
}
```

</details>

Restart the client, keep the demo place open and ask:

```text
Find the parts named Mov* in Roblox Studio.
Move target to 12.375, 2, 0 and tell me the position you read back.
```

## Use it in your own place

Close the demo and open your place. Look at it first, without IDs and without the demo's marker:

```sh
unset BIOME_ROBLOX_PROJECT_MARKER
rbiome tree --json
```

You get names, classes and IDs from Workspace, three levels deep. To change a part or read a single object, give it a unique ID, and the place a marker. For a part named `Lamp` directly in Workspace, run this in Studio's Command Bar:

```lua
workspace.Lamp:SetAttribute("BiomeId", "lamp")
workspace:SetAttribute("BiomeProject", "my-place")
```

Save the place to keep both. Then set the same marker in your terminal and read the part:

```sh
export BIOME_ROBLOX_PROJECT_MARKER=my-place
rbiome call get_node_property '{"node_id":"lamp","property":"Position"}' --json
```

Change `lobby` to `my-place` in your AI client's configuration too. For several places, add one entry per place, each with its own marker. If they are open at the same time, each entry also needs its `BIOME_ROBLOX_STUDIO_ID`.

A copied place keeps its marker, so set a different one in the copy.

## What you can ask for

Replace the example IDs with your own.

- **See the tree.** "Show me what is in Workspace." You get 50 objects at first. Your AI can ask for up to 500.
- **Read the place.** "Take a snapshot and explain the scripts." You get objects, attributes, tags and script source from Workspace, Lighting, ServerScriptService, StarterGui, ReplicatedStorage and StarterPlayerScripts. Ask for JSON output if the reply is cut.
- **Look inside an object.** "What is inside `door`?" You get its direct children and attributes.
- **Find by name.** "Find everything named `Door*`." You get the name, class and ID of each match in Workspace, 25 by default and 50 at most. `*` and `?` are wildcards.
- **Move.** "Move `lamp` to 0, 10, 0." Sets `Position`.
- **Resize.** "Make `platform` 12 by 1 by 8 studs." Sets `Size`.
- **Fade, let players through, anchor.** "Make `glass` half transparent." Sets `Transparency`, `CanCollide` or `Anchored`.

In a terminal, `rbiome list` shows the six commands behind these requests. `rbiome describe set_node_property` shows what one of them expects.

## How it works

[![You ask to move the part target. Biome adds the project marker lobby and asks Roblox Studio. Studio checks the place and the ID, moves target past its twin and sends the new position back: 12.375, 2, 0.](docs/assets/how-it-works.svg)](AI/architecture.md)

1. Your AI client calls Biome, a Python MCP server on your machine. In a terminal, `rbiome` makes the same call.
2. Biome reaches Studio through Roblox's own local MCP server. It accepts no Luau from the caller.
3. Inside Studio, one [fixed script](server/src/roblox_mcp/scene.luau) checks the marker, if you set one, and looks for exactly one part with your ID. If either check fails, nothing changes.
4. The script sets the property, reads it again and returns that value.

## Limits and safety

- **The place check needs a marker.** Without one, Biome still reads the first open place it finds. Set the marker in every terminal and AI client you use.
- **It covers Biome only.** If your client is also connected to Roblox's own MCP server, that server can still change any place you can open.
- **It changes five properties, nothing else:** `Position`, `Size`, `Transparency`, `CanCollide` and `Anchored`. It does not create, delete, write scripts, playtest, save or publish.
- **A snapshot sends your script source to your AI client.** Ask for `include_source: false` to leave it out. Only [these classes](dsl/studio-snapshot.core-data) come with properties, so a MeshPart has no position or size.
- **Very long replies fail.** One script above about 60,000 characters, or a tree of several hundred objects with long names, can be too much.
- **Undo.** Studio's Undo restores the old value. If Biome cannot record an undo step, it changes nothing.
- **Edit mode only.** The code refuses to work while the place is running. Not yet confirmed in a real Studio.
- **Large places.** Above 10,000 objects in Workspace or deeper than 32 levels, anything that needs an ID is refused, because Biome cannot prove that the ID is unique.
- **Timeout.** If Studio does not answer within 50 seconds, the outcome is unknown. Read the value, or run the same command again: it sets the same value.

## Roblox Studio MCP or Biome?

Checked December 25, 2026, against [Roblox's documentation](https://create.roblox.com/docs/studio/mcp).

- **Choose Roblox's Studio MCP server** for scripts, playtests, screenshots, assets and building. It is built into Studio.
- **Choose Biome** for small changes to parts you have tagged, with an optional check that the right place is open. Your AI sends an ID, a property and a value, not Luau code.

Both can read the object tree and scripts.

## Contributing

The most useful contribution right now is a recorded run of the refusal, and of save and reopen, in a real Studio. The steps are under [Live acceptance](AI/README.md#live-acceptance). For the source map, tests and generated files, start with [AI/README.md](AI/README.md).

## More from Biome

| Repository | What it does |
|---|---|
| [unity-biome-mcp](https://github.com/german-krasnikov/unity-biome-mcp) | Edit and playtest an open Unity project from an AI client, a terminal or a chat in the editor |
| [biome-godot-mcp](https://github.com/german-krasnikov/biome-godot-mcp) | Read and edit an open Godot .NET scene from an AI client or a terminal |
| [biome-cocos-mcp](https://github.com/german-krasnikov/biome-cocos-mcp) | Edit Cocos Creator scenes and assets from an MCP client or a terminal |
| [biome-construct3-mcp](https://github.com/german-krasnikov/biome-construct3-mcp) | Read a Construct 3 folder project and move its instances |
| [biome-mcp](https://github.com/german-krasnikov/biome-mcp) | The Python framework under these servers |
| [biome-html](https://github.com/german-krasnikov/biome-html) | Play the browser games built with these engines |

## License

[MIT](LICENSE)
