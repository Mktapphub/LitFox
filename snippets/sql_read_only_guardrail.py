"""Sanitized engineering snippet: Read-only SQLite guardrail with timeout and mutation blocking.

Demonstrates the defense-in-depth pattern used to let an LLM agent query a
local literature database safely without risking writes, locks, or runaway queries.
"""

import re
import sqlite3
import time
from pathlib import Path

MAX_ROWS = 25
MAX_CELL_CHARS = 1200
QUERY_TIMEOUT_SECONDS = 8

_FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM)\b",
    re.IGNORECASE,
)


def open_readonly_sqlite(db_path: str) -> sqlite3.Connection:
    """Open SQLite in strict read-only URI mode with query_only pragma."""
    resolved = Path(db_path).expanduser().resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Database not found: {resolved}")

    conn = sqlite3.connect(f"{resolved.as_uri()}?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def execute_safe_select(conn: sqlite3.Connection, sql: str) -> dict:
    """Validate and execute a read-only SELECT query with an execution deadline."""
    cleaned = sql.strip().rstrip(";")
    if not cleaned.upper().startswith("SELECT"):
        return {"error": "Only SELECT statements are permitted."}
    if _FORBIDDEN_SQL.search(cleaned):
        return {"error": "Mutating or administrative SQL keywords are blocked."}

    deadline = time.monotonic() + QUERY_TIMEOUT_SECONDS
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)

    try:
        cursor = conn.execute(cleaned)
        rows = cursor.fetchmany(MAX_ROWS)
        truncated_rows = cursor.fetchone() is not None
        results = [
            {
                k: (str(v)[:MAX_CELL_CHARS] + "..." if isinstance(v, str) and len(v) > MAX_CELL_CHARS else v)
                for k, v in dict(row).items()
            }
            for row in rows
        ]
        return {"rows": results, "row_count": len(results), "truncated": truncated_rows}
    except sqlite3.OperationalError as exc:
        return {"error": f"Query aborted or invalid: {exc}"}
    finally:
        conn.set_progress_handler(None, 0)
