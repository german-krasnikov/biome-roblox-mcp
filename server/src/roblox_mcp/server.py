"""Roblox MCP server using the common engine profiles and discovery tools."""
from biome_editor.engine_profile import create_engine_server, register_engine_surface
from biome_mcp.mcp.skills import BatchSkill

from ._generated import TOOL_SPECS, register_all
from .bridge import RobloxBridge
from .runtime import call_studio

BATCH_SKILL = BatchSkill(
    "roblox-scene",
    "Find tagged Roblox instances and read or change supported Edit-mode properties.",
    """Use find_nodes to locate Workspace descendants by name. A node_id is the BiomeId attribute.
Read one property with get_node_property. Use set_node_property only for the chosen instance.
Position and Size are [x,y,z] lists. Changes affect the open Edit place and are not saved.
Example arguments for find_nodes: {"pattern":"Mover","limit":10}
Example arguments for get_node_property: {"node_id":"target","property":"Position"}
""",
)


def create_server(bridge: RobloxBridge | None = None, *, compact: bool = False):
    server = create_engine_server("biome-roblox-mcp", catalog=TOOL_SPECS, compact=compact)
    register_all(server, bridge if bridge is not None else RobloxBridge(), call_studio)
    register_engine_surface(server, batch=BATCH_SKILL)
    return server
