"""
Tests for Step 1: Database Setup
Spec: .claude/specs/01-database-setup.md

Behaviors under test (derived from the spec, not the implementation):

get_db():
  - Returns a sqlite3.Connection object
  - row_factory is sqlite3.Row → rows accessible by column name
  - PRAGMA foreign_keys = ON is enabled on every connection
  - Connection is usable (can execute simple queries)

init_db():
  - Creates 'users' table (CREATE TABLE IF NOT EXISTS)
  - Creates 'expenses' table (CREATE TABLE IF NOT EXISTS)
  - Safe to call multiple times without error
  - Does not wipe existing data on repeated calls
  - users table has all required columns: id, name, email, password_hash, created_at
  - expenses table has all required columns: id, user_id, amount, category, date,
    description, created_at

Schema constraints (enforced by the tables init_db() creates):
  - users.email is UNIQUE → duplicate raises IntegrityError
  - users.name, users.email, users.password_hash are NOT NULL
  - expenses.amount, expenses.category, expenses.date are NOT NULL
  - expenses.description is nullable
  - expenses.user_id is a FK to users.id → invalid id raises IntegrityError when
    foreign keys are enabled
  - expenses.amount stored as REAL (float), not INTEGER
  - users.id autoincrement → two inserts get different IDs

seed_db():
  - Inserts exactly 1 demo user
  - Demo user name is "Demo User"
  - Demo user email is "demo@spendly.com"
  - Password is hashed (not plaintext "demo123")
  - Hashed password verifies against "demo123" via werkzeug
  - Inserts exactly 8 sample expenses
  - All expenses are linked to the demo user
  - All 7 valid categories are represented (at least one expense per category)
  - All expense categories are from the fixed valid list
  - Expense dates follow YYYY-MM-DD format
  - Expense amounts are positive
  - Expense amounts are stored as floats
  - Idempotent: calling seed_db() 3× still yields 1 user and 8 expenses
  - Early-exit: when users table already has data, no extra rows are inserted
"""

import re
import sqlite3

import pytest
from werkzeug.security import check_password_hash

import database.db as db_module
from database.db import get_db, init_db, seed_db

# ---------------------------------------------------------------------------
# Fixed valid category list from the spec
# ---------------------------------------------------------------------------

VALID_CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def db_path(tmp_path):
    """Return the path to a fresh isolated SQLite database file."""
    return str(tmp_path / "test_spendly.db")


@pytest.fixture
def patched_db(db_path, monkeypatch):
    """
    Redirect DB_PATH in database.db to the temp file so that every call to
    get_db() in the module under test uses the isolated database.
    monkeypatch automatically reverses the patch after each test.
    """
    monkeypatch.setattr(db_module, "DB_PATH", db_path)


@pytest.fixture
def initialized_db(patched_db):
    """Patch DB_PATH and call init_db() once — tables are ready."""
    init_db()


@pytest.fixture
def seeded_db(initialized_db):
    """Patch DB_PATH, init, and seed — demo data is present."""
    seed_db()


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _col_names(conn, table):
    """Return the set of column names for *table*."""
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {row["name"] for row in rows}


# ===========================================================================
# get_db()
# ===========================================================================


