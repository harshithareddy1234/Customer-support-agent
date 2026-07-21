"""SQLite schema, sample data, and safe read-only query execution."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from typing import Any

from app.config import DATABASE_PATH

_DISALLOWED_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|PRAGMA|ATTACH|DETACH|"
    r"REPLACE|VACUUM|TRUNCATE)\b",
    flags=re.IGNORECASE,
)


def get_connection() -> sqlite3.Connection:
    """Create a configured SQLite connection."""

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_tables() -> None:
    """Create the small demo e-commerce schema."""

    schema = """
    CREATE TABLE IF NOT EXISTS customer (
        customer_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS products (
        product_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS orders (
        order_id TEXT PRIMARY KEY,
        customer_id TEXT NOT NULL,
        status TEXT NOT NULL,
        total_amount REAL NOT NULL,
        order_date TEXT NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
    );

    CREATE TABLE IF NOT EXISTS order_items (
        order_item_id TEXT PRIMARY KEY,
        order_id TEXT NOT NULL,
        product_id TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
        FOREIGN KEY (product_id) REFERENCES products(product_id)
    );

    CREATE TABLE IF NOT EXISTS shipments (
        shipment_id TEXT PRIMARY KEY,
        order_id TEXT NOT NULL,
        carrier TEXT NOT NULL,
        tracking_number TEXT NOT NULL,
        status TEXT NOT NULL,
        estimated_delivery TEXT,
        FOREIGN KEY (order_id) REFERENCES orders(order_id)
    );

    CREATE TABLE IF NOT EXISTS refunds (
        refund_id TEXT PRIMARY KEY,
        order_id TEXT NOT NULL,
        order_item_id TEXT NOT NULL,
        amount REAL NOT NULL,
        status TEXT NOT NULL,
        reason TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
        FOREIGN KEY (order_item_id) REFERENCES order_items(order_item_id)
    );
    """

    with closing(get_connection()) as connection:
        connection.executescript(schema)
        connection.commit()


def seed_database() -> None:
    """Insert deterministic sample records without creating duplicates."""

    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with closing(get_connection()) as connection:
        connection.executemany(
            "INSERT OR IGNORE INTO customer VALUES (?, ?, ?)",
            [
                ("CUS-1001", "Maya Singh", "maya@example.com"),
                ("CUS-1002", "Daniel Brooks", "daniel@example.com"),
            ],
        )
        connection.executemany(
            "INSERT OR IGNORE INTO products VALUES (?, ?, ?, ?)",
            [
                ("PROD-101", "Wireless Headphones", "Electronics", 129.99),
                ("PROD-102", "Weather Jacket", "Apparel", 89.99),
                ("PROD-103", "Kitchen Blender", "Home & Kitchen", 119.99),
            ],
        )
        connection.executemany(
            "INSERT OR IGNORE INTO orders VALUES (?, ?, ?, ?, ?)",
            [
                ("ORD-1001", "CUS-1001", "delivered", 129.99, "2026-07-01"),
                ("ORD-1002", "CUS-1002", "shipped", 89.99, "2026-07-12"),
            ],
        )
        connection.executemany(
            "INSERT OR IGNORE INTO order_items VALUES (?, ?, ?, ?, ?)",
            [
                ("ITEM-1001", "ORD-1001", "PROD-101", 1, 129.99),
                ("ITEM-1002", "ORD-1002", "PROD-102", 1, 89.99),
            ],
        )
        connection.execute(
            "INSERT OR IGNORE INTO shipments VALUES (?, ?, ?, ?, ?, ?)",
            (
                "SHIP-1002",
                "ORD-1002",
                "SwiftParcel",
                "SP1002002",
                "in_transit",
                "2026-07-18",
            ),
        )
        connection.execute(
            "INSERT OR IGNORE INTO refunds VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                "REF-1001",
                "ORD-1001",
                "ITEM-1001",
                129.99,
                "requested",
                "Product is defective",
                created_at,
            ),
        )
        connection.commit()


def parse_sql_response(raw_response: str | dict[str, Any]) -> dict[str, Any]:
    """Convert the LLM JSON response into a predictable dictionary."""

    if isinstance(raw_response, dict):
        result = raw_response
    else:
        cleaned = raw_response.strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)

        try:
            result = json.loads(cleaned)
        except json.JSONDecodeError as error:
            raise ValueError("The LLM returned invalid SQL JSON.") from error

    if not isinstance(result, dict):
        raise ValueError("The SQL response must be a JSON object.")

    params = result.get("params", [])
    if not isinstance(params, list):
        raise ValueError("SQL params must be a list.")

    return {
        "sql": str(result.get("sql", "")).strip(),
        "params": params,
        "needs_clarification": str(result.get("needs_clarification", "")).strip(),
    }


def validate_read_only_sql(sql: str) -> None:
    """Reject non-read-only or multi-statement SQL before execution."""

    normalized = re.sub(r"/\*.*?\*/|--[^\n]*", " ", sql, flags=re.DOTALL).strip()
    if not normalized:
        raise ValueError("The SQL query is empty.")

    without_trailing_semicolon = normalized[:-1] if normalized.endswith(";") else normalized
    if ";" in without_trailing_semicolon:
        raise ValueError("Only one SQL statement is allowed.")

    if not re.match(r"^(SELECT|WITH)\b", without_trailing_semicolon, re.IGNORECASE):
        raise ValueError("Only SELECT queries are allowed.")

    if _DISALLOWED_SQL.search(without_trailing_semicolon):
        raise ValueError("The generated SQL contains a blocked operation.")


def query_database(raw_sql_response: str | dict[str, Any]) -> dict[str, Any]:
    """Execute one validated read-only query and return structured rows."""

    query = parse_sql_response(raw_sql_response)
    if not query["sql"]:
        return {"rows": [], "needs_clarification": query["needs_clarification"]}

    validate_read_only_sql(query["sql"])

    try:
        with closing(get_connection()) as connection:
            rows = connection.execute(query["sql"], query["params"]).fetchall()
    except sqlite3.Error as error:
        raise ValueError(f"The generated SQL could not be executed: {error}") from error

    return {
        "rows": [dict(row) for row in rows],
        "needs_clarification": "",
    }


def get_database_schema_with_samples(sample_limit: int = 2) -> str:
    """Build an LLM-friendly schema description with a few sample rows."""

    sections: list[str] = []

    with closing(get_connection()) as connection:
        tables = connection.execute(
            """
            SELECT name, sql
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        ).fetchall()

        for table in tables:
            table_name = table["name"]
            columns = connection.execute(f'PRAGMA table_info("{table_name}")').fetchall()
            rows = connection.execute(
                f'SELECT * FROM "{table_name}" LIMIT ?', (sample_limit,)
            ).fetchall()

            column_text = ", ".join(
                f'{column["name"]} {column["type"]}' for column in columns
            )
            sample_text = json.dumps([dict(row) for row in rows], default=str)
            sections.append(
                f"Table: {table_name}\nColumns: {column_text}\nSample rows: {sample_text}"
            )

    return "\n\n".join(sections)
