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

# def get_database_schema():
#     connection = get_connection()

#     rows = connection.execute(
#         """
#         SELECT name, sql
#         FROM sqlite_master
#         WHERE type = 'table'
#           AND name NOT LIKE 'sqlite_%'
#         ORDER BY name
#         """
#     ).fetchall()

#     connection.close()

#     return "\n\n".join(
#         row["sql"]
#         for row in rows
#         if row["sql"]
#     )

# import json


# def get_database_schema(sample_rows=2):
#     connection = get_connection()

#     tables = connection.execute(
#         """
#         SELECT name, sql
#         FROM sqlite_master
#         WHERE type = 'table'
#           AND name NOT LIKE 'sqlite_%'
#         ORDER BY name
#         """
#     ).fetchall()

#     schema_parts = []

#     for table in tables:
#         table_name = table["name"]
#         create_statement = table["sql"]

#         # Table names come from SQLite itself, but quoting them is still safer.
#         safe_table_name = table_name.replace('"', '""')

#         rows = connection.execute(
#             f'SELECT * FROM "{safe_table_name}" LIMIT ?',
#             (sample_rows,),
#         ).fetchall()

#         sample_data = [dict(row) for row in rows]

#         table_information = f"""
# TABLE: {table_name}

# SCHEMA:
# {create_statement}

# SAMPLE DATA:
# {json.dumps(sample_data, indent=2, default=str)}
# """.strip()

#         schema_parts.append(table_information)

#     connection.close()

#     return "\n\n".join(schema_parts)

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
