# Generated from roblox-tools.biome by Biome DSL. Do not edit.
from typing import Annotated

from fastmcp.tools import ToolResult
from mcp_types import ToolAnnotations
from pydantic import Field, JsonValue, StrictBool, StrictInt, StrictStr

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
                                'value': {'type': 'any', 'required': True}}},
 'get_scene_tree': {'category': 'SCENE',
                    'summary': 'Return a hierarchical tree of Workspace '
                               'descendants up to a given depth. Use this to '
                               'explore structure before narrowing with '
                               'find_nodes.',
                    'effect': 'RO',
                    'tags': ['scene_ready'],
                    'args': {'depth': {'type': 'int',
                                       'required': False,
                                       'default': 3},
                             'root': {'type': 'string',
                                      'required': False,
                                      'default': ''},
                             'max_nodes': {'type': 'int',
                                           'required': False,
                                           'default': 200}}},
 'list_components': {'category': 'SCENE',
                     'summary': 'Return immediate children and attributes of a '
                                'BiomeId-tagged Roblox instance.',
                     'effect': 'RO',
                     'tags': ['scene_ready'],
                     'args': {'node_id': {'type': 'string', 'required': True}}},
 'get_place_snapshot': {'category': 'SCENE',
                        'summary': 'Capture the full instance tree and script '
                                   'Source from the open place. Returns JSON '
                                   'pages; call with page=0 (omit), then '
                                   'page=1, 2, ... until done=true.',
                        'effect': 'RO',
                        'tags': ['scene_ready'],
                        'args': {'root': {'type': 'string',
                                          'required': False,
                                          'default': ''},
                                 'page': {'type': 'int',
                                          'required': False,
                                          'default': 0},
                                 'include_source': {'type': 'bool',
                                                    'required': False,
                                                    'default': True}}}}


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

    @server.tool(
        description='Return a hierarchical tree of Workspace descendants up to a given depth. Use this to explore structure before narrowing with find_nodes.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_scene_tree(
        *,
        depth: Annotated[StrictInt, Field(description='Max nesting depth from Workspace (1–10)')] = 3,
        root: Annotated[StrictStr, Field(description='Optional slash-delimited name path from Workspace, e.g. Folder1/SubFolder')] = '',
        max_nodes: Annotated[StrictInt, Field(description='Cap on total returned nodes (1–500)')] = 200,
    ) -> ToolResult:
        return await invoke(bridge.get_scene_tree, depth=depth, root=root, max_nodes=max_nodes)

    @server.tool(
        description='Return immediate children and attributes of a BiomeId-tagged Roblox instance.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def list_components(
        *,
        node_id: Annotated[StrictStr, Field(description='Exact BiomeId attribute returned by find_nodes')],
    ) -> ToolResult:
        return await invoke(bridge.list_components, node_id=node_id)

    @server.tool(
        description='Capture the full instance tree and script Source from the open place. Returns JSON pages; call with page=0 (omit), then page=1, 2, ... until done=true.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_place_snapshot(
        *,
        root: Annotated[StrictStr, Field(description='Optional slash-delimited root path (empty = all playable services)')] = '',
        page: Annotated[StrictInt, Field(description='Zero-based page index (each page <55 000 chars)')] = 0,
        include_source: Annotated[StrictBool, Field(description='Include Script/LocalScript/ModuleScript Source fields')] = True,
    ) -> ToolResult:
        return await invoke(bridge.get_place_snapshot, root=root, page=page, include_source=include_source)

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

SNAPSHOT_CLASSES = {'Part': ['CFrame',
          'Size',
          'Color',
          'Transparency',
          'Material',
          'Shape',
          'Anchored',
          'CanCollide',
          'CanTouch',
          'CanQuery',
          'CustomPhysicalProperties'],
 'SpawnLocation': ['CFrame', 'Size', 'Duration', 'Neutral', 'AllowTeams'],
 'Folder': [],
 'Model': ['PrimaryPart'],
 'Attachment': ['WorldCFrame'],
 'PrismaticConstraint': ['Attachment0',
                         'Attachment1',
                         'ActuatorType',
                         'LimitsEnabled',
                         'LowerLimit',
                         'UpperLimit',
                         'Speed',
                         'ServoMaxForce',
                         'LinearResponsiveness'],
 'Script': ['Source', 'Disabled'],
 'LocalScript': ['Source', 'Disabled'],
 'ModuleScript': ['Source'],
 'BillboardGui': ['Size', 'StudsOffset', 'AlwaysOnTop'],
 'TextLabel': ['Text',
               'Font',
               'TextSize',
               'TextColor3',
               'BackgroundTransparency'],
 'ScreenGui': ['DisplayOrder', 'ResetOnSpawn'],
 'Frame': ['AnchorPoint',
           'Position',
           'Size',
           'BackgroundColor3',
           'BackgroundTransparency',
           'BorderSizePixel'],
 'UISizeConstraint': ['MinSize', 'MaxSize'],
 'UICorner': ['CornerRadius'],
 'Lighting': ['Ambient',
              'Brightness',
              'ColorShift_Bottom',
              'ColorShift_Top',
              'FogColor',
              'FogEnd',
              'FogStart',
              'GlobalShadows',
              'OutdoorAmbient',
              'ShadowColor',
              'TimeOfDay'],
 'Workspace': ['Gravity', 'FallenPartsDestroyHeight'],
 'Players': ['RespawnTime', 'CharacterAutoLoads'],
 'StarterPlayer': ['CharacterWalkSpeed',
                   'CharacterJumpHeight',
                   'CharacterJumpPower',
                   'CharacterUseJumpPower',
                   'CharacterMaxSlopeAngle']}
