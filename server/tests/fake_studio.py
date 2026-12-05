"""StudioMCP-shaped subprocess fixture. Does not execute Luau or test Studio APIs."""
import json
import re
import sys
from pathlib import Path

STATE = Path(sys.argv[1])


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
        return {"content": [{"type": "text", "text": json.dumps(state["studios"])}]}
    sent = params["arguments"]
    assert sent["datamodel_type"] == "Edit"
    assert sent["studio_id"] in {studio["id"] for studio in state["studios"]}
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
    else:
        raise ValueError(args)
    return {"content": [{"type": "text", "text": "BIOME_STUDIO_RESULT=" + json.dumps(packet)}]}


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
