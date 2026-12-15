"""Business operations for the inventory MCP tools."""

from pathlib import Path
import sqlite3
from typing import Literal

from pydantic import BaseModel

from app.database.connection import DEFAULT_DATABASE_PATH, get_connection


StockState = Literal["out_of_stock", "low_stock", "available"]


class InventoryServiceError(Exception):
    """Base error for expected inventory service failures."""


class InventoryDatabaseError(InventoryServiceError):
    """Raised when an inventory database operation fails."""


class ProductRecord(BaseModel):
    """A product variant and its current inventory information."""

    product_id: int
    product_name: str
    category_name: str
    description: str | None
    variant_id: int
    sku: str
    variant_name: str
    price: float
    quantity: int
    reorder_level: int
    stock_status: StockState


class StockRecord(BaseModel):
    """Current stock information for one SKU."""

    sku: str
    product_name: str
    variant_name: str
    quantity: int
    reorder_level: int
    stock_status: StockState


class CreatedProduct(BaseModel):
    """Identifiers and inventory details for a newly created product."""

    product_id: int
    variant_id: int
    sku: str
    product_name: str
    category_name: str
    quantity: int
    reorder_level: int


def _stock_status(quantity: int, reorder_level: int) -> StockState:
    if quantity == 0:
        return "out_of_stock"
    if quantity <= reorder_level:
        return "low_stock"
    return "available"


def _required_text(value: str, field_name: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field_name} must not be empty.")
    return normalized


def _non_negative_integer(value: int, field_name: str) -> int:
    if isinstance(value, bool) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer.")
    return value


def _non_negative_price(value: float) -> float:
    if value < 0:
        raise ValueError("price must be non-negative.")
    return value


