"""Model-agnostic natural-language orchestration over MCP tools."""

import re
from typing import Any
from uuid import uuid4

from app.api.mcp_client import InventoryMcpClient, McpClientError
from app.api.models import ChatResponse, McpToolSummary


class ConversationStore:
    """Small in-memory conversation store suitable for a single local process."""

    def __init__(self, max_turns: int = 20) -> None:
        self._messages: dict[str, list[dict[str, str]]] = {}
        self._max_turns = max_turns

    def append(self, conversation_id: str, role: str, content: str) -> None:
        messages = self._messages.setdefault(conversation_id, [])
        messages.append({"role": role, "content": content})
        del messages[:-self._max_turns]

    def turn_count(self, conversation_id: str) -> int:
        return len(self._messages.get(conversation_id, [])) // 2

    def messages(self, conversation_id: str) -> list[dict[str, str]]:
        return list(self._messages.get(conversation_id, []))


class OrchestrationError(RuntimeError):
    """Raised for invalid or unsupported natural-language requests."""


class InventoryOrchestrator:
    """Translate simple natural-language requests into MCP tool calls.

    This deterministic router is intentionally provider-neutral. A future LLM planner
    can replace ``_plan`` while reusing the MCP client and response contract.
    """

    SKU_PATTERN = re.compile(r"\b[A-Z0-9]+(?:-[A-Z0-9]+)+\b", re.IGNORECASE)
    NUMBER_PATTERN = re.compile(r"\b\d+\b")

    def __init__(self, mcp_client: InventoryMcpClient, conversations: ConversationStore | None = None) -> None:
        self.mcp_client = mcp_client
        self.conversations = conversations or ConversationStore()

    async def handle(self, message: str, conversation_id: str | None = None) -> ChatResponse:
        normalized_message = message.strip()
        if not normalized_message:
            raise OrchestrationError("message must not be empty.")
        conversation_id = conversation_id or str(uuid4())
        self.conversations.append(conversation_id, "user", normalized_message)
        tool_name, arguments = self._plan(normalized_message, conversation_id)
        if tool_name is None:
            response = (
                "I can search products, check stock, update stock quantities, "
                "or add a product. Please include the SKU or product details."
            )
            self.conversations.append(conversation_id, "assistant", response)
            return self._response(conversation_id, response)

        result = await self.mcp_client.call_tool(tool_name, arguments)
        result_payload = result.model_dump(mode="json", by_alias=True)
        structured = result_payload.get("structuredContent") or {}
        response = structured.get("message") or self._text_result(result_payload)
        self.conversations.append(conversation_id, "assistant", response)
        return self._response(
            conversation_id,
            response,
            tool_name=tool_name,
            tool_result=result_payload,
        )

    def _response(
        self,
        conversation_id: str,
        response: str,
        tool_name: str | None = None,
        tool_result: dict[str, Any] | None = None,
    ) -> ChatResponse:
        return ChatResponse(
            conversation_id=conversation_id,
            response=response,
            tool_name=tool_name,
            tool_result=tool_result,
            available_tools=[McpToolSummary(**summary) for summary in self.mcp_client.tool_summaries()],
            context_turns=self.conversations.turn_count(conversation_id),
        )

    def _plan(self, message: str, conversation_id: str) -> tuple[str | None, dict[str, Any]]:
        lowered = message.lower()
        available = set(self.mcp_client.tool_names())
        sku_match = self.SKU_PATTERN.search(message)
        sku = sku_match.group(0).upper() if sku_match else self._context_sku(conversation_id)

        if any(word in lowered for word in ("add product", "create product", "new product")):
            if "add_product" not in available:
                raise McpClientError("The discovered MCP server does not expose add_product.")
            return "add_product", self._add_product_arguments(message)

        if any(word in lowered for word in ("update stock", "set stock", "change stock")):
            if not sku:
                raise OrchestrationError("Please include a SKU when updating stock.")
            quantity_match = self.NUMBER_PATTERN.search(message[sku_match.end() :] if sku_match else message)
            if quantity_match is None:
                raise OrchestrationError("Please include the new non-negative quantity.")
            return "update_stock", {"sku": sku, "quantity": int(quantity_match.group(0))}

        if any(
            word in lowered
            for word in ("stock status", "stock level", "check stock", "how many", "inventory")
        ):
            if not sku:
                raise OrchestrationError("Please include a SKU to check stock status.")
            return "get_stock_status", {"sku": sku}

        if any(word in lowered for word in ("search", "find", "look for", "show")):
            category = self._category_filter(message)
            query = "" if category and lowered.find("category") >= 0 else self._search_query(message)
            return "search_products", {"query": query, "category_name": category}

        return None, {}

    def _add_product_arguments(self, message: str) -> dict[str, Any]:
        sku_match = self.SKU_PATTERN.search(message)
        numbers = [int(value) for value in self.NUMBER_PATTERN.findall(message)]
        if not sku_match or len(numbers) < 3:
            raise OrchestrationError(
                "Add product requests need category, product name, SKU, variant, price, quantity, and reorder level."
            )
        category = self._category_filter(message)
        if not category:
            raise OrchestrationError("Please include an existing category name.")
        return {
            "category_name": category,
            "product_name": self._between(message, "product", "sku") or "New Product",
            "sku": sku_match.group(0).upper(),
            "variant_name": "Default",
            "price": float(numbers[0]),
            "quantity": numbers[1],
            "reorder_level": numbers[2],
            "description": None,
        }

    @staticmethod
    def _category_filter(message: str) -> str | None:
        match = re.search(r"category\s*(?:is|=|:)??\s*([A-Za-z ]+)", message, re.IGNORECASE)
        return match.group(1).strip().rstrip(".,") if match else None

    @staticmethod
    def _search_query(message: str) -> str:
        return re.sub(
            r"^\s*(?:please\s+)?(?:search|find|look for|show)\s+(?:for\s+)?",
            "",
            message,
            flags=re.IGNORECASE,
        ).strip(" .")

    def _context_sku(self, conversation_id: str) -> str | None:
        for message in reversed(self.conversations.messages(conversation_id)):
            if message["role"] != "user":
                continue
            match = self.SKU_PATTERN.search(message["content"])
            if match:
                return match.group(0).upper()
        return None

    @staticmethod
    def _between(message: str, first: str, second: str) -> str | None:
        match = re.search(rf"{first}\s+(.+?)\s+{second}\b", message, re.IGNORECASE)
        return match.group(1).strip(" ,:") if match else None

    @staticmethod
    def _text_result(payload: dict[str, Any]) -> str:
        content = payload.get("content") or []
        return content[0].get("text", "MCP tool completed.") if content else "MCP tool completed."
