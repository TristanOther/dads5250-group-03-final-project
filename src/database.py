"""SQLite connection and schema setup. Importing this module creates no files."""

import sqlite3
from contextlib import closing
from pathlib import Path


SOURCE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = SOURCE_DIR.parent / "data" / "tasks.db"
SCHEMA_PATH = SOURCE_DIR / "schema.sql"


def _connect(path: Path, *, create: bool) -> sqlite3.Connection:
    """Allow SQLite to create a file only during explicit initialization."""
    mode = "rwc" if create else "rw"
    uri = path.resolve().as_uri() + f"?mode={mode}"
    connection = sqlite3.connect(uri, uri=True)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def get_connection(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open an existing database. The caller is responsible for closing it."""
    return _connect(Path(db_path), create=False)


def initialize_database(db_path: str | Path = DEFAULT_DB_PATH) -> None:
    """Create the database and any missing schema objects, preserving existing rows."""
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(_connect(path, create=True)) as connection:
        # Start the transaction inside the script so all schema changes commit together.
        with connection:
            connection.executescript("BEGIN;\n" + schema)
