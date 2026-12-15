import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.main import create_app


class FakeGroq:
    """Deterministic Groq-shaped client for API tests without network access."""

    def __init__(self) -> None:
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    async def create(self, *, messages, **_kwargs):
        latest = messages[-1]
        if latest["role"] == "user":
            content = latest["content"].lower()
            if "stock" in content:
                name = "get_stock_status"
                arguments = {"sku": "WM-BLK"}
            else:
                name = "search_products"
                arguments = {"query": "Wireless Mouse", "category_name": None}
            message = SimpleNamespace(
                content=None,
                tool_calls=[
                    SimpleNamespace(
                        id="call-1",
                        function=SimpleNamespace(
                            name=name,
                            arguments=json.dumps(arguments),
                        ),
                    )
                ],
            )
        else:
            message = SimpleNamespace(content="Inventory request completed.", tool_calls=[])
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def build_test_app() -> object:
    return create_app(groq_client=FakeGroq())


def test_health_reports_dynamically_discovered_mcp_tools() -> None:
    with TestClient(build_test_app()) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["mcp_tools"] == [
        "add_product",
        "get_stock_status",
        "search_products",
        "update_stock",
    ]


def test_chat_returns_structured_mcp_result_and_preserves_context() -> None:
    with TestClient(build_test_app()) as client:
        first = client.post("/api/chat", json={"message": "Search for WM-BLK"})
        conversation_id = first.json()["conversation_id"]
        second = client.post(
            "/api/chat",
            json={"message": "Check stock", "conversation_id": conversation_id},
        )

    assert first.status_code == 200
    assert first.json()["tool_name"] == "search_products"
    assert first.json()["tool_executions"][0]["tool_name"] == "search_products"
    assert first.json()["tool_executions"][0]["arguments"]["query"] == "Wireless Mouse"
    assert first.json()["tool_executions"][0]["status"] == "success"
    assert first.json()["tool_result"]["structuredContent"]["success"] is True
    assert second.status_code == 200
    assert second.json()["conversation_id"] == conversation_id
    assert second.json()["tool_name"] == "get_stock_status"
    assert second.json()["tool_executions"][0]["status"] == "success"
    assert second.json()["tool_result"]["structuredContent"]["stock"]["sku"] == "WM-BLK"
    assert second.json()["context_turns"] == 2


def test_chat_rejects_empty_messages() -> None:
    with TestClient(build_test_app()) as client:
        response = client.post("/api/chat", json={"message": ""})

    assert response.status_code == 422
