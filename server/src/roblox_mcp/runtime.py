"""Return a single structured tool result through the shared engine profile."""
import json

from fastmcp.exceptions import ToolError
from fastmcp.tools import ToolResult
from mcp_types import TextContent


async def call_studio(operation, **arguments) -> ToolResult:
    try:
        result = await operation(**arguments)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return ToolResult(
        content=[TextContent(type="text", text=json.dumps(result, separators=(",", ":"), ensure_ascii=False))],
        structured_content=result,
    )