class InventoryService:
    """Database-backed inventory use cases exposed through MCP tools."""

    def __init__(self, database_path: str | Path = DEFAULT_DATABASE_PATH) -> None:
        self.database_path = Path(database_path)

    def search_products(
        self,
        query: str = "",
        category_name: str | None = None,
    ) -> list[ProductRecord]:
        """Search products by name, SKU, variant, description, or category."""
        normalized_query = query.strip()
        normalized_category = category_name.strip() if category_name else None
        sql = """
            SELECT p.product_id, p.product_name, c.category_name, p.description,
                   v.variant_id, v.sku, v.variant_name, v.price,
                   i.quantity, i.reorder_level
            FROM Products AS p
            JOIN Categories AS c ON c.category_id = p.category_id
            JOIN ProductVariants AS v ON v.product_id = p.product_id
            JOIN Inventory AS i ON i.variant_id = v.variant_id
            WHERE (? = '' OR p.product_name LIKE ? OR p.description LIKE ?
                   OR v.sku LIKE ? OR v.variant_name LIKE ?)
              AND (? IS NULL OR c.category_name = ?)
            ORDER BY p.product_name, v.variant_name
        """
        pattern = f"%{normalized_query}%"
        connection = get_connection(self.database_path)
        try:
            rows = connection.execute(
                sql,
                (
                    normalized_query,
                    pattern,
                    pattern,
                    pattern,
                    pattern,
                    normalized_category,
                    normalized_category,
                ),
            ).fetchall()
            return [self._product_record(row) for row in rows]
        except sqlite3.Error as error:
            raise InventoryDatabaseError("Unable to search inventory products.") from error
        finally:
            connection.close()

    def get_stock_status(self, sku: str) -> StockRecord:
        """Return the stock state for an exact SKU."""
        normalized_sku = _required_text(sku, "sku")
        connection = get_connection(self.database_path)
        try:
            row = connection.execute(
                """
                SELECT v.sku, p.product_name, v.variant_name,
                       i.quantity, i.reorder_level
                FROM ProductVariants AS v
                JOIN Products AS p ON p.product_id = v.product_id
                JOIN Inventory AS i ON i.variant_id = v.variant_id
                WHERE v.sku = ?
                """,
                (normalized_sku,),
            ).fetchone()
            if row is None:
                raise ValueError(f"No inventory record found for SKU '{normalized_sku}'.")
            return StockRecord(
                sku=row["sku"],
                product_name=row["product_name"],
                variant_name=row["variant_name"],
                quantity=row["quantity"],
                reorder_level=row["reorder_level"],
                stock_status=_stock_status(row["quantity"], row["reorder_level"]),
            )
        except sqlite3.Error as error:
            raise InventoryDatabaseError("Unable to read stock status.") from error
        finally:
            connection.close()

    def update_stock(self, sku: str, quantity: int) -> StockRecord:
        """Set the absolute on-hand quantity for an exact SKU."""
        normalized_sku = _required_text(sku, "sku")
        normalized_quantity = _non_negative_integer(quantity, "quantity")
        connection = get_connection(self.database_path)
        try:
            cursor = connection.execute(
                """
                UPDATE Inventory
                SET quantity = ?
                WHERE variant_id = (
                    SELECT variant_id FROM ProductVariants WHERE sku = ?
                )
                """,
                (normalized_quantity, normalized_sku),
            )
            if cursor.rowcount == 0:
                raise ValueError(f"No inventory record found for SKU '{normalized_sku}'.")
            connection.commit()
            return self.get_stock_status(normalized_sku)
        except sqlite3.Error as error:
            connection.rollback()
            raise InventoryDatabaseError("Unable to update stock.") from error
        finally:
            connection.close()

    def add_product(
        self,
        category_name: str,
        product_name: str,
        description: str | None,
        sku: str,
        variant_name: str,
        price: float,
        quantity: int,
        reorder_level: int,
    ) -> CreatedProduct:
        """Create a product, one variant, and its inventory record."""
        category = _required_text(category_name, "category_name")
        product = _required_text(product_name, "product_name")
        normalized_sku = _required_text(sku, "sku")
        variant = _required_text(variant_name, "variant_name")
        normalized_price = _non_negative_price(price)
        normalized_quantity = _non_negative_integer(quantity, "quantity")
        normalized_reorder_level = _non_negative_integer(reorder_level, "reorder_level")
        connection = get_connection(self.database_path)
        try:
            category_row = connection.execute(
                "SELECT category_id FROM Categories WHERE category_name = ?",
                (category,),
            ).fetchone()
            if category_row is None:
                raise ValueError(f"Category '{category}' does not exist.")
            product_cursor = connection.execute(
                """
                INSERT INTO Products (category_id, product_name, description)
                VALUES (?, ?, ?)
                """,
                (category_row["category_id"], product, description),
            )
            product_id = product_cursor.lastrowid
            variant_cursor = connection.execute(
                """
                INSERT INTO ProductVariants (product_id, sku, variant_name, price)
                VALUES (?, ?, ?, ?)
                """,
                (product_id, normalized_sku, variant, normalized_price),
            )
            variant_id = variant_cursor.lastrowid
            connection.execute(
                """
                INSERT INTO Inventory (variant_id, quantity, reorder_level)
                VALUES (?, ?, ?)
                """,
                (variant_id, normalized_quantity, normalized_reorder_level),
            )
            connection.commit()
            return CreatedProduct(
                product_id=product_id,
                variant_id=variant_id,
                sku=normalized_sku,
                product_name=product,
                category_name=category,
                quantity=normalized_quantity,
                reorder_level=normalized_reorder_level,
            )
        except ValueError:
            connection.rollback()
            raise
        except sqlite3.IntegrityError as error:
            connection.rollback()
            if "UNIQUE constraint failed" in str(error):
                raise ValueError(f"SKU '{normalized_sku}' already exists.") from error
            raise InventoryDatabaseError("Unable to add product because of a database constraint.") from error
        except sqlite3.Error as error:
            connection.rollback()
            raise InventoryDatabaseError("Unable to add product.") from error
        finally:
            connection.close()

    @staticmethod
    def _product_record(row: sqlite3.Row) -> ProductRecord:
        return ProductRecord(
            product_id=row["product_id"],
            product_name=row["product_name"],
            category_name=row["category_name"],
            description=row["description"],
            variant_id=row["variant_id"],
            sku=row["sku"],
            variant_name=row["variant_name"],
            price=row["price"],
            quantity=row["quantity"],
            reorder_level=row["reorder_level"],
            stock_status=_stock_status(row["quantity"], row["reorder_level"]),
        )
