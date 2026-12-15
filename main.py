"""Local entry point for the FastMCP server."""

from app.server import mcp


if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
