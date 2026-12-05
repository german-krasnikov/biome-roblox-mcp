"""Shared engine CLI for Roblox Studio."""
from biome_mcp.cli.engine import engine_cli

from ._generated import TOOL_SPECS
from .bridge import RobloxBridge
from .server import BATCH_SKILL, create_server


def main() -> int:
    return engine_cli(create_server, RobloxBridge, TOOL_SPECS, batch_skill=BATCH_SKILL)


if __name__ == "__main__":
    raise SystemExit(main())
