"""Group S: get_place_snapshot integration tests via fake Studio subprocess."""
import pytest
from roblox_mcp.bridge import RobloxBridge


@pytest.fixture
def simple_state():
    return {
        "studios": [{"id": "s1", "name": "Obby"}],
        "markers": {"s1": None},
        "places": {
            "s1": {
                "p1": {"Name": "Mover", "ClassName": "Part",
                       "CFrame": {"_t": "CFrame", "p": [0, 2, 0], "r": [1,0,0,0,1,0,0,0,1]},
                       "Position": [0, 2, 0]},
                "p2": {"Name": "SpawnPad", "ClassName": "SpawnLocation",
                       "CFrame": {"_t": "CFrame", "p": [0, 0, 0], "r": [1,0,0,0,1,0,0,0,1]},
                       "Position": [0, 0, 0]},
                "p3": {"Name": "GameScript", "ClassName": "Script",
                       "Source": "print('hello')", "Disabled": False},
            }
        },
    }


@pytest.mark.asyncio
async def test_snapshot_returns_paged_structure(simple_state):
    bridge = RobloxBridge()
    bridge._edit = _make_fake_edit(simple_state, "s1")
    result = await bridge.get_place_snapshot(root="", page=0, include_source=True)
    assert result["page"] == 0
    assert result["pages"] >= 1
    assert isinstance(result["done"], bool)
    assert isinstance(result["items"], list)


@pytest.mark.asyncio
async def test_snapshot_items_have_required_fields(simple_state):
    bridge = RobloxBridge()
    bridge._edit = _make_fake_edit(simple_state, "s1")
    result = await bridge.get_place_snapshot(root="", page=0, include_source=True)
    for item in result["items"]:
        assert "path" in item
        assert "class" in item
        assert "name" in item
        assert "props" in item
        assert "attributes" in item
        assert "tags" in item


@pytest.mark.asyncio
async def test_snapshot_include_source_false_omits_source(simple_state):
    bridge = RobloxBridge()
    bridge._edit = _make_fake_edit(simple_state, "s1")
    result = await bridge.get_place_snapshot(root="", page=0, include_source=False)
    scripts = [item for item in result["items"] if item["class"] in ("Script", "LocalScript", "ModuleScript")]
    for script in scripts:
        assert "Source" not in script["props"]


@pytest.mark.asyncio
async def test_snapshot_paging_collects_all_items():
    """Single-page baseline: loop terminates at page 0, all items returned."""
    items_count = 10
    places = {f"id{i}": {"Name": f"Part{i}", "ClassName": "Part"} for i in range(items_count)}
    state = {
        "studios": [{"id": "s1", "name": "Test"}],
        "markers": {"s1": None},
        "places": {"s1": places},
    }
    bridge = RobloxBridge()
    all_items, page = [], 0
    while True:
        bridge._edit = _make_fake_edit(state, "s1")
        result = await bridge.get_place_snapshot(root="", page=page, include_source=True)
        all_items.extend(result["items"])
        if result["done"]:
            break
        page += 1
    assert len(all_items) == items_count


@pytest.mark.asyncio
async def test_snapshot_paging_forces_multiple_pages_and_preserves_order():
    """With a small page cap, assert ≥ 2 pages and all items collected once in order.

    If the client stops after page 0 (i.e. removes the while loop), it collects
    only the first page's items and fails at ``assert len(all_items) == total``.
    """
    total = 10
    # Items keyed id00..id09 so they come out in insertion order.
    places = {f"id{i:02d}": {"Name": f"Part{i:02d}", "ClassName": "Part"} for i in range(total)}
    state = {
        "studios": [{"id": "s1", "name": "Test"}],
        "markers": {"s1": None},
        "places": {"s1": places},
    }
    # 300 chars fits ~2 items per page (each serialized item ≈ 115 chars) → ≥ 5 pages.
    PAGE_CAP = 300

    bridge = RobloxBridge()
    all_items, page, total_pages = [], 0, None
    while True:
        bridge._edit = _make_fake_edit(state, "s1", page_limit=PAGE_CAP)
        result = await bridge.get_place_snapshot(root="", page=page, include_source=True)
        all_items.extend(result["items"])
        if total_pages is None:
            total_pages = result["pages"]
            # Guard: if PAGE_CAP is ever too large the test becomes vacuous.
            assert total_pages >= 2, (
                f"PAGE_CAP={PAGE_CAP} did not force multiple pages (got {total_pages})"
            )
        assert result["pages"] == total_pages  # consistent metadata across pages
        if result["done"]:
            break
        page += 1

    # All items collected exactly once.
    assert len(all_items) == total
    # Items arrive in stable insertion order with no gaps or duplicates across pages.
    assert [item["name"] for item in all_items] == [f"Part{i:02d}" for i in range(total)]


def _make_fake_edit(state: dict, studio_id: str, *, page_limit: int = 55000):
    """Return a callable simulating the snapshot operation at a given page size."""
    from fake_studio import _paginate, _snapshot_items

    async def fake_edit(**args):
        page_idx = args.get("page", 0)
        inc = args.get("include_source", True)
        allowlist = args.get("allowlist", {})
        items = _snapshot_items(state["places"][studio_id], allowlist, inc)
        pages = _paginate(items, page_limit) or [[]]
        return {
            "page": page_idx,
            "pages": len(pages),
            "done": page_idx == len(pages) - 1,
            "items": pages[page_idx],
        }

    return fake_edit
