"""Biome property contracts implemented by a narrow Edit-only Luau binding."""
from __future__ import annotations

import json
import os
from pathlib import Path

from ._generated import PROPERTIES, SNAPSHOT_CLASSES
from .studio import DirectStudio, StudioError

LUAU = Path(__file__).with_name("scene.luau").read_text(encoding="utf-8")


def bounded(value: str, label: str) -> str:
    try:
        size = len(value.encode("utf-8"))
    except UnicodeError as exc:
        raise StudioError(f"{label} must be valid UTF-8") from exc
    if not 0 < size <= 128 or "\x00" in value:
        raise StudioError(f"{label} must be nonempty and at most 128 UTF-8 bytes without NUL")
    return value


def script(args: dict, body: str = LUAU) -> str:
    # Luau's decimal byte escapes carry JSON without parsing any user data as code.
    encoded = json.dumps(args, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    quoted = "".join(f"\\{char:03d}" for char in encoded)
    return f'local args = game:GetService("HttpService"):JSONDecode("{quoted}")\n{body}'


class RobloxBridge:
    def __init__(self, studio: DirectStudio | None = None):
        self.studio = studio or DirectStudio()

    async def disconnect(self) -> None:
        # Each operation owns and closes its own subprocess and MCP session.
        return None

    async def _edit(self, **args) -> dict:
        marker = os.environ.get("BIOME_ROBLOX_PROJECT_MARKER")
        if marker is not None:
            args["marker"] = bounded(marker, "BiomeProject marker")
        target = os.environ.get("BIOME_ROBLOX_STUDIO_ID") or None
        if args["operation"] == "set" and marker is None and target is None:
            # Windows connect one by one, so a single listed window does not prove that no other one is open.
            raise StudioError(
                "Say which place to change: set BIOME_ROBLOX_PROJECT_MARKER to its marker, or "
                "BIOME_ROBLOX_STUDIO_ID to its window, which `rbiome doctor` shows."
            )
        async with self.studio.connected(target) as session:
            instances = await session.wait_for_session(self.studio.session_wait, target)
            if args["operation"] == "probe" and not target:
                instances = await session.all_sessions(self.studio.other_windows_wait)
            if target:
                instance = next(row for row in instances if row["studio_id"] == target)
            elif len(instances) == 1:
                instance = instances[0]
            else:
                ids = ", ".join(f"{row['studio_id'][:128]} = {row['name'][:40]}" for row in instances[:5])
                raise StudioError(f"Multiple Studio sessions are open. Set BIOME_ROBLOX_STUDIO_ID to one of them: {ids}")
            result = await session.edit(instance["studio_id"], script(args))
            if args["operation"] == "probe":
                result["studio_id"] = instance["studio_id"]
            return result

    async def probe_status(self) -> dict:
        try:
            result = await self._edit(operation="probe")
            return {"state": "Up", "engine": "roblox", **result}
        except StudioError as exc:
            return {"state": "Down", "engine": "roblox", "message": str(exc)}

    async def find_nodes(self, pattern: str, limit: int) -> dict:
        bounded(pattern, "Name glob")
        if not 1 <= limit <= 50:
            raise StudioError("limit must be between 1 and 50")
        result = await self._edit(operation="find", pattern=pattern, limit=limit)
        # HttpService encodes an empty Lua table as an object.
        if result.get("nodes") == {}:
            result["nodes"] = []
        return result

    @staticmethod
    def _property(node_id: str, property: str, *, write: bool) -> dict:
        bounded(node_id, "BiomeId")
        if property not in PROPERTIES or (write and not PROPERTIES[property][1]):
            names = ", ".join(key for key, (_, mutable) in PROPERTIES.items() if not write or mutable)
            raise StudioError(f"Unsupported property for this operation. Supported properties: {names}")
        kind, _ = PROPERTIES[property]
        return {"node_id": node_id, "property": property, "kind": kind}

    async def get_node_property(self, node_id: str, property: str) -> dict:
        return await self._edit(operation="get", **self._property(node_id, property, write=False))

    async def get_scene_tree(self, depth: int, root: str, max_nodes: int) -> dict:
        if not 1 <= depth <= 10:
            raise StudioError("depth must be between 1 and 10")
        if not 1 <= max_nodes <= 500:
            raise StudioError("max_nodes must be between 1 and 500")
        if root:
            bounded(root, "Root path")
        return await self._edit(operation="tree", depth=depth, root=root, max_nodes=max_nodes)

    async def list_components(self, node_id: str) -> dict:
        bounded(node_id, "BiomeId")
        return await self._edit(operation="components", node_id=node_id)

    async def get_place_snapshot(self, root: str, page: int, include_source) -> dict:
        if page < 0:
            raise StudioError("page must be >= 0")
        if root:
            bounded(root, "Root path")
        # Normalize include_source: JSON bool, Python bool, or string "true"/"false".
        inc = include_source not in (False, 0, "false", "False", None)
        return await self._edit(
            operation="snapshot", root=root, page=page, include_source=inc, allowlist=SNAPSHOT_CLASSES
        )

    async def set_property(self, node_id: str, property: str, value) -> dict:
        args = self._property(node_id, property, write=True)
        kind = args["kind"]
        if kind in {"Vector3", "positive_vector3"}:
            if not (isinstance(value, list) and len(value) == 3 and all(
                type(coordinate) in {int, float} and -1e6 <= coordinate <= 1e6
                for coordinate in value
            )):
                raise StudioError(f"{property} requires three coordinates in [-1000000, 1000000]")
            if kind == "positive_vector3" and any(coordinate <= 0 for coordinate in value):
                raise StudioError("Size coordinates must be positive")
        elif kind == "boolean":
            if type(value) is not bool:
                raise StudioError(f"{property} requires a JSON boolean")
        elif kind == "unit_number":
            if not (type(value) in {int, float} and 0 <= value <= 1):
                raise StudioError(f"{property} requires a number in [0, 1]")
        else:
            raise StudioError(f"No Studio write codec for {property}")
        return await self._edit(operation="set", value=value, **args)
