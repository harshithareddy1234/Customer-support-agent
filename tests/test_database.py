from pathlib import Path

import pytest

from app import database


def test_database_seed_and_safe_query(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.db")

    database.create_tables()
    database.seed_database()

    result = database.query_database(
        {
            "sql": "SELECT order_id, status FROM orders WHERE order_id = ?",
            "params": ["ORD-1002"],
            "needs_clarification": "",
        }
    )

    assert result["rows"] == [{"order_id": "ORD-1002", "status": "shipped"}]


def test_database_rejects_write_query():
    with pytest.raises(ValueError, match="Only SELECT queries"):
        database.validate_read_only_sql("DELETE FROM orders")
