"""Create and seed the local SQLite database."""

from app.database import create_tables, seed_database


if __name__ == "__main__":
    create_tables()
    seed_database()
    print("SQLite database created and seeded.")