class TestGetDb:
    def test_returns_sqlite_connection(self, patched_db):
        """get_db() must return a sqlite3.Connection instance."""
        conn = get_db()
        try:
            assert isinstance(conn, sqlite3.Connection), (
                "get_db() must return a sqlite3.Connection"
            )
        finally:
            conn.close()

    def test_row_factory_is_sqlite_row(self, patched_db):
        """get_db() must set row_factory = sqlite3.Row."""
        conn = get_db()
        try:
            assert conn.row_factory is sqlite3.Row, (
                "get_db() must set conn.row_factory to sqlite3.Row"
            )
        finally:
            conn.close()

    def test_rows_accessible_by_column_name(self, initialized_db):
        """Rows fetched from a get_db() connection must support column-name access."""
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Alice", "alice@example.com", "hashed_pw"),
            )
            conn.commit()
            row = conn.execute(
                "SELECT name, email FROM users WHERE email = ?",
                ("alice@example.com",),
            ).fetchone()
            assert row["name"] == "Alice", (
                "Row must be accessible by column name 'name'"
            )
            assert row["email"] == "alice@example.com", (
                "Row must be accessible by column name 'email'"
            )
        finally:
            conn.close()

    def test_foreign_keys_pragma_is_on(self, patched_db):
        """get_db() must enable PRAGMA foreign_keys = ON (returned value must be 1)."""
        conn = get_db()
        try:
            result = conn.execute("PRAGMA foreign_keys").fetchone()
            assert result[0] == 1, (
                "PRAGMA foreign_keys must be 1 (ON) after calling get_db()"
            )
        finally:
            conn.close()

    def test_connection_is_usable(self, patched_db):
        """get_db() must return a connection capable of executing queries."""
        conn = get_db()
        try:
            row = conn.execute("SELECT 1 AS val").fetchone()
            assert row is not None, "Connection returned by get_db() must be usable"
            assert row["val"] == 1, "Simple SELECT 1 must return 1"
        finally:
            conn.close()

    def test_each_call_returns_independent_connection(self, patched_db):
        """Two successive get_db() calls must each return a working connection."""
        conn1 = get_db()
        conn2 = get_db()
        try:
            assert conn1 is not conn2, (
                "Each call to get_db() should return an independent connection object"
            )
        finally:
            conn1.close()
            conn2.close()


# ===========================================================================
# init_db()
# ===========================================================================


class TestInitDb:
    def test_creates_users_table(self, initialized_db):
        """init_db() must create a table named 'users'."""
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
            ).fetchone()
            assert row is not None, "'users' table must exist after init_db()"
        finally:
            conn.close()

    def test_creates_expenses_table(self, initialized_db):
        """init_db() must create a table named 'expenses'."""
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='expenses'"
            ).fetchone()
            assert row is not None, "'expenses' table must exist after init_db()"
        finally:
            conn.close()

    def test_is_idempotent_no_error(self, initialized_db):
        """Calling init_db() multiple times must not raise any exception."""
        try:
            init_db()
            init_db()
        except Exception as exc:
            pytest.fail(f"init_db() raised an exception on repeated call: {exc}")

    def test_repeated_call_preserves_existing_data(self, initialized_db):
        """A second init_db() call must not delete rows already in the database."""
        conn = get_db()
        conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Bob", "bob@example.com", "hash_bob"),
        )
        conn.commit()
        conn.close()

        init_db()  # second call — must not wipe data

        conn = get_db()
        try:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            assert count == 1, (
                "Existing rows must survive a second init_db() call"
            )
        finally:
            conn.close()

    # ----- users table column checks -----

    @pytest.mark.parametrize("column", ["id", "name", "email", "password_hash", "created_at"])
    def test_users_table_has_required_column(self, initialized_db, column):
        """users table must contain every required column."""
        conn = get_db()
        try:
            cols = _col_names(conn, "users")
            assert column in cols, (
                f"'users' table must have a '{column}' column; found: {cols}"
            )
        finally:
            conn.close()

    # ----- expenses table column checks -----

    @pytest.mark.parametrize(
        "column",
        ["id", "user_id", "amount", "category", "date", "description", "created_at"],
    )
    def test_expenses_table_has_required_column(self, initialized_db, column):
        """expenses table must contain every required column."""
        conn = get_db()
        try:
            cols = _col_names(conn, "expenses")
            assert column in cols, (
                f"'expenses' table must have a '{column}' column; found: {cols}"
            )
        finally:
            conn.close()

    def test_can_insert_user_after_init(self, initialized_db):
        """After init_db(), a valid INSERT into users must succeed."""
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Carol", "carol@example.com", "hashed"),
            )
            conn.commit()
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            assert count == 1, "Should be able to INSERT a valid user after init_db()"
        finally:
            conn.close()

    def test_can_insert_expense_after_init(self, initialized_db):
        """After init_db(), a valid INSERT into expenses must succeed."""
        conn = get_db()
        try:
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Dave", "dave@example.com", "hashed"),
            )
            user_id = cursor.lastrowid
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
                (user_id, 25.0, "Food", "2026-06-01"),
            )
            conn.commit()
            count = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
            assert count == 1, "Should be able to INSERT a valid expense after init_db()"
        finally:
            conn.close()


