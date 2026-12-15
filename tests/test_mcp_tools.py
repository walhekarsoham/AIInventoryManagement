import tempfile
import unittest
from pathlib import Path

from fastmcp import Client, FastMCP
from fastmcp.client.transports import StdioTransport

from app.database.connection import initialize_database
from app.database.connection import get_connection
from app.database.seed import seed_sample_data
from app.services.inventory_service import InventoryService
from app.tools.inventory_tools import register_inventory_tools


class McpToolTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        database_path = Path(self.temp_dir.name) / "inventory.db"
        initialize_database(database_path)
        seed_sample_data(database_path)
        self.server = FastMCP("Test Inventory Server")
        register_inventory_tools(self.server, InventoryService(database_path))
        self.database_path = database_path

    async def asyncTearDown(self) -> None:
        self.temp_dir.cleanup()

    async def test_all_required_tools_are_registered(self) -> None:
        async with Client(self.server) as client:
            tools = await client.list_tools()
        self.assertEqual(
            {tool.name for tool in tools},
            {"search_products", "get_stock_status", "update_stock", "add_product"},
        )

    async def test_stock_tool_returns_structured_result(self) -> None:
        async with Client(self.server) as client:
            result = await client.call_tool("get_stock_status", {"sku": "WM-BLK"})
        self.assertFalse(result.is_error)
        self.assertEqual(result.structured_content["stock"]["stock_status"], "available")

    async def test_search_by_name_sku_and_category(self) -> None:
        async with Client(self.server) as client:
            by_name = await client.call_tool("search_products", {"query": "Wireless Mouse"})
            by_sku = await client.call_tool("search_products", {"query": "WM-BLK"})
            by_category = await client.call_tool(
                "search_products",
                {"category_name": "Clothing"},
            )

        self.assertTrue(by_name.structured_content["success"])
        self.assertTrue(all("Wireless Mouse" == item["product_name"] for item in by_name.structured_content["products"]))
        self.assertEqual(len(by_sku.structured_content["products"]), 1)
        self.assertEqual(by_sku.structured_content["products"][0]["sku"], "WM-BLK")
        self.assertTrue(
            all(item["category_name"] == "Clothing" for item in by_category.structured_content["products"])
        )

    async def test_low_and_out_of_stock_products(self) -> None:
        async with Client(self.server) as client:
            result = await client.call_tool("search_products", {"query": ""})

        products = result.structured_content["products"]
        low_stock = [item for item in products if item["stock_status"] == "low_stock"]
        out_of_stock = [item for item in products if item["stock_status"] == "out_of_stock"]
        self.assertGreater(len(low_stock), 0)
        self.assertGreater(len(out_of_stock), 0)
        self.assertTrue(all(0 < item["quantity"] <= item["reorder_level"] for item in low_stock))
        self.assertTrue(all(item["quantity"] == 0 for item in out_of_stock))

    async def test_update_stock_changes_sqlite_record(self) -> None:
        async with Client(self.server) as client:
            result = await client.call_tool(
                "update_stock",
                {"sku": "WM-WHT", "quantity": 2},
            )

        self.assertTrue(result.structured_content["success"])
        self.assertEqual(result.structured_content["stock"]["quantity"], 2)
        connection = get_connection(self.database_path)
        try:
            quantity = connection.execute(
                """
                SELECT i.quantity
                FROM Inventory AS i
                JOIN ProductVariants AS v ON v.variant_id = i.variant_id
                WHERE v.sku = ?
                """,
                ("WM-WHT",),
            ).fetchone()[0]
        finally:
            connection.close()
        self.assertEqual(quantity, 2)

    async def test_add_product_changes_sqlite_records(self) -> None:
        arguments = {
            "category_name": "Electronics",
            "product_name": "Portable Bluetooth Speaker",
            "sku": "PBS-001",
            "variant_name": "Black",
            "price": 59.99,
            "quantity": 12,
            "reorder_level": 4,
            "description": "Compact Bluetooth speaker with twelve-hour battery life",
        }
        async with Client(self.server) as client:
            result = await client.call_tool("add_product", arguments)

        created = result.structured_content["product"]
        self.assertTrue(result.structured_content["success"])
        self.assertEqual(created["sku"], "PBS-001")
        connection = get_connection(self.database_path)
        try:
            row = connection.execute(
                """
                SELECT p.product_name, v.sku, v.price, i.quantity, i.reorder_level
                FROM Products AS p
                JOIN ProductVariants AS v ON v.product_id = p.product_id
                JOIN Inventory AS i ON i.variant_id = v.variant_id
                WHERE v.sku = ?
                """,
                ("PBS-001",),
            ).fetchone()
        finally:
            connection.close()
        self.assertIsNotNone(row)
        self.assertEqual(tuple(row), ("Portable Bluetooth Speaker", "PBS-001", 59.99, 12, 4))

    async def test_invalid_sku_duplicate_sku_and_nonexistent_product(self) -> None:
        duplicate_arguments = {
            "category_name": "Electronics",
            "product_name": "Duplicate Product",
            "sku": "WM-BLK",
            "variant_name": "Duplicate",
            "price": 1.0,
            "quantity": 1,
            "reorder_level": 1,
        }
        async with Client(self.server) as client:
            invalid_sku = await client.call_tool("get_stock_status", {"sku": "UNKNOWN-SKU"})
            missing_product = await client.call_tool(
                "search_products",
                {"query": "Nonexistent Product"},
            )
            duplicate_sku = await client.call_tool("add_product", duplicate_arguments)
            nonexistent_product = await client.call_tool(
                "add_product",
                {**duplicate_arguments, "sku": "NEW-SKU", "category_name": "Missing Category"},
            )

        self.assertFalse(invalid_sku.structured_content["success"])
        self.assertTrue(missing_product.structured_content["success"])
        self.assertEqual(missing_product.structured_content["products"], [])
        self.assertFalse(duplicate_sku.structured_content["success"])
        self.assertIn("already exists", duplicate_sku.structured_content["message"])
        self.assertFalse(nonexistent_product.structured_content["success"])
        self.assertIn("does not exist", nonexistent_product.structured_content["message"])

    async def test_negative_quantity_and_price_are_rejected(self) -> None:
        async with Client(self.server) as client:
            negative_quantity = await client.call_tool(
                "update_stock",
                {"sku": "WM-BLK", "quantity": -1},
                raise_on_error=False,
            )
            negative_price = await client.call_tool(
                "add_product",
                {
                    "category_name": "Electronics",
                    "product_name": "Invalid Price Product",
                    "sku": "INVALID-PRICE",
                    "variant_name": "Default",
                    "price": -1.0,
                    "quantity": 1,
                    "reorder_level": 1,
                },
                raise_on_error=False,
            )

        self.assertTrue(negative_quantity.is_error)
        self.assertTrue(negative_price.is_error)

    async def test_stdio_server_registers_required_tools(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        transport = StdioTransport("python", ["main.py"], cwd=str(project_root))
        async with Client(transport) as client:
            tools = await client.list_tools()
        self.assertEqual(
            {tool.name for tool in tools},
            {"search_products", "get_stock_status", "update_stock", "add_product"},
        )


if __name__ == "__main__":
    unittest.main()
