"""MCP Python SDK client lifecycle for the existing stdio server."""

from contextlib import AsyncExitStack
import asyncio
import os
from pathlib import Path
import sys
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import CallToolResult, Tool


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SERVER_ENTRYPOINT = PROJECT_ROOT / "main.py"


class McpClientError(RuntimeError):
    """Raised when the MCP client cannot connect or execute a tool."""


class InventoryMcpClient:
    """Own one initialized MCP SDK session for the FastAPI application."""

    def __init__(
        self,
        command: str | None = None,
        server_entrypoint: Path = SERVER_ENTRYPOINT,
    ) -> None:
        self.command = command or sys.executable
        self.server_entrypoint = server_entrypoint
        self._exit_stack = AsyncExitStack()
        self._session: ClientSession | None = None
        self._tools: dict[str, Tool] = {}
        self._call_lock = asyncio.Lock()

    async def start(self) -> None:
        """Start the existing FastMCP server over stdio and discover its tools."""
        if self._session is not None:
            return
        try:
            server_parameters = StdioServerParameters(
                command=self.command,
                args=[str(self.server_entrypoint)],
                env={
                    **{key: value for key, value in os.environ.items() if key != "GROQ_API_KEY"},
                    "PYTHONUNBUFFERED": "1",
                },
                cwd=str(PROJECT_ROOT),
            )
            read_stream, write_stream = await self._exit_stack.enter_async_context(
                stdio_client(server_parameters)
            )
            self._session = await self._exit_stack.enter_async_context(
                ClientSession(read_stream, write_stream)
            )
            await self._session.initialize()
            await self.refresh_tools()
        except Exception as error:
            await self.close()
            raise McpClientError("Unable to connect to the inventory MCP server.") from error

    async def refresh_tools(self) -> list[Tool]:
        """Discover the current MCP tool definitions from the server."""
        if self._session is None:
            raise McpClientError("MCP client is not connected.")
        try:
            result = await self._session.list_tools()
            self._tools = {tool.name: tool for tool in result.tools}
            return list(self._tools.values())
        except Exception as error:
            raise McpClientError("Unable to discover MCP tools.") from error

    def tool_names(self) -> list[str]:
        """Return the names discovered during the last refresh."""
        return sorted(self._tools)

    def tool_summaries(self) -> list[dict[str, Any]]:
        """Return JSON-compatible metadata for the frontend."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.inputSchema,
            }
            for tool in self._tools.values()
        ]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> CallToolResult:
        """Call one dynamically discovered MCP tool."""
        if self._session is None:
            raise McpClientError("MCP client is not connected.")
        if name not in self._tools:
            raise McpClientError(f"MCP tool '{name}' is not available.")
        try:
            async with self._call_lock:
                return await self._session.call_tool(name, arguments)
        except Exception as error:
            raise McpClientError(f"MCP tool '{name}' failed.") from error

    async def close(self) -> None:
        """Close the MCP session and child stdio process."""
        self._session = None
        self._tools.clear()
        await self._exit_stack.aclose()
        self._exit_stack = AsyncExitStack()

