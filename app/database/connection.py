"""SQLite connection helpers.

The database location is configurable so tests and local runs can use separate files.
"""

from pathlib import Path
import sqlite3


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "data" / "inventory.db"


def get_connection(database_path: str | Path = DEFAULT_DATABASE_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with foreign-key enforcement enabled."""
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(database_path: str | Path = DEFAULT_DATABASE_PATH) -> None:
    """Create the database schema without inserting sample records."""
    schema_path = Path(__file__).with_name("schema.sql")
    connection = get_connection(database_path)
    try:
        connection.executescript(schema_path.read_text(encoding="utf-8"))
    finally:
        connection.close()
