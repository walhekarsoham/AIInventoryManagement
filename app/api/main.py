"""FastAPI application exposing the inventory MCP orchestration endpoint."""

from contextlib import asynccontextmanager
import logging
import sys
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from dotenv import load_dotenv

from app.api.mcp_client import InventoryMcpClient, McpClientError
from app.api.models import ChatRequest, ChatResponse
from app.api.groq_orchestrator import (
    GroqConfigurationError,
    GroqInventoryOrchestrator,
    GroqOrchestrationError,
)
from groq import AsyncGroq


load_dotenv()


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stderr,
)


def create_app(
    mcp_client: InventoryMcpClient | None = None,
    groq_client: AsyncGroq | None = None,
) -> FastAPI:
    """Create the API application with optional clients for testing."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        client = mcp_client or InventoryMcpClient()
        try:
            await client.start()
            app.state.mcp_client = client
            try:
                app.state.orchestrator = GroqInventoryOrchestrator(
                    client,
                    groq_client=groq_client,
                )
                app.state.groq_configured = True
            except GroqConfigurationError:
                app.state.orchestrator = None
                app.state.groq_configured = False
            yield
        finally:
            await client.close()

    application = FastAPI(
        title="AI Inventory Management API",
        version="0.1.0",
        lifespan=lifespan,
    )

    @application.get("/api/health")
    async def health(request: Request) -> dict[str, object]:
        """Report API, Groq, and dynamically discovered MCP tool status."""
        client: InventoryMcpClient = request.app.state.mcp_client
        return {
            "status": "ok",
            "groq_configured": request.app.state.groq_configured,
            "mcp_tools": client.tool_names(),
        }

    @application.post("/api/chat", response_model=ChatResponse)
    async def chat(request: ChatRequest, http_request: Request) -> ChatResponse:
        """Process a natural-language message through Groq and the MCP server."""
        orchestrator: GroqInventoryOrchestrator | None = http_request.app.state.orchestrator
        if orchestrator is None:
            raise HTTPException(status_code=503, detail="GROQ_API_KEY is not configured.")
        try:
            return await orchestrator.handle(request.message, request.conversation_id)
        except GroqOrchestrationError as error:
            raise HTTPException(status_code=502, detail=str(error)) from error
        except McpClientError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

    return application


app = create_app()
