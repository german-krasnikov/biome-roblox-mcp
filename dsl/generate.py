"""Render the pinned Roblox surface and Studio property bindings."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from pprint import pformat

DSL = Path(__file__).resolve().parent
CORE = DSL.parent.parent / "biome-game-engine-core-mcp/dsl"
SOURCE = DSL / "roblox-tools.biome"
TARGET = DSL.parent / "server/src/roblox_mcp/_generated.py"

sys.path.insert(0, str(CORE))
from forward_codegen import render_forward_tools
from product_codegen import content_lock, emit, run_project


def render() -> str:
    compiler = Path(os.environ.get("BIOME_DSL_ROOT", CORE.parent.parent / "biome-dsl"))
    cli = compiler / "implementations/typescript/packages/biome/src/bin.mjs"
    def read(name: str) -> list:
        return json.loads(subprocess.check_output([
            os.environ.get("BIOME_NODE", "node"), str(cli), "read",
            str(DSL / name), "--format", "json",
        ]))

    records = read("studio-properties.core-data")
    properties = {}
    for row in records:
        spec = row["value"]
        name = spec["name"]
        if (row["tag"] != "PROPERTY" or name in properties or not name.isidentifier()
                or spec["access"] not in {"read", "write"}
                or spec["type"] not in {"string", "Vector3", "boolean", "unit_number", "positive_vector3"}):
            raise ValueError(f"Invalid Studio property binding: {row}")
        properties[name] = (spec["type"], spec["access"] == "write")
    playtest = {row["tag"]: row["value"] for row in read("playtest.core-data")}
    if set(playtest) != {"SCENARIO", "EXPECT"}:
        raise ValueError("The live scenario needs a fixture selector and independent expectations")
    snapshot_rows = read("studio-snapshot.core-data")
    snapshot_classes: dict = {}
    for row in snapshot_rows:
        spec = row["value"]
        class_id = spec["id"]
        if row["tag"] != "SNAPSHOT_CLASS" or class_id in snapshot_classes:
            raise ValueError(f"Invalid snapshot class binding: {row}")
        props = spec["props"]
        if not isinstance(props, list) or not all(isinstance(p, str) and p.isidentifier() for p in props):
            raise ValueError(f"Invalid props for SNAPSHOT_CLASS {class_id!r}: {row}")
        snapshot_classes[class_id] = props
    return (
        render_forward_tools(SOURCE)
        + f"\nPROPERTIES = {pformat(properties, sort_dicts=False)}\n"
        + f"\nPLAYTEST = {pformat(playtest, sort_dicts=False)}\n"
        + f"\nSNAPSHOT_CLASSES = {pformat(snapshot_classes, sort_dicts=False)}\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=("check",))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--native", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    check = options.check or options.mode == "check"
    if options.native:
        if not emit({TARGET: render()}, check=check):
            return 1
        sources = [SOURCE, DSL / "biome.project", DSL / "project.lock", DSL / "generate.py",
                   DSL / "studio-properties.core-data", DSL / "playtest.core-data",
                   DSL / "studio-snapshot.core-data"]
        lock = content_lock(DSL.parent, sources, [TARGET])
        return int(not emit({DSL / "content-lock.json": lock}, check=check))
    return run_project(
        DSL, check=check, source=SOURCE, default_source=SOURCE,
        router=TARGET.parent, default_router=TARGET.parent, native_args=[],
    )


if __name__ == "__main__":
    raise SystemExit(main())
