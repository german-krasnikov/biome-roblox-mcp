"""StudioMCP-shaped subprocess fixture. Does not execute Luau or test Studio APIs."""
import json
import re
import sys
from pathlib import Path

STATE = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def _snapshot_items(place: dict, allowlist: dict, include_source: bool) -> list:
    """Build a flat list of snapshot items from the fake place state."""
    items = []
    for nid, obj in place.items():
        class_name = obj.get("ClassName", "Part")
        props = {}
        for prop in allowlist.get(class_name, []):
            if prop == "Source" and not include_source:
                continue
            if prop in obj:
                props[prop] = obj[prop]
        items.append({
            "path": "Workspace/" + obj.get("Name", nid),
            "class": class_name,
            "name": obj.get("Name", nid),
            "props": props,
            "attributes": {"BiomeId": nid},
            "tags": [],
        })
    return items


def _paginate(items: list, char_limit: int) -> list:
    """Split items into pages under char_limit chars each."""
    pages, page, chars = [], [], 2
    for item in items:
        encoded = json.dumps(item)
        if chars + len(encoded) + 2 > char_limit and page:
            pages.append(page)
            page, chars = [], 2
        page.append(item)
        chars += len(encoded) + 2
    if page:
        pages.append(page)
    return pages


def descriptor(name, fields):
    return {"name": name, "inputSchema": {"type": "object",
            "required": fields, "properties": {key: {"type": "string"} for key in fields}}}


def fixture(method, params):
    if method == "initialize":
        return {"protocolVersion": params["protocolVersion"], "capabilities": {"tools": {}},
                "serverInfo": {"name": "fake-studio", "version": "test"}}
    state = json.loads(STATE.read_text())
    if method == "tools/list":
        delay = state.get("tool_list_delay", 0)
        if delay > 0:
            state["tool_list_delay"] = delay - 1
            STATE.write_text(json.dumps(state))
            # Simulate StudioMCP not yet advertising list_roblox_studios.
            return {"tools": [descriptor("execute_luau", ["studio_id", "datamodel_type", "code"])]}
        return {"tools": [descriptor("list_roblox_studios", []),
                          descriptor("execute_luau", ["studio_id", "datamodel_type", "code"])]}
    if method != "tools/call":
        raise ValueError(method)
    if params["name"] == "list_roblox_studios":
        delay = state.get("session_delay", 0)
        if delay > 0:
            state["session_delay"] = delay - 1
            STATE.write_text(json.dumps(state))
            # Simulate Studio not yet connected to this StudioMCP process.
            return {"content": [{"type": "text", "text": json.dumps([])}]}
        # A second window can connect to the same StudioMCP process some polls later.
        late = state.get("late_delay", 0)
        if late > 0:
            state["late_delay"] = late - 1
            STATE.write_text(json.dumps(state))
        shown = state["studios"] + (state.get("late_studios", []) if late <= 0 else [])
        return {"content": [{"type": "text", "text": json.dumps(shown)}]}
    sent = params["arguments"]
    assert sent["datamodel_type"] == "Edit"
    assert sent["studio_id"] in {studio["id"] for studio in state["studios"] + state.get("late_studios", [])}
    line = sent["code"].splitlines()[0]
    payload = bytes(map(int, re.findall(r"\\(\d{3})", line)))
    args = json.loads(payload)
    packet = {"ok": True}
    if args.get("marker") != state["markers"][sent["studio_id"]]:
        packet = {"ok": False, "error": "BiomeProject marker does not match the selected place"}
    elif args["operation"] == "probe":
        packet["data"] = {"place": "Example", "place_id": 0}
    elif args["operation"] == "find":
        rows = [{"node_id": key, "name": "Mover", "class_name": "Part"}
                for key in state["places"][sent["studio_id"]]]
        packet["data"] = {"nodes": rows[:args["limit"]], "truncated": len(rows) > args["limit"]}
    elif args["operation"] in {"get", "set"}:
        obj = state["places"][sent["studio_id"]][args["node_id"]]
        prop = args["property"]
        if args["operation"] == "set":
            obj[prop] = args["value"]
            STATE.write_text(json.dumps(state))
        packet["data"] = {"node_id": args["node_id"], "property": prop, "value": obj[prop]}
    elif args["operation"] == "tree":
        all_children = [
            {"name": "Mover", "class_name": "Part", "biome_id": nid, "children": []}
            for nid in state["places"][sent["studio_id"]]
        ]
        max_nodes = args.get("max_nodes", 200)
        # Root counts as node 1 (matches Luau: count starts at 1,
        # loop breaks when count >= maxNodes before adding a child).
        slots = max(0, max_nodes - 1)
        truncated = len(all_children) > slots
        packet["data"] = {
            "tree": {
                "name": "Workspace",
                "class_name": "Workspace",
                "biome_id": None,
                "children": all_children[:slots],
            },
            "truncated": truncated,
        }
    elif args["operation"] == "components":
        nid = args["node_id"]
        if nid not in state["places"][sent["studio_id"]]:
            packet = {"ok": False, "error": "No Workspace descendant has this BiomeId"}
        else:
            obj = state["places"][sent["studio_id"]][nid]
            packet["data"] = {
                "node_id": nid,
                "name": "Mover",
                "class_name": "Part",
                "children": [],
                "attributes": {"BiomeId": nid},
                "properties_summary": {
                    "Position": obj.get("Position", [0, 0, 0]),
                    "Size": [4.0, 1.0, 2.0],
                    "Anchored": False,
                    "Transparency": 0.0,
                },
            }
    elif args["operation"] == "snapshot":
        page_idx = args.get("page", 0)
        include_source = args.get("include_source", True)
        allowlist = args.get("allowlist", {})
        items = _snapshot_items(state["places"][sent["studio_id"]], allowlist, include_source)
        # Paginate at 55000 chars
        pages = _paginate(items, 55000)
        if not pages:
            pages = [[]]
        if page_idx < 0 or page_idx >= len(pages):
            packet = {"ok": False, "error": f"page out of range (0..{len(pages)-1})"}
        else:
            packet["data"] = {
                "page": page_idx,
                "pages": len(pages),
                "done": page_idx == len(pages) - 1,
                "items": pages[page_idx],
            }
    else:
        raise ValueError(args)
    return {"content": [{"type": "text", "text": "BIOME_STUDIO_RESULT=" + json.dumps(packet)}]}


if __name__ == "__main__":
    for line in sys.stdin:
        call = json.loads(line)
        if "id" not in call:
            continue
        reply = {"jsonrpc": "2.0", "id": call["id"]}
        try:
            reply["result"] = fixture(call["method"], call.get("params", {}))
        except (AssertionError, KeyError, ValueError, OSError) as exc:
            reply["error"] = {"code": -32603, "message": str(exc)}
        print(json.dumps(reply), flush=True)
