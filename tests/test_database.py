import sqlite3
import tempfile
import unittest
import gc
from pathlib import Path

from app.database.connection import get_connection, initialize_database
from app.database.seed import seed_sample_data


class DatabaseSchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "inventory.db"
        initialize_database(self.database_path)
        self.connection = get_connection(self.database_path)

    def tearDown(self) -> None:
        self.connection.commit()
        self.connection.close()
        gc.collect()
        self.temp_dir.cleanup()

    def test_tables_and_foreign_keys_exist(self) -> None:
        tables = {
            row[0]
            for row in self.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        self.assertTrue({"Categories", "Products", "ProductVariants", "Inventory"}.issubset(tables))
        self.assertEqual(self.connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        self.assertEqual(len(self.connection.execute("PRAGMA foreign_key_list(Products)").fetchall()), 1)
        self.assertEqual(len(self.connection.execute("PRAGMA foreign_key_list(ProductVariants)").fetchall()), 1)
        self.assertEqual(len(self.connection.execute("PRAGMA foreign_key_list(Inventory)").fetchall()), 1)

    def test_constraints_reject_invalid_data(self) -> None:
        category_id = self.connection.execute(
            "INSERT INTO Categories (category_name) VALUES (?) RETURNING category_id",
            ("Electronics",),
        ).fetchone()[0]
        product_id = self.connection.execute(
            "INSERT INTO Products (category_id, product_name) VALUES (?, ?) RETURNING product_id",
            (category_id, "Mouse"),
        ).fetchone()[0]
        variant_id = self.connection.execute(
            """
            INSERT INTO ProductVariants (product_id, sku, variant_name, price)
            VALUES (?, ?, ?, ?)
            RETURNING variant_id
            """,
            (product_id, "MOUSE-001", "Black", 10.0),
        ).fetchone()[0]
        self.connection.execute(
            "INSERT INTO Inventory (variant_id, quantity, reorder_level) VALUES (?, ?, ?)",
            (variant_id, 5, 2),
        )

        invalid_statements = [
            (
                "duplicate SKU",
                "INSERT INTO ProductVariants (product_id, sku, variant_name, price) VALUES (?, ?, ?, ?)",
                (product_id, "MOUSE-001", "White", 11.0),
            ),
            (
                "negative price",
                "INSERT INTO ProductVariants (product_id, sku, variant_name, price) VALUES (?, ?, ?, ?)",
                (product_id, "MOUSE-002", "White", -1.0),
            ),
            (
                "negative quantity",
                "UPDATE Inventory SET quantity = -1 WHERE variant_id = ?",
                (variant_id,),
            ),
            (
                "duplicate inventory row",
                "INSERT INTO Inventory (variant_id, quantity, reorder_level) VALUES (?, ?, ?)",
                (variant_id, 1, 1),
            ),
        ]

        for name, statement, parameters in invalid_statements:
            with self.subTest(constraint=name):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.connection.execute(statement, parameters)

    def test_seed_is_idempotent(self) -> None:
        seed_sample_data(self.database_path)
        seed_sample_data(self.database_path)
        connection = get_connection(self.database_path)
        try:
            counts = {
                table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("Categories", "Products", "ProductVariants", "Inventory")
            }
        finally:
            connection.close()
        self.assertEqual(counts, {"Categories": 4, "Products": 11, "ProductVariants": 15, "Inventory": 15})


if __name__ == "__main__":
    unittest.main()