# ===========================================================================
# Schema constraints
# ===========================================================================


class TestSchemaConstraints:
    # ----- users NOT NULL -----

    def test_null_name_raises_integrity_error(self, initialized_db):
        """Inserting a user with NULL name must raise IntegrityError."""
        conn = get_db()
        try:
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                    (None, "user@example.com", "hash"),
                )
                conn.commit()
        finally:
            conn.close()

    def test_null_email_raises_integrity_error(self, initialized_db):
        """Inserting a user with NULL email must raise IntegrityError."""
        conn = get_db()
        try:
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                    ("NoEmail", None, "hash"),
                )
                conn.commit()
        finally:
            conn.close()

    def test_null_password_hash_raises_integrity_error(self, initialized_db):
        """Inserting a user with NULL password_hash must raise IntegrityError."""
        conn = get_db()
        try:
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                    ("NoPw", "nopw@example.com", None),
                )
                conn.commit()
        finally:
            conn.close()

    # ----- users UNIQUE email -----

    def test_duplicate_email_raises_integrity_error(self, initialized_db):
        """Inserting two users with the same email must raise IntegrityError."""
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("First", "same@example.com", "hash1"),
            )
            conn.commit()
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                    ("Second", "same@example.com", "hash2"),
                )
                conn.commit()
        finally:
            conn.close()

    def test_different_emails_are_allowed(self, initialized_db):
        """Two users with different emails must both insert without error."""
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Alice", "alice@example.com", "hashA"),
            )
            conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Bob", "bob@example.com", "hashB"),
            )
            conn.commit()
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            assert count == 2, "Two users with distinct emails must both be inserted"
        finally:
            conn.close()

    # ----- users autoincrement -----

    def test_users_id_autoincrement(self, initialized_db):
        """Two users must receive different autoincrement IDs."""
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Alice", "alice@example.com", "h1"),
            )
            conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Bob", "bob@example.com", "h2"),
            )
            conn.commit()
            rows = conn.execute("SELECT id FROM users ORDER BY id").fetchall()
            assert rows[0]["id"] != rows[1]["id"], (
                "Two users must have different autoincrement IDs"
            )
        finally:
            conn.close()

    # ----- expenses NOT NULL -----

    def _insert_user(self, conn):
        """Helper: insert a throwaway user and return its id."""
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("TestUser", "testuser@example.com", "hash"),
        )
        conn.commit()
        return cursor.lastrowid

    def test_null_amount_raises_integrity_error(self, initialized_db):
        """Inserting an expense with NULL amount must raise IntegrityError."""
        conn = get_db()
        try:
            uid = self._insert_user(conn)
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
                    (uid, None, "Food", "2026-06-01"),
                )
                conn.commit()
        finally:
            conn.close()

    def test_null_category_raises_integrity_error(self, initialized_db):
        """Inserting an expense with NULL category must raise IntegrityError."""
        conn = get_db()
        try:
            uid = self._insert_user(conn)
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
                    (uid, 50.0, None, "2026-06-01"),
                )
                conn.commit()
        finally:
            conn.close()

    def test_null_date_raises_integrity_error(self, initialized_db):
        """Inserting an expense with NULL date must raise IntegrityError."""
        conn = get_db()
        try:
            uid = self._insert_user(conn)
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
                    (uid, 50.0, "Food", None),
                )
                conn.commit()
        finally:
            conn.close()

    # ----- expenses description nullable -----

    def test_null_description_is_allowed(self, initialized_db):
        """Inserting an expense with NULL description must succeed."""
        conn = get_db()
        try:
            uid = self._insert_user(conn)
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description)"
                " VALUES (?, ?, ?, ?, ?)",
                (uid, 50.0, "Food", "2026-06-01", None),
            )
            conn.commit()
            count = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
            assert count == 1, "Expense with NULL description must be permitted"
        finally:
            conn.close()

    # ----- expenses FK enforcement -----

    def test_invalid_user_id_raises_integrity_error_when_fk_on(self, initialized_db):
        """Inserting an expense with a non-existent user_id must raise IntegrityError
        because get_db() enables PRAGMA foreign_keys = ON."""
        conn = get_db()
        try:
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
                    (99999, 50.0, "Food", "2026-06-01"),
                )
                conn.commit()
        finally:
            conn.close()

    # ----- expenses amount as REAL -----

    def test_amount_stored_as_float(self, initialized_db):
        """expenses.amount must be stored and returned as a float (REAL), not an int."""
        conn = get_db()
        try:
            uid = self._insert_user(conn)
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
                (uid, 12.75, "Transport", "2026-06-01"),
            )
            conn.commit()
            row = conn.execute("SELECT amount FROM expenses").fetchone()
            assert abs(row["amount"] - 12.75) < 0.001, (
                "Amount must survive a round-trip as a float; "
                f"expected ~12.75, got {row['amount']}"
            )
        finally:
            conn.close()

    def test_amount_with_decimal_is_preserved(self, initialized_db):
        """Decimal precision must not be truncated to integer when storing amount."""
        conn = get_db()
        try:
            uid = self._insert_user(conn)
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
                (uid, 99.99, "Bills", "2026-06-02"),
            )
            conn.commit()
            row = conn.execute("SELECT amount FROM expenses").fetchone()
            assert row["amount"] != 99, (
                "Amount 99.99 must not be truncated to integer 99"
            )
            assert abs(row["amount"] - 99.99) < 0.001, (
                f"Amount precision lost; expected ~99.99, got {row['amount']}"
            )
        finally:
            conn.close()


