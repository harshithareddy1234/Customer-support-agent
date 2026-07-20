import sqlite3
import re
import json
from datetime import datetime, timezone
from app.config import DATABASE_PATH


def get_connection():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_tables():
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
    connection = get_connection()
    connection.executescript(schema)
    connection.commit()
    connection.close()


def seed_database():
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connection = get_connection()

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
        ("SHIP-1002", "ORD-1002", "SwiftParcel", "SP1002002", "in_transit", "2026-07-18"),
    )

    connection.execute(
        "INSERT OR IGNORE INTO refunds VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("REF-1001", "ORD-1001", "ITEM-1001", 129.99, "requested", "Product is defective", now),
    )


    connection.commit()
    connection.close()

def parse_sql_response(raw_response):
    cleaned = raw_response.strip()

    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )

    cleaned = re.sub(
        r"\s*```$",
        "",
        cleaned,
    )

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"LLM returned invalid JSON: {cleaned}"
        ) from error

    if not isinstance(result, dict):
        raise ValueError("LLM response must be a JSON object.")

    return {
        "sql": result.get("sql", "").strip(),
        "params": result.get("params", []),
        "needs_clarification": result.get(
            "needs_clarification",
            "",
        ).strip(),
    }

def query_database(sql_query):
    connection = get_connection()
    sql_query = parse_sql_response(str(sql_query))
    if not sql_query["sql"]:
        return sql_query["needs_clarification"]
    rows = connection.execute(sql_query['sql'], sql_query['params']).fetchall()
    connection.close()
    return str([dict(row) for row in rows])
