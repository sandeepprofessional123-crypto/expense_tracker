---
story: 1.1
title: Database Layer Setup
epic: 1 — User Accounts & Access
status: ready
requirements: FR-12, FR-13, FR-14
---

# Story 1.1: Database Layer Setup

As a developer/student,
I want to implement `get_db()`, `init_db()`, and `seed_db()` in `database/db.py`,
So that the application has a working SQLite data store with correct connection settings, idempotent schema creation, and sample data for development.

---

## File to Implement

**`database/db.py`** — currently a stub with student instructions. Replace stub bodies only; keep the module-level docstring and function signatures.

---

## Technical Specification

### `get_db()`
- Import `sqlite3` from stdlib only — no ORM.
- Return a `sqlite3.Connection`.
- Set `connection.row_factory = sqlite3.Row` so rows support column-name access (`row["email"]`).
- Execute `PRAGMA foreign_keys = ON` on every new connection.

### `init_db()`
- Call `get_db()` to obtain a connection.
- Execute the full schema using `CREATE TABLE IF NOT EXISTS` (safe to call on existing databases).
- **Schema:**

```sql
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    amount REAL NOT NULL CHECK (amount > 0),
    category TEXT NOT NULL CHECK (
        category IN ('Food','Bills','Health','Transport','Shopping','Entertainment','Other')
    ),
    date TEXT NOT NULL,
    description TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
```

- Commit and close the connection.

### `seed_db()`
- Call `get_db()` to obtain a connection.
- Insert a seed user using `INSERT OR IGNORE INTO users` (prevents duplicates on re-run).
- Use `werkzeug.security.generate_password_hash` to hash the seed user's password.
- Before inserting expenses, check the count: `SELECT COUNT(*) FROM expenses WHERE user_id = ?`. Only insert if count is 0.
- Insert at least 3 seed expenses across at least 2 different categories with realistic INR amounts (e.g. 480.00, 1200.00, 250.00).
- All seed dates must be valid `YYYY-MM-DD` ISO strings.
- Commit and close.

---

## Acceptance Criteria

**Given** `get_db()` is implemented and called,
**When** the function executes,
**Then** it returns a `sqlite3.Connection` object
**And** `connection.row_factory` is `sqlite3.Row`
**And** `PRAGMA foreign_keys` returns `1` on that connection

**Given** `get_db()` returns a connection,
**When** a SELECT query is executed and a row is fetched,
**Then** the row supports column-name access (e.g. `row["email"]`) without error

**Given** `init_db()` is called on an empty database,
**When** execution completes without error,
**Then** a `users` table exists with columns: `id`, `name`, `email`, `password_hash`, `created_at`
**And** an `expenses` table exists with columns: `id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`
**And** `expenses.user_id` is a foreign key referencing `users.id`
**And** `expenses.amount` has a `CHECK (amount > 0)` constraint
**And** `expenses.category` has a `CHECK (category IN (...))` constraint

**Given** `init_db()` is called on a database that already has tables and data,
**When** execution completes,
**Then** no error is raised
**And** the existing rows are not deleted or altered

**Given** `seed_db()` is called on an initialized database,
**When** execution completes,
**Then** at least one row exists in `users`
**And** at least three rows exist in `expenses` spanning at least two different categories
**And** all expense amounts are positive INR decimal values
**And** all seeded expenses have a valid `user_id` matching a row in `users`

**Given** `seed_db()` is called a second time,
**When** execution completes,
**Then** no duplicate user rows are created
**And** no error is raised

---

## Dependencies

- None. This is the first story and has no upstream story dependencies.

---

## Tests

Covered by `tests/test_db.py` (already written — 8 tests for `get_db`, `init_db`, `seed_db`).
