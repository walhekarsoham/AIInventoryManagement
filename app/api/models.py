"""FastAPI request and response models."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Natural-language chat request from the frontend."""

    message: str = Field(min_length=1, description="Natural-language user message.")
    conversation_id: str | None = Field(
        default=None,
        description="Optional conversation identifier for continuing context.",
    )


class McpToolSummary(BaseModel):
    """Tool metadata discovered from the MCP server."""

    name: str
    description: str | None = None
    input_schema: dict[str, Any]


class ToolExecution(BaseModel):
    """A factual record of one MCP tool invocation."""

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: Literal["success", "failed"]
    result: dict[str, Any] | None = None
    error: str | None = None


class ChatResponse(BaseModel):
    """Structured response returned to the frontend."""

    conversation_id: str
    response: str
    tool_name: str | None = None
    tool_calls: list[str] = Field(default_factory=list)
    tool_result: dict[str, Any] | None = None
    tool_results: list[dict[str, Any]] = Field(default_factory=list)
    tool_executions: list[ToolExecution] = Field(default_factory=list)
    available_tools: list[McpToolSummary]
    context_turns: int
