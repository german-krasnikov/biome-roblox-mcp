"""Group A: RobloxBridge unit tests (mock _edit, no Studio subprocess)."""
from unittest.mock import AsyncMock

import pytest
from roblox_mcp.bridge import RobloxBridge
from roblox_mcp.studio import StudioError


@pytest.fixture
def bridge():
    return RobloxBridge(studio=object())  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_get_scene_tree_depth_too_low_raises(bridge):
    with pytest.raises(StudioError, match="depth must be between 1 and 10"):
        await bridge.get_scene_tree(depth=0, root="", max_nodes=200)


@pytest.mark.asyncio
async def test_get_scene_tree_depth_too_high_raises(bridge):
    with pytest.raises(StudioError, match="depth must be between 1 and 10"):
        await bridge.get_scene_tree(depth=11, root="", max_nodes=200)


@pytest.mark.asyncio
async def test_get_scene_tree_max_nodes_too_low_raises(bridge):
    with pytest.raises(StudioError, match="max_nodes must be between 1 and 500"):
        await bridge.get_scene_tree(depth=3, root="", max_nodes=0)


@pytest.mark.asyncio
async def test_get_scene_tree_max_nodes_too_high_raises(bridge):
    with pytest.raises(StudioError, match="max_nodes must be between 1 and 500"):
        await bridge.get_scene_tree(depth=3, root="", max_nodes=501)


@pytest.mark.asyncio
async def test_get_scene_tree_root_too_long_raises(bridge):
    with pytest.raises(StudioError, match="at most 128 UTF-8 bytes"):
        await bridge.get_scene_tree(depth=3, root="a" * 200, max_nodes=200)


@pytest.mark.asyncio
async def test_get_scene_tree_valid_calls_edit(bridge):
    bridge._edit = AsyncMock(return_value={"tree": {}, "truncated": False})
    await bridge.get_scene_tree(depth=3, root="Folder1", max_nodes=100)
    bridge._edit.assert_called_once_with(
        operation="tree", depth=3, root="Folder1", max_nodes=100
    )


@pytest.mark.asyncio
async def test_list_components_empty_node_id_raises(bridge):
    with pytest.raises(StudioError):
        await bridge.list_components(node_id="")


@pytest.mark.asyncio
async def test_list_components_valid_calls_edit(bridge):
    bridge._edit = AsyncMock(return_value={
        "node_id": "target-001", "name": "Mover", "class_name": "Part",
        "children": [], "attributes": {}, "properties_summary": None,
    })
    await bridge.list_components(node_id="target-001")
    bridge._edit.assert_called_once_with(operation="components", node_id="target-001")


@pytest.mark.asyncio
async def test_get_place_snapshot_negative_page_raises(bridge):
    with pytest.raises(StudioError, match="page must be >= 0"):
        await bridge.get_place_snapshot(root="", page=-1, include_source=True)


@pytest.mark.asyncio
async def test_get_place_snapshot_long_root_raises(bridge):
    with pytest.raises(StudioError, match="at most 128 UTF-8 bytes"):
        await bridge.get_place_snapshot(root="a" * 200, page=0, include_source=True)


@pytest.mark.asyncio
async def test_get_place_snapshot_valid_calls_edit(bridge):
    from roblox_mcp._generated import SNAPSHOT_CLASSES
    bridge._edit = AsyncMock(return_value={"page": 0, "pages": 1, "done": True, "items": []})
    await bridge.get_place_snapshot(root="", page=0, include_source=True)
    bridge._edit.assert_called_once_with(
        operation="snapshot", root="", page=0, include_source=True, allowlist=SNAPSHOT_CLASSES
    )


@pytest.mark.asyncio
async def test_get_place_snapshot_include_source_false_calls_edit(bridge):
    from roblox_mcp._generated import SNAPSHOT_CLASSES
    bridge._edit = AsyncMock(return_value={"page": 0, "pages": 1, "done": True, "items": []})
    await bridge.get_place_snapshot(root="Workspace", page=0, include_source=False)
    bridge._edit.assert_called_once_with(
        operation="snapshot", root="Workspace", page=0, include_source=False, allowlist=SNAPSHOT_CLASSES
    )
