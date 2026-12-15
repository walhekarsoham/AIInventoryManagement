"""Groq tool-calling orchestration over the discovered inventory MCP tools."""

import json
import logging
import os
from typing import Any
from uuid import uuid4

from groq import AsyncGroq

from app.api.mcp_client import InventoryMcpClient, McpClientError
from app.api.models import ChatResponse, McpToolSummary, ToolExecution


logger = logging.getLogger("inventory.groq")


class GroqConfigurationError(RuntimeError):
    """Raised when Groq credentials or configuration are missing."""


class GroqOrchestrationError(RuntimeError):
    """Raised when Groq cannot complete an orchestration request."""


class GroqConversationStore:
    """Bounded in-memory message history for a local FastAPI process."""

    def __init__(self, max_messages: int = 40) -> None:
        self._messages: dict[str, list[dict[str, Any]]] = {}
        self._max_messages = max_messages

    def get(self, conversation_id: str) -> list[dict[str, Any]]:
        return list(self._messages.get(conversation_id, []))

    def set(self, conversation_id: str, messages: list[dict[str, Any]]) -> None:
        self._messages[conversation_id] = messages[-self._max_messages :]

    def turn_count(self, conversation_id: str) -> int:
        return sum(
            1
            for message in self._messages.get(conversation_id, [])
            if message.get("role") == "user"
        )


class GroqInventoryOrchestrator:
    """Use Groq to select and summarize calls to dynamically discovered MCP tools."""

    SYSTEM_PROMPT = (
        "You are an inventory management assistant. Use the available inventory tools "
        "for product searches, stock lookups, stock updates, and product creation. "
        "Never invent inventory facts. After tools return, answer clearly and briefly."
    )

    def __init__(
        self,
        mcp_client: InventoryMcpClient,
        groq_client: AsyncGroq | None = None,
        model: str | None = None,
        conversations: GroqConversationStore | None = None,
        max_tool_rounds: int = 5,
    ) -> None:
        api_key = os.getenv("GROQ_API_KEY")
        if groq_client is None and not api_key:
            raise GroqConfigurationError("GROQ_API_KEY is not configured.")
        self.groq_client = groq_client or AsyncGroq(api_key=api_key)
        self.mcp_client = mcp_client
        self.model = model or os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        self.conversations = conversations or GroqConversationStore()
        self.max_tool_rounds = max_tool_rounds

    async def handle(self, message: str, conversation_id: str | None = None) -> ChatResponse:
        """Run the Groq → MCP tool calls → Groq response loop."""
        normalized_message = message.strip()
        if not normalized_message:
            raise GroqOrchestrationError("message must not be empty.")

        conversation_id = conversation_id or str(uuid4())
        await self.mcp_client.refresh_tools()
        messages = self.conversations.get(conversation_id)
        if not messages:
            messages.append({"role": "system", "content": self.SYSTEM_PROMPT})
        messages.append({"role": "user", "content": normalized_message})

        tool_names: list[str] = []
        tool_results: list[dict[str, Any]] = []
        tool_executions: list[ToolExecution] = []
        for _ in range(self.max_tool_rounds):
            response = await self._complete(messages)
            assistant_message = response.choices[0].message
            tool_calls = assistant_message.tool_calls or []
            messages.append(self._assistant_message(assistant_message))
            if not tool_calls:
                final_text = assistant_message.content or "I could not produce a response."
                self.conversations.set(conversation_id, messages)
                return self._response(
                    conversation_id,
                    final_text,
                    tool_names,
                    tool_results,
                    tool_executions,
                )

            for tool_call in tool_calls:
                name = tool_call.function.name
                tool_names.append(name)
                execution = await self._execute_tool_call(name, tool_call.function.arguments)
                payload = execution.result or {"success": False, "error": execution.error}
                tool_results.append(payload)
                tool_executions.append(execution)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": name,
                        "content": json.dumps(payload),
                    }
                )

        self.conversations.set(conversation_id, messages)
        raise GroqOrchestrationError("The model exceeded the maximum tool-call rounds.")

    async def _complete(self, messages: list[dict[str, Any]]) -> Any:
        try:
            return await self.groq_client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self._groq_tools(),
                tool_choice="auto",
                parallel_tool_calls=True,
                temperature=0,
            )
        except Exception as error:
            logger.exception("Groq completion failed")
            raise GroqOrchestrationError("Unable to complete the Groq request.") from error

    async def _execute_tool_call(self, name: str, raw_arguments: str) -> ToolExecution:
        """Validate the model-selected tool and execute it through MCP."""
        arguments: dict[str, Any] = {}
        if name not in set(self.mcp_client.tool_names()):
            error = f"Tool '{name}' is not in the MCP allowlist."
            return ToolExecution(
                tool_name=name,
                status="failed",
                error=error,
                result={"success": False, "error": error},
            )
        try:
            arguments = json.loads(raw_arguments or "{}")
            if not isinstance(arguments, dict):
                raise ValueError("Tool arguments must be a JSON object.")
            result = await self.mcp_client.call_tool(name, arguments)
            payload = result.model_dump(mode="json", by_alias=True)
            structured = payload.get("structuredContent")
            error = None
            if payload.get("isError") is True:
                error = "MCP reported a tool execution error."
            elif isinstance(structured, dict) and structured.get("success") is False:
                error = structured.get("message") or structured.get("error") or "Tool reported failure."
            return ToolExecution(
                tool_name=name,
                arguments=arguments,
                status="failed" if error else "success",
                result=payload,
                error=error,
            )
        except (json.JSONDecodeError, ValueError) as error:
            message = f"Invalid arguments for '{name}': {error}"
            return ToolExecution(
                tool_name=name,
                arguments=arguments,
                status="failed",
                error=message,
                result={"success": False, "error": message},
            )
        except McpClientError as error:
            message = str(error)
            return ToolExecution(
                tool_name=name,
                arguments=arguments,
                status="failed",
                error=message,
                result={"success": False, "error": message},
            )

    def _groq_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"] or "Inventory operation.",
                    "parameters": tool["input_schema"],
                },
            }
            for tool in self.mcp_client.tool_summaries()
        ]

    @staticmethod
    def _assistant_message(message: Any) -> dict[str, Any]:
        payload: dict[str, Any] = {"role": "assistant", "content": message.content}
        if message.tool_calls:
            payload["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.function.name,
                        "arguments": call.function.arguments,
                    },
                }
                for call in message.tool_calls
            ]
        return payload

    def _response(
        self,
        conversation_id: str,
        response: str,
        tool_names: list[str],
        tool_results: list[dict[str, Any]],
        tool_executions: list[ToolExecution],
    ) -> ChatResponse:
        return ChatResponse(
            conversation_id=conversation_id,
            response=response,
            tool_name=tool_names[0] if tool_names else None,
            tool_calls=tool_names,
            tool_result=tool_results[0] if tool_results else None,
            tool_results=tool_results,
            tool_executions=tool_executions,
            available_tools=[
                McpToolSummary(**summary) for summary in self.mcp_client.tool_summaries()
            ],
            context_turns=self.conversations.turn_count(conversation_id),
        )
