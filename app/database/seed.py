"""Insert realistic, repeatable sample inventory data."""

import argparse
from pathlib import Path

from app.database.connection import DEFAULT_DATABASE_PATH, get_connection


CATEGORIES = (
    "Electronics",
    "Clothing",
    "Accessories",
    "Home Appliances",
)

PRODUCTS = (
    ("Electronics", "Wireless Mouse", "Ergonomic 2.4 GHz wireless mouse"),
    ("Electronics", "Mechanical Keyboard", "Compact mechanical keyboard with RGB backlight"),
    ("Electronics", "USB-C Hub", "Seven-port USB-C hub with HDMI and card reader"),
    ("Clothing", "Classic Cotton T-Shirt", "Soft 100% cotton everyday t-shirt"),
    ("Clothing", "Running Jacket", "Lightweight water-resistant running jacket"),
    ("Clothing", "Slim Fit Jeans", "Stretch denim jeans with a slim cut"),
    ("Accessories", "Leather Wallet", "Full-grain leather bifold wallet"),
    ("Accessories", "Canvas Backpack", "Padded 20-liter commuter backpack"),
    ("Accessories", "Polarized Sunglasses", "UV400 polarized sunglasses"),
    ("Home Appliances", "Air Fryer", "4.5-liter digital air fryer"),
    ("Home Appliances", "Electric Kettle", "1.7-liter stainless steel kettle"),
)

VARIANTS = (
    ("Wireless Mouse", "WM-BLK", "Black", 24.99, 42, 10),
    ("Wireless Mouse", "WM-WHT", "White", 24.99, 7, 10),
    ("Mechanical Keyboard", "MK-RED", "Red Switch", 89.99, 4, 8),
    ("Mechanical Keyboard", "MK-BLU", "Blue Switch", 89.99, 0, 8),
    ("USB-C Hub", "UCH-7P", "Space Gray", 39.99, 18, 5),
    ("Classic Cotton T-Shirt", "TS-BLK-M", "Black / Medium", 18.00, 35, 12),
    ("Classic Cotton T-Shirt", "TS-WHT-L", "White / Large", 18.00, 2, 8),
    ("Running Jacket", "RJ-NVY-M", "Navy / Medium", 64.00, 0, 5),
    ("Slim Fit Jeans", "SJ-BLU-32", "Blue / 32", 59.00, 14, 5),
    ("Leather Wallet", "LW-BRN", "Brown", 32.50, 9, 4),
    ("Leather Wallet", "LW-BLK", "Black", 32.50, 3, 4),
    ("Canvas Backpack", "CB-OLV", "Olive", 48.00, 21, 6),
    ("Polarized Sunglasses", "PS-TOR", "Tortoiseshell", 29.95, 0, 5),
    ("Air Fryer", "AF-45L", "4.5 Liter", 119.00, 6, 4),
    ("Electric Kettle", "EK-17L", "1.7 Liter", 44.00, 11, 4),
)


def seed_sample_data(database_path: str | Path = DEFAULT_DATABASE_PATH) -> None:
    """Insert sample data without creating duplicate records.

    Run ``python -m app.database.init_db`` before this function. Schema creation
    intentionally remains separate from data seeding.
    """
    connection = get_connection(database_path)
    try:
        category_ids: dict[str, int] = {}
        for category_name in CATEGORIES:
            connection.execute(
                "INSERT OR IGNORE INTO Categories (category_name) VALUES (?)",
                (category_name,),
            )
            category_ids[category_name] = connection.execute(
                "SELECT category_id FROM Categories WHERE category_name = ?",
                (category_name,),
            ).fetchone()[0]

        product_ids: dict[str, int] = {}
        for category_name, product_name, description in PRODUCTS:
            category_id = category_ids[category_name]
            connection.execute(
                """
                INSERT OR IGNORE INTO Products (category_id, product_name, description)
                VALUES (?, ?, ?)
                """,
                (category_id, product_name, description),
            )
            product_ids[product_name] = connection.execute(
                """
                SELECT product_id FROM Products
                WHERE category_id = ? AND product_name = ?
                """,
                (category_id, product_name),
            ).fetchone()[0]

        for product_name, sku, variant_name, price, quantity, reorder_level in VARIANTS:
            product_id = product_ids[product_name]
            connection.execute(
                """
                INSERT OR IGNORE INTO ProductVariants
                    (product_id, sku, variant_name, price)
                VALUES (?, ?, ?, ?)
                """,
                (product_id, sku, variant_name, price),
            )
            variant_id = connection.execute(
                "SELECT variant_id FROM ProductVariants WHERE sku = ?",
                (sku,),
            ).fetchone()[0]
            connection.execute(
                """
                INSERT OR IGNORE INTO Inventory (variant_id, quantity, reorder_level)
                VALUES (?, ?, ?)
                """,
                (variant_id, quantity, reorder_level),
            )

        connection.commit()
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the inventory SQLite database.")
    parser.add_argument(
        "--database",
        type=Path,
        default=DEFAULT_DATABASE_PATH,
        help="SQLite database path (default: data/inventory.db)",
    )
    args = parser.parse_args()
    seed_sample_data(args.database)
    print(f"Seeded inventory data at {args.database}")


if __name__ == "__main__":
    main()
