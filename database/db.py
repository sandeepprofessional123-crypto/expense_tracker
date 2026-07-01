import sqlite3

from flask import current_app
from werkzeug.security import generate_password_hash


def get_db():
    app = current_app._get_current_object()
    if not hasattr(app, "_db"):
        app._db = sqlite3.connect(app.config["DATABASE"], check_same_thread=False)
        app._db.row_factory = sqlite3.Row
        app._db.execute("PRAGMA foreign_keys = ON")
    return app._db


def init_db():
    db = get_db()
    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT    NOT NULL,
            email         TEXT    NOT NULL UNIQUE,
            password_hash TEXT    NOT NULL,
            created_at    TEXT    DEFAULT (datetime('now'))
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            amount      REAL    NOT NULL,
            category    TEXT    NOT NULL,
            date        TEXT    NOT NULL,
            description TEXT,
            created_at  TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    db.commit()


def seed_db():
    db = get_db()
    if db.execute("SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)).fetchone():
        return

    db.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
    )
    db.commit()

    user_id = db.execute(
        "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
    ).fetchone()["id"]

    sample_expenses = [
        (45.50,  "Food",          "2024-01-05", "Groceries"),
        (120.00, "Bills",         "2024-01-10", "Electricity bill"),
        (80.00,  "Health",        "2024-01-12", "Doctor visit"),
        (30.00,  "Transport",     "2024-01-15", "Bus pass"),
        (65.99,  "Shopping",      "2024-01-18", "Shoes"),
        (24.00,  "Entertainment", "2024-01-20", "Cinema tickets"),
        (12.50,  "Food",          "2024-01-22", "Coffee"),
        (55.00,  "Bills",         "2024-01-25", "Internet bill"),
    ]
    for amount, category, date, description in sample_expenses:
        db.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description),
        )
    db.commit()
