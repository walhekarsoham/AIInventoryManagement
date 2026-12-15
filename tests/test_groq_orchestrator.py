import json
from types import SimpleNamespace
import unittest

from app.api.groq_orchestrator import GroqInventoryOrchestrator


class FakeMcpResult:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def model_dump(self, **_kwargs):
        return self.payload


class FakeMcpClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self._summaries = [
            {
                "name": "search_products",
                "description": "Search inventory products.",
                "input_schema": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                },
            },
            {
                "name": "get_stock_status",
                "description": "Get stock status.",
                "input_schema": {
                    "type": "object",
                    "properties": {"sku": {"type": "string"}},
                },
            },
        ]

    async def refresh_tools(self) -> None:
        return None

    def tool_names(self) -> list[str]:
        return [summary["name"] for summary in self._summaries]

    def tool_summaries(self) -> list[dict]:
        return self._summaries

    async def call_tool(self, name: str, arguments: dict):
        self.calls.append((name, arguments))
        return FakeMcpResult({"structuredContent": {"message": f"{name} completed"}})


class FakeGroq:
    def __init__(self, responses: list[object]) -> None:
        self.responses = responses
        self.requests: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    async def create(self, **kwargs):
        self.requests.append(kwargs)
        return self.responses.pop(0)


def tool_response(*calls):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=None, tool_calls=list(calls)),
            )
        ]
    )


def final_response(text: str):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text, tool_calls=[]))]
    )


class GroqOrchestratorTests(unittest.IsolatedAsyncioTestCase):
    async def test_multiple_groq_tool_calls_are_executed_and_returned_to_model(self) -> None:
        search_call = SimpleNamespace(
            id="call-search",
            function=SimpleNamespace(
                name="search_products",
                arguments=json.dumps({"query": "mouse"}),
            ),
        )
        stock_call = SimpleNamespace(
            id="call-stock",
            function=SimpleNamespace(
                name="get_stock_status",
                arguments=json.dumps({"sku": "WM-BLK"}),
            ),
        )
        mcp = FakeMcpClient()
        groq = FakeGroq([tool_response(search_call, stock_call), final_response("Done.")])
        orchestrator = GroqInventoryOrchestrator(mcp, groq_client=groq)

        result = await orchestrator.handle("Find the mouse and check its stock")

        self.assertEqual(result.response, "Done.")
        self.assertEqual(result.tool_calls, ["search_products", "get_stock_status"])
        self.assertEqual(
            [(execution.tool_name, execution.status) for execution in result.tool_executions],
            [("search_products", "success"), ("get_stock_status", "success")],
        )
        self.assertEqual(result.tool_executions[0].arguments, {"query": "mouse"})
        self.assertEqual(
            result.tool_executions[1].result["structuredContent"]["message"],
            "get_stock_status completed",
        )
        self.assertEqual(
            mcp.calls,
            [
                ("search_products", {"query": "mouse"}),
                ("get_stock_status", {"sku": "WM-BLK"}),
            ],
        )
        self.assertEqual(len(groq.requests), 2)
        self.assertEqual(
            {tool["function"]["name"] for tool in groq.requests[0]["tools"]},
            {"search_products", "get_stock_status"},
        )
        self.assertEqual(
            len([message for message in groq.requests[1]["messages"] if message["role"] == "tool"]),
            2,
        )

    async def test_unknown_model_tool_is_rejected_without_mcp_execution(self) -> None:
        unknown_call = SimpleNamespace(
            id="call-unknown",
            function=SimpleNamespace(name="delete_everything", arguments="{}"),
        )
        mcp = FakeMcpClient()
        groq = FakeGroq([tool_response(unknown_call), final_response("I could not run that tool.")])
        orchestrator = GroqInventoryOrchestrator(mcp, groq_client=groq)

        result = await orchestrator.handle("Remove all records")

        self.assertEqual(result.response, "I could not run that tool.")
        self.assertEqual(mcp.calls, [])
        self.assertEqual(
            result.tool_results[0]["error"],
            "Tool 'delete_everything' is not in the MCP allowlist.",
        )
        self.assertEqual(result.tool_executions[0].status, "failed")
        self.assertEqual(
            result.tool_executions[0].error,
            "Tool 'delete_everything' is not in the MCP allowlist.",
        )
