# Generated from roblox-tools.biome by Biome DSL. Do not edit.
from typing import Annotated

from fastmcp.tools import ToolResult
from mcp_types import ToolAnnotations
from pydantic import Field, JsonValue, StrictInt, StrictStr

TOOL_SPECS = {'find_nodes': {'category': 'SCENE',
                'summary': 'Find Workspace descendants by ASCII '
                           'case-insensitive name glob (* and ?). Only nodes '
                           'with a BiomeId are addressable by the property '
                           'tools.',
                'effect': 'RO',
                'tags': ['scene_ready'],
                'args': {'pattern': {'type': 'string', 'required': True},
                         'limit': {'type': 'int',
                                   'required': False,
                                   'default': 25}}},
 'get_node_property': {'category': 'PROPERTIES',
                       'summary': 'Read one supported Edit-mode property of a '
                                  'uniquely tagged Roblox instance.',
                       'effect': 'RO',
                       'tags': ['scene_ready'],
                       'args': {'node_id': {'type': 'string', 'required': True},
                                'property': {'type': 'string',
                                             'required': True}}},
 'set_node_property': {'category': 'PROPERTIES',
                       'summary': 'Set and read back one supported Edit-mode '
                                  'property of a uniquely tagged Roblox '
                                  'instance. Does not save the place.',
                       'effect': 'RW_IDEM',
                       'tags': ['scene_ready'],
                       'args': {'node_id': {'type': 'string', 'required': True},
                                'property': {'type': 'string',
                                             'required': True},
                                'value': {'type': 'any', 'required': True}}}}


def register_all(server, bridge, invoke) -> None:
    @server.tool(
        description='Find Workspace descendants by ASCII case-insensitive name glob (* and ?). Only nodes with a BiomeId are addressable by the property tools.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def find_nodes(
        *,
        pattern: Annotated[StrictStr, Field(description='Name glob (1–128 UTF-8 bytes)')],
        limit: Annotated[StrictInt, Field(description='Maximum result rows (1–50)')] = 25,
    ) -> ToolResult:
        return await invoke(bridge.find_nodes, pattern=pattern, limit=limit)

    @server.tool(
        description='Read one supported Edit-mode property of a uniquely tagged Roblox instance.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_node_property(
        *,
        node_id: Annotated[StrictStr, Field(description='Exact BiomeId attribute returned by find_nodes')],
        property: Annotated[StrictStr, Field(description='Roblox property name, such as Position, Transparency or Name')],
    ) -> ToolResult:
        return await invoke(bridge.get_node_property, node_id=node_id, property=property)

    @server.tool(
        description='Set and read back one supported Edit-mode property of a uniquely tagged Roblox instance. Does not save the place.',
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )
    async def set_node_property(
        *,
        node_id: Annotated[StrictStr, Field(description='Exact BiomeId attribute returned by find_nodes')],
        property: Annotated[StrictStr, Field(description='Writable BasePart property, such as Position, Anchored or Transparency')],
        value: Annotated[JsonValue, Field(description='Typed JSON value. Use [x,y,z] for Position or Size.')],
    ) -> ToolResult:
        return await invoke(bridge.set_property, node_id=node_id, property=property, value=value)

PROPERTIES = {'Name': ('string', False),
 'ClassName': ('string', False),
 'Position': ('Vector3', True),
 'Size': ('positive_vector3', True),
 'Anchored': ('boolean', True),
 'CanCollide': ('boolean', True),
 'Transparency': ('unit_number', True)}

PLAYTEST = {'SCENARIO': {'glob': 'M?ver',
              'target_id': 'target',
              'control_id': 'control',
              'token_name': 'Coin',
              'score_name': 'Score'},
 'EXPECT': {'initial_target': [-5, 2, 0],
            'unchanged_control': [5, 2, 0],
            'initial_score': 0,
            'collected_score': 1}}
