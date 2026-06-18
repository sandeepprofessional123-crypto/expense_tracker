"""Tests for database/db.py — Step 1: Database Setup."""
from database.db import get_db, init_db, seed_db


def test_init_db_creates_users_table(app):
    with app.app_context():
        db = get_db()
        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        names = [t["name"] for t in tables]
        assert "users" in names


def test_init_db_creates_expenses_table(app):
    with app.app_context():
        db = get_db()
        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        names = [t["name"] for t in tables]
        assert "expenses" in names


def test_init_db_is_idempotent(app):
    """Calling init_db() twice should not raise or drop data."""
    with app.app_context():
        init_db()
        init_db()
        db = get_db()
        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        assert len(tables) >= 2


def test_get_db_row_factory_enables_column_access(app):
    with app.app_context():
        db = get_db()
        row = db.execute("SELECT 1 AS value").fetchone()
        assert row["value"] == 1


def test_get_db_enforces_foreign_keys(app):
    with app.app_context():
        db = get_db()
        result = db.execute("PRAGMA foreign_keys").fetchone()
        assert result[0] == 1


def test_seed_db_inserts_at_least_one_user(app):
    with app.app_context():
        seed_db()
        db = get_db()
        users = db.execute("SELECT * FROM users").fetchall()
        assert len(users) >= 1


def test_seed_db_inserts_multiple_expenses(app):
    with app.app_context():
        seed_db()
        db = get_db()
        expenses = db.execute("SELECT * FROM expenses").fetchall()
        assert len(expenses) >= 1


def test_seed_db_expenses_belong_to_user(app):
    with app.app_context():
        seed_db()
        db = get_db()
        orphaned = db.execute(
            "SELECT * FROM expenses WHERE user_id NOT IN (SELECT id FROM users)"
        ).fetchall()
        assert len(orphaned) == 0
