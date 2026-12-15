"""FastMCP server configuration and tool registration."""

import logging
import sys

from fastmcp import FastMCP

from app.services.inventory_service import InventoryService
from app.tools.inventory_tools import register_inventory_tools


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stderr,
)


def create_server() -> FastMCP:
    """Build the configured MCP server instance."""
    server = FastMCP("AI Inventory Management Agent")
    register_inventory_tools(server, InventoryService())
    return server


mcp = create_server()