# ===========================================================================
# seed_db()
# ===========================================================================


class TestSeedDb:
    def test_inserts_exactly_one_user(self, seeded_db):
        """seed_db() must insert exactly 1 user row."""
        conn = get_db()
        try:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            assert count == 1, (
                f"seed_db() must insert exactly 1 user, found {count}"
            )
        finally:
            conn.close()

    def test_demo_user_name(self, seeded_db):
        """seed_db() demo user must have name 'Demo User'."""
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT name FROM users WHERE email = ?", ("demo@spendly.com",)
            ).fetchone()
            assert row is not None, "Demo user with email 'demo@spendly.com' must exist"
            assert row["name"] == "Demo User", (
                f"Demo user name must be 'Demo User', got '{row['name']}'"
            )
        finally:
            conn.close()

    def test_demo_user_email(self, seeded_db):
        """seed_db() must insert a user with email 'demo@spendly.com'."""
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
            ).fetchone()
            assert row is not None, (
                "A user with email 'demo@spendly.com' must exist after seed_db()"
            )
        finally:
            conn.close()

    def test_password_is_not_plaintext(self, seeded_db):
        """seed_db() must store a hashed password, not the string 'demo123'."""
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT password_hash FROM users WHERE email = ?",
                ("demo@spendly.com",),
            ).fetchone()
            assert row is not None, "Demo user must exist"
            assert row["password_hash"] != "demo123", (
                "password_hash must not be the plaintext password 'demo123'"
            )
        finally:
            conn.close()

    def test_password_hash_verifies_against_demo123(self, seeded_db):
        """seed_db() password hash must verify correctly against 'demo123'."""
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT password_hash FROM users WHERE email = ?",
                ("demo@spendly.com",),
            ).fetchone()
            assert row is not None, "Demo user must exist"
            assert check_password_hash(row["password_hash"], "demo123"), (
                "check_password_hash(hash, 'demo123') must return True for the demo user"
            )
        finally:
            conn.close()

    def test_inserts_exactly_8_expenses(self, seeded_db):
        """seed_db() must insert exactly 8 expense rows."""
        conn = get_db()
        try:
            count = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
            assert count == 8, (
                f"seed_db() must insert exactly 8 expenses, found {count}"
            )
        finally:
            conn.close()

    def test_all_expenses_linked_to_demo_user(self, seeded_db):
        """Every seeded expense must have user_id matching the demo user."""
        conn = get_db()
        try:
            demo = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
            ).fetchone()
            assert demo is not None, "Demo user must exist"
            demo_id = demo["id"]

            orphans = conn.execute(
                "SELECT COUNT(*) FROM expenses WHERE user_id != ?", (demo_id,)
            ).fetchone()[0]
            assert orphans == 0, (
                "All seeded expenses must be linked to the demo user (no orphan rows)"
            )
        finally:
            conn.close()

    def test_all_7_categories_are_represented(self, seeded_db):
        """seed_db() must insert at least one expense per category (7 categories)."""
        conn = get_db()
        try:
            rows = conn.execute("SELECT DISTINCT category FROM expenses").fetchall()
            found = {row["category"] for row in rows}
            missing = set(VALID_CATEGORIES) - found
            assert not missing, (
                f"seed_db() must have at least one expense for each category; "
                f"missing: {missing}"
            )
        finally:
            conn.close()

    def test_all_expense_categories_are_from_valid_list(self, seeded_db):
        """Every seeded expense category must be one of the 7 valid values."""
        conn = get_db()
        try:
            rows = conn.execute("SELECT category FROM expenses").fetchall()
            for row in rows:
                assert row["category"] in VALID_CATEGORIES, (
                    f"Category '{row['category']}' is not in the valid category list"
                )
        finally:
            conn.close()

    def test_expense_dates_follow_yyyy_mm_dd_format(self, seeded_db):
        """All seeded expense dates must match YYYY-MM-DD format."""
        conn = get_db()
        try:
            rows = conn.execute("SELECT date FROM expenses").fetchall()
            assert rows, "There must be expense rows to check dates"
            for row in rows:
                assert DATE_RE.match(row["date"]), (
                    f"Date '{row['date']}' does not match required YYYY-MM-DD format"
                )
        finally:
            conn.close()

    def test_expense_amounts_are_positive(self, seeded_db):
        """All seeded expense amounts must be greater than zero."""
        conn = get_db()
        try:
            rows = conn.execute("SELECT amount FROM expenses").fetchall()
            for row in rows:
                assert row["amount"] > 0, (
                    f"Seeded expense amount {row['amount']} must be positive (> 0)"
                )
        finally:
            conn.close()

    def test_expense_amounts_are_stored_as_floats(self, seeded_db):
        """Seeded expense amounts must be stored as float (REAL), not int."""
        conn = get_db()
        try:
            rows = conn.execute("SELECT amount FROM expenses").fetchall()
            for row in rows:
                assert isinstance(row["amount"], float), (
                    f"Amount {row['amount']} must be a float, got {type(row['amount'])}"
                )
        finally:
            conn.close()

    # ----- idempotency -----

    def test_idempotent_user_count(self, initialized_db):
        """Calling seed_db() 3 times must still yield exactly 1 user."""
        seed_db()
        seed_db()
        seed_db()
        conn = get_db()
        try:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            assert count == 1, (
                f"Multiple seed_db() calls must not duplicate the demo user; found {count}"
            )
        finally:
            conn.close()

    def test_idempotent_expense_count(self, initialized_db):
        """Calling seed_db() 3 times must still yield exactly 8 expenses."""
        seed_db()
        seed_db()
        seed_db()
        conn = get_db()
        try:
            count = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
            assert count == 8, (
                f"Multiple seed_db() calls must not duplicate expenses; found {count}"
            )
        finally:
            conn.close()

    # ----- early exit when data already present -----

    def test_early_exit_when_users_table_already_has_data(self, initialized_db):
        """seed_db() must not insert the demo user when the users table is non-empty."""
        conn = get_db()
        conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Existing User", "existing@example.com", "some_hash"),
        )
        conn.commit()
        conn.close()

        seed_db()  # table is non-empty → must return early

        conn = get_db()
        try:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            assert count == 1, (
                "seed_db() must not insert a demo user when users table already has data; "
                f"found {count} users"
            )
            demo = conn.execute(
                "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
            ).fetchone()
            assert demo is None, (
                "seed_db() must not insert 'demo@spendly.com' when table already has rows"
            )
        finally:
            conn.close()

    def test_early_exit_leaves_expenses_untouched(self, initialized_db):
        """When seed_db() exits early, it must not insert any expenses either."""
        conn = get_db()
        conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Existing User", "existing@example.com", "some_hash"),
        )
        conn.commit()
        conn.close()

        seed_db()  # must be a no-op

        conn = get_db()
        try:
            count = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
            assert count == 0, (
                "seed_db() must not insert expenses when it exits early; "
                f"found {count} expense rows"
            )
        finally:
            conn.close()
