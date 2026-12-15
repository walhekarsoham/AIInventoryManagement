"""Command-line database initialization script."""

import argparse
from pathlib import Path

from app.database.connection import DEFAULT_DATABASE_PATH, initialize_database


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize the inventory SQLite database.")
    parser.add_argument(
        "--database",
        type=Path,
        default=DEFAULT_DATABASE_PATH,
        help="SQLite database path (default: data/inventory.db)",
    )
    args = parser.parse_args()
    initialize_database(args.database)
    print(f"Initialized database at {args.database}")


if __name__ == "__main__":
    main()
