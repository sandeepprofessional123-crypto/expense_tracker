"""
Tests for Step 10: Quarterly Aggregated Expense Report
Spec: .claude/specs/10-quarterly-aggregated-expense-report.md

Behaviors under test (derived from the spec, NOT from the implementation):

Route: GET /reports/quarterly
  - Unauthenticated access → 302 redirect to /login
  - Authenticated, no expenses → 200 with empty-state message, no quarter cards
  - Authenticated, with expenses → 200, renders "Quarterly Report" heading
  - Each quarter card shows correct total = sum of expenses in that quarter
  - Category percentages within a quarter sum to exactly 100
  - Quarters ordered most-recent first (Q2 2026 before Q1 2026; 2026 before 2025)
  - Multi-quarter data renders multiple quarter cards
  - User isolation: one user cannot see another user's data

Unit: get_quarterly_breakdown(user_id)
  - Returns [] for a user with no expenses
  - Returns one item per distinct quarter
  - Label format is "Q<n> <year>" (e.g. "Q1 2026")
  - 'total' is a formatted string equal to the sum of expenses in that quarter
  - 'categories' is a list with 'name', 'amount', 'percent' keys
  - Categories sorted by amount descending
  - Single category gets 100%
  - Percentages across categories sum to 100 (including rounding correction)
  - 'year' and 'quarter' are integers with correct values
  - Most-recent-first ordering within the returned list
  - Cross-year ordering: 2026 before 2025
  - User isolation: only returns expenses belonging to the given user_id
"""

import sqlite3

import pytest
from werkzeug.security import generate_password_hash

import database.db as db_module
from app import app as flask_app
from database.db import init_db
from database.queries import get_quarterly_breakdown


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def db_path(tmp_path):
    """Return the path to a fresh, isolated SQLite database file."""
    return str(tmp_path / "test_spendly.db")


@pytest.fixture
def app(db_path, monkeypatch):
    """
    Flask app configured for testing with an isolated temp SQLite DB.

    monkeypatch replaces DB_PATH in database.db so that every call to
    get_db() uses the temp database, never the real spendly.db.
    """
    monkeypatch.setattr(db_module, "DB_PATH", db_path)

    flask_app.config.update(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "WTF_CSRF_ENABLED": False,
        }
    )

    with flask_app.app_context():
        init_db()
        yield flask_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def registered_user(client):
    """
    Register a fresh test user via /register and return (user_id, email, password).
    """
    email = "testuser@example.com"
    password = "testpass123"
    client.post(
        "/register",
        data={
            "name": "Test User",
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )
    conn = db_module.get_db()
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    user_id = row["id"]
    return user_id, email, password


@pytest.fixture
def auth_client(client, registered_user):
    """Test client with a valid session already injected (no password needed)."""
    user_id, _email, _password = registered_user
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = "Test User"
    return client


# ---------------------------------------------------------------------------
# DB helpers shared across test classes
# ---------------------------------------------------------------------------


def _create_user(name, email, password="pass123"):
    """Insert a user directly into the test DB and return user_id."""
    conn = db_module.get_db()
    cursor = conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        (name, email, generate_password_hash(password)),
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    return user_id


def _insert_expense(user_id, amount, category, date, description=None):
    """Insert a single expense directly into the test DB."""
    conn = db_module.get_db()
    conn.execute(
        "INSERT INTO expenses (user_id, amount, category, date, description)"
        " VALUES (?, ?, ?, ?, ?)",
        (user_id, amount, category, date, description),
    )
    conn.commit()
    conn.close()


# ===========================================================================
# Auth guard
# ===========================================================================


class TestAuthGuard:
    def test_unauthenticated_get_returns_302(self, client):
        """Unauthenticated GET /reports/quarterly must return a 302 redirect."""
        response = client.get("/reports/quarterly")
        assert response.status_code == 302, (
            "Unauthenticated GET /reports/quarterly must return 302, "
            f"got {response.status_code}"
        )

    def test_unauthenticated_get_redirects_to_login(self, client):
        """Unauthenticated GET /reports/quarterly must redirect to /login."""
        response = client.get("/reports/quarterly")
        location = response.headers.get("Location", "")
        assert "/login" in location, (
            f"Unauthenticated GET /reports/quarterly must redirect to /login, "
            f"got Location: {location}"
        )

    def test_unauthenticated_get_with_follow_redirects_lands_on_login(self, client):
        """Following the redirect from an unauthenticated request lands on the login page."""
        response = client.get("/reports/quarterly", follow_redirects=True)
        body = response.data.decode()
        assert response.status_code == 200, "Login page should return 200"
        assert "login" in body.lower(), (
            "After following the redirect, the login page content must appear"
        )


# ===========================================================================
# Empty state — user with no expenses
# ===========================================================================


class TestEmptyState:
    def test_no_expenses_returns_200(self, auth_client):
        """Authenticated user with zero expenses must get 200, not an error."""
        response = auth_client.get("/reports/quarterly")
        assert response.status_code == 200, (
            "Authenticated user with no expenses must get 200, "
            f"got {response.status_code}"
        )

    def test_no_expenses_shows_empty_state_message(self, auth_client):
        """Empty-state page must contain the spec-required empty-state message."""
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "No expenses recorded yet." in body, (
            "When user has no expenses, the empty-state message "
            "'No expenses recorded yet.' must appear"
        )

    def test_no_expenses_does_not_show_quarter_cards(self, auth_client):
        """Empty-state page must not render any quarter card elements."""
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "qr-card" not in body, (
            "No quarter card (qr-card) elements should appear when user has no expenses"
        )

    def test_no_expenses_includes_link_to_add_expense(self, auth_client):
        """Empty-state page must include a link to /expenses/add."""
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "/expenses/add" in body, (
            "Empty-state page must include a link to /expenses/add"
        )

    def test_no_expenses_does_not_show_quarter_labels(self, auth_client):
        """No Q1-Q4 labels should appear when there are no expenses."""
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        for quarter in ["Q1", "Q2", "Q3", "Q4"]:
            for year in range(2020, 2030):
                assert f"{quarter} {year}" not in body, (
                    f"Quarter label '{quarter} {year}' must not appear "
                    "when user has no expenses"
                )


# ===========================================================================
# Happy path — page renders correctly with expense data
# ===========================================================================


class TestHappyPath:
    def test_authenticated_user_with_expenses_returns_200(
        self, auth_client, registered_user
    ):
        """Authenticated user with at least one expense must get 200."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 100.00, "Food", "2026-04-15")
        response = auth_client.get("/reports/quarterly")
        assert response.status_code == 200, (
            "Authenticated user with expenses must get 200, "
            f"got {response.status_code}"
        )

    def test_page_renders_quarterly_report_heading(
        self, auth_client, registered_user
    ):
        """Page must contain 'Quarterly Report' as a heading."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 50.00, "Food", "2026-01-10")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "Quarterly Report" in body, (
            "Page must contain the 'Quarterly Report' heading"
        )

    def test_page_shows_back_to_dashboard_link(
        self, auth_client, registered_user
    ):
        """Page must include a link back to the dashboard."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 50.00, "Food", "2026-01-10")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "Back to Dashboard" in body, (
            "Page must contain a 'Back to Dashboard' navigation link"
        )

    def test_page_shows_q1_label_for_january_expense(
        self, auth_client, registered_user
    ):
        """An expense in January 2026 must produce a 'Q1 2026' quarter label."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 200.00, "Bills", "2026-01-15")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "Q1 2026" in body, (
            "Expense dated January 2026 must produce a 'Q1 2026' quarter label"
        )

    def test_page_shows_q2_label_for_april_expense(
        self, auth_client, registered_user
    ):
        """An expense in April 2026 must produce a 'Q2 2026' quarter label."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 300.00, "Food", "2026-04-01")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "Q2 2026" in body, (
            "Expense dated April 2026 must produce a 'Q2 2026' quarter label"
        )

    def test_page_does_not_show_empty_state_when_expenses_exist(
        self, auth_client, registered_user
    ):
        """When expenses exist, the empty-state message must not appear."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 100.00, "Food", "2026-04-01")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "No expenses recorded yet." not in body, (
            "Empty-state message must not appear when the user has expenses"
        )

    @pytest.mark.parametrize(
        "month,expected_quarter",
        [
            ("01", "Q1"), ("02", "Q1"), ("03", "Q1"),
            ("04", "Q2"), ("05", "Q2"), ("06", "Q2"),
            ("07", "Q3"), ("08", "Q3"), ("09", "Q3"),
            ("10", "Q4"), ("11", "Q4"), ("12", "Q4"),
        ],
    )
    def test_month_maps_to_correct_quarter_label(
        self, auth_client, registered_user, month, expected_quarter
    ):
        """Each calendar month must map to the correct Q1-Q4 label."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 100.00, "Food", f"2026-{month}-01")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert f"{expected_quarter} 2026" in body, (
            f"Month {month} must produce label '{expected_quarter} 2026'"
        )


# ===========================================================================
# Correct totals per quarter card
# ===========================================================================


class TestCorrectTotals:
    def test_single_expense_quarter_total_matches_amount(
        self, auth_client, registered_user
    ):
        """A quarter with one expense must display that amount as the total."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 450.00, "Food", "2026-04-01")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "450.00" in body, (
            "Quarter total must equal the single expense amount (450.00)"
        )

    def test_multi_expense_quarter_total_is_sum(
        self, auth_client, registered_user
    ):
        """A quarter with multiple expenses must display the sum as the total."""
        user_id, _, _ = registered_user
        # Q1 2026: 100 + 200 + 50 = 350
        _insert_expense(user_id, 100.00, "Food", "2026-01-10")
        _insert_expense(user_id, 200.00, "Transport", "2026-02-15")
        _insert_expense(user_id, 50.00, "Health", "2026-03-20")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "350.00" in body, (
            "Quarter total must be the sum of all expenses: 100 + 200 + 50 = 350.00"
        )

    def test_two_quarters_show_separate_totals(
        self, auth_client, registered_user
    ):
        """Expenses in Q1 and Q2 must appear as two independent totals."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 111.00, "Food", "2026-01-05")   # Q1
        _insert_expense(user_id, 222.00, "Bills", "2026-05-10")  # Q2
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "111.00" in body, "Q1 total of 111.00 must appear on the page"
        assert "222.00" in body, "Q2 total of 222.00 must appear on the page"

    def test_total_across_all_months_in_quarter(
        self, auth_client, registered_user
    ):
        """Expenses spread across all three months of a quarter must sum correctly."""
        user_id, _, _ = registered_user
        # Q3 2026: Jul + Aug + Sep = 300 + 400 + 100 = 800
        _insert_expense(user_id, 300.00, "Bills", "2026-07-01")
        _insert_expense(user_id, 400.00, "Food", "2026-08-15")
        _insert_expense(user_id, 100.00, "Health", "2026-09-30")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "800.00" in body, (
            "Q3 total must span all three months: 300 + 400 + 100 = 800.00"
        )

    def test_quarter_totals_not_combined_across_quarters(
        self, auth_client, registered_user
    ):
        """A quarter's total must only include expenses from that quarter."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 500.00, "Bills", "2026-01-01")    # Q1 only
        _insert_expense(user_id, 999.00, "Shopping", "2026-06-01") # Q2 only
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "1,499.00" not in body, (
            "Quarter totals must not be combined: expected separate 500.00 and 999.00"
        )
        assert "500.00" in body, "Q1 total of 500.00 must appear"
        assert "999.00" in body, "Q2 total of 999.00 must appear"


# ===========================================================================
# Quarter ordering — most-recent first
# ===========================================================================


class TestQuarterOrdering:
    def test_q2_appears_before_q1_same_year(
        self, auth_client, registered_user
    ):
        """Q2 2026 must appear before Q1 2026 in the rendered page."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 100.00, "Food", "2026-01-10")  # Q1
        _insert_expense(user_id, 200.00, "Bills", "2026-05-10") # Q2
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        q2_pos = body.find("Q2 2026")
        q1_pos = body.find("Q1 2026")
        assert q2_pos != -1, "Q2 2026 must appear in the page"
        assert q1_pos != -1, "Q1 2026 must appear in the page"
        assert q2_pos < q1_pos, (
            f"Q2 2026 (pos {q2_pos}) must appear before Q1 2026 (pos {q1_pos}) "
            "— most-recent quarter must come first"
        )

    def test_q1_2026_appears_before_q4_2025_cross_year(
        self, auth_client, registered_user
    ):
        """Q1 2026 must appear before Q4 2025 — 2026 is more recent than 2025."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 150.00, "Food", "2025-11-15")  # Q4 2025
        _insert_expense(user_id, 250.00, "Bills", "2026-01-20") # Q1 2026
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        q1_2026_pos = body.find("Q1 2026")
        q4_2025_pos = body.find("Q4 2025")
        assert q1_2026_pos != -1, "Q1 2026 must appear in the page"
        assert q4_2025_pos != -1, "Q4 2025 must appear in the page"
        assert q1_2026_pos < q4_2025_pos, (
            f"Q1 2026 (pos {q1_2026_pos}) must appear before Q4 2025 (pos {q4_2025_pos})"
        )

    def test_three_quarters_render_in_descending_order(
        self, auth_client, registered_user
    ):
        """With Q1, Q2, and Q3 data, the page must render Q3 → Q2 → Q1."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 100.00, "Food", "2026-01-10")   # Q1
        _insert_expense(user_id, 200.00, "Bills", "2026-05-10")  # Q2
        _insert_expense(user_id, 300.00, "Health", "2026-08-10") # Q3
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        q1_pos = body.find("Q1 2026")
        q2_pos = body.find("Q2 2026")
        q3_pos = body.find("Q3 2026")
        assert all(p != -1 for p in [q1_pos, q2_pos, q3_pos]), (
            "All three quarter labels must appear on the page"
        )
        assert q3_pos < q2_pos < q1_pos, (
            "Quarters must appear in most-recent-first order: "
            f"Q3 (pos {q3_pos}) → Q2 (pos {q2_pos}) → Q1 (pos {q1_pos})"
        )

    def test_q4_appears_before_q3_same_year(
        self, auth_client, registered_user
    ):
        """Q4 2026 must appear before Q3 2026 (most-recent first)."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 100.00, "Food", "2026-08-01")   # Q3
        _insert_expense(user_id, 200.00, "Bills", "2026-11-01")  # Q4
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        q4_pos = body.find("Q4 2026")
        q3_pos = body.find("Q3 2026")
        assert q4_pos != -1, "Q4 2026 must appear in the page"
        assert q3_pos != -1, "Q3 2026 must appear in the page"
        assert q4_pos < q3_pos, (
            f"Q4 2026 (pos {q4_pos}) must appear before Q3 2026 (pos {q3_pos})"
        )


# ===========================================================================
# Multi-quarter card rendering
# ===========================================================================


class TestMultiQuarterCards:
    def test_two_different_quarters_produce_two_cards(
        self, auth_client, registered_user
    ):
        """Expenses in two distinct quarters must produce two qr-card elements."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 100.00, "Food", "2026-01-10")  # Q1
        _insert_expense(user_id, 200.00, "Bills", "2026-05-10") # Q2
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        card_count = body.count("qr-card")
        assert card_count >= 2, (
            f"Two distinct quarters should produce at least 2 qr-card elements, "
            f"found {card_count}"
        )

    def test_same_quarter_expenses_collapse_into_one_card(
        self, auth_client, registered_user
    ):
        """Multiple expenses in the same quarter must produce exactly one quarter card."""
        user_id, _, _ = registered_user
        # All three in Q2 2026
        _insert_expense(user_id, 100.00, "Food", "2026-04-01")
        _insert_expense(user_id, 200.00, "Bills", "2026-05-15")
        _insert_expense(user_id, 50.00, "Health", "2026-06-30")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert body.count("Q2 2026") == 1, (
            "Three expenses in the same quarter must collapse into exactly one 'Q2 2026' card"
        )

    def test_four_quarters_all_render(
        self, auth_client, registered_user
    ):
        """Expenses in all four quarters of the same year must all render."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 100.00, "Food", "2026-02-01")    # Q1
        _insert_expense(user_id, 100.00, "Food", "2026-05-01")    # Q2
        _insert_expense(user_id, 100.00, "Food", "2026-08-01")    # Q3
        _insert_expense(user_id, 100.00, "Food", "2026-11-01")    # Q4
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        for label in ["Q1 2026", "Q2 2026", "Q3 2026", "Q4 2026"]:
            assert label in body, f"Quarter label '{label}' must appear on the page"


# ===========================================================================
# User isolation
# ===========================================================================


class TestUserIsolation:
    def test_other_user_expenses_do_not_appear_in_logged_in_user_report(
        self, auth_client, registered_user
    ):
        """The logged-in user must not see a different user's expense total."""
        other_user_id = _create_user(
            "Other Person", "other_person_iso@example.com"
        )
        _insert_expense(other_user_id, 999.00, "Shopping", "2026-03-01")
        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "999.00" not in body, (
            "Other user's expense total (999.00) must not appear in the "
            "authenticated user's quarterly report"
        )

    def test_logged_in_user_sees_own_data_but_not_others(
        self, auth_client, registered_user
    ):
        """The logged-in user sees their own expenses but not another user's."""
        user_id, _, _ = registered_user
        _insert_expense(user_id, 111.00, "Food", "2026-04-01")

        other_user_id = _create_user(
            "Stranger", "stranger_iso@example.com"
        )
        _insert_expense(other_user_id, 888.00, "Bills", "2026-04-02")

        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "111.00" in body, (
            "Logged-in user's own expense (111.00) must appear in the quarterly report"
        )
        assert "888.00" not in body, (
            "Other user's expense (888.00) must not appear in the quarterly report"
        )

    def test_empty_state_shown_when_only_other_users_have_expenses(
        self, auth_client, registered_user
    ):
        """If only other users have expenses, the logged-in user must see the empty state."""
        other_user_id = _create_user(
            "Rich User", "richuser_iso@example.com"
        )
        _insert_expense(other_user_id, 5000.00, "Bills", "2026-01-01")
        _insert_expense(other_user_id, 3000.00, "Shopping", "2026-04-01")

        response = auth_client.get("/reports/quarterly")
        body = response.data.decode()
        assert "No expenses recorded yet." in body, (
            "User with no personal expenses must see the empty-state message "
            "even when other users have expenses"
        )


# ===========================================================================
# Unit tests for get_quarterly_breakdown()
# ===========================================================================


class TestGetQuarterlyBreakdownUnit:
    """
    Direct unit tests for the get_quarterly_breakdown() query helper.
    Each test creates its own user to stay fully independent.
    """

    def test_returns_empty_list_for_user_with_no_expenses(self, app):
        """get_quarterly_breakdown() must return [] for a user with zero expenses."""
        user_id = _create_user("Empty User", "empty_qb@example.com")
        result = get_quarterly_breakdown(user_id)
        assert result == [], (
            f"get_quarterly_breakdown() must return [] for a user with no expenses, "
            f"got {result}"
        )

    def test_returns_one_item_for_single_quarter(self, app):
        """Expenses all in one quarter must produce a single-item list."""
        user_id = _create_user("One Q User", "oneq_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-04-01")
        _insert_expense(user_id, 200.00, "Bills", "2026-05-15")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1, (
            f"Expected 1 quarter in result, got {len(result)}: {result}"
        )

    def test_returns_two_items_for_two_distinct_quarters(self, app):
        """Expenses in two quarters must produce a two-item list."""
        user_id = _create_user("Two Q User", "twoq_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-01-10")  # Q1
        _insert_expense(user_id, 200.00, "Bills", "2026-05-10") # Q2
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 2, (
            f"Expected 2 quarters in result, got {len(result)}: {result}"
        )

    def test_label_format_q1(self, app):
        """Quarter label must be 'Q1 2026' for a February expense."""
        user_id = _create_user("Label Q1 User", "labelq1_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-02-10")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1, "Expected one quarter"
        assert result[0]["label"] == "Q1 2026", (
            f"Expected label 'Q1 2026', got '{result[0]['label']}'"
        )

    def test_label_format_q2(self, app):
        """Quarter label must be 'Q2 2026' for a May expense."""
        user_id = _create_user("Label Q2 User", "labelq2_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-05-01")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1, "Expected one quarter"
        assert result[0]["label"] == "Q2 2026", (
            f"Expected label 'Q2 2026', got '{result[0]['label']}'"
        )

    def test_label_format_q3(self, app):
        """Quarter label must be 'Q3 2026' for a July expense."""
        user_id = _create_user("Label Q3 User", "labelq3_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-07-04")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1, "Expected one quarter"
        assert result[0]["label"] == "Q3 2026", (
            f"Expected label 'Q3 2026', got '{result[0]['label']}'"
        )

    def test_label_format_q4(self, app):
        """Quarter label must be 'Q4 2026' for an October expense."""
        user_id = _create_user("Label Q4 User", "labelq4_qb@example.com")
        _insert_expense(user_id, 100.00, "Bills", "2026-10-10")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1, "Expected one quarter"
        assert result[0]["label"] == "Q4 2026", (
            f"Expected label 'Q4 2026', got '{result[0]['label']}'"
        )

    def test_total_is_formatted_string_equal_to_sum(self, app):
        """'total' must be a formatted string (e.g. '350.00') equal to the sum."""
        user_id = _create_user("Total User", "total_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-04-01")
        _insert_expense(user_id, 250.00, "Bills", "2026-05-15")  # Q2 total = 350
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1, "Both expenses should fall in Q2 2026"
        assert result[0]["total"] == "350.00", (
            f"Expected total '350.00', got '{result[0]['total']}'"
        )

    def test_total_is_a_string_not_a_number(self, app):
        """'total' must be a string (pre-formatted for display), not a number."""
        user_id = _create_user("Total Type User", "totaltype_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-04-01")
        result = get_quarterly_breakdown(user_id)
        assert isinstance(result[0]["total"], str), (
            f"'total' must be a string, got {type(result[0]['total'])}"
        )

    def test_year_field_is_correct_integer(self, app):
        """'year' field must be the integer year of the quarter."""
        user_id = _create_user("Year User", "year_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-07-04")  # Q3 2026
        result = get_quarterly_breakdown(user_id)
        assert result[0]["year"] == 2026, (
            f"Expected year 2026, got {result[0]['year']}"
        )

    def test_quarter_field_is_correct_integer(self, app):
        """'quarter' field must be the integer quarter number (1-4)."""
        user_id = _create_user("Quarter Field User", "quarterfield_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-07-04")  # Q3
        result = get_quarterly_breakdown(user_id)
        assert result[0]["quarter"] == 3, (
            f"Expected quarter 3 (July falls in Q3), got {result[0]['quarter']}"
        )

    def test_quarter_dict_has_required_top_level_keys(self, app):
        """Each quarter dict must have 'label', 'year', 'quarter', 'total', 'categories'."""
        user_id = _create_user("Keys User", "keys_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-03-01")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1
        q = result[0]
        for key in ("label", "year", "quarter", "total", "categories"):
            assert key in q, (
                f"Quarter dict must have '{key}' key; got keys: {list(q.keys())}"
            )

    def test_categories_is_a_list(self, app):
        """'categories' must be a list."""
        user_id = _create_user("Cat List User", "catlist_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-03-01")
        result = get_quarterly_breakdown(user_id)
        assert isinstance(result[0]["categories"], list), (
            f"'categories' must be a list, got {type(result[0]['categories'])}"
        )

    def test_categories_not_empty_when_expenses_exist(self, app):
        """'categories' list must not be empty when the quarter has expenses."""
        user_id = _create_user("Cat Non-Empty User", "catne_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-03-01")
        result = get_quarterly_breakdown(user_id)
        assert len(result[0]["categories"]) >= 1, (
            "'categories' must contain at least one entry when expenses exist"
        )

    def test_category_dict_has_name_amount_percent_keys(self, app):
        """Each category dict must have 'name', 'amount', and 'percent' keys."""
        user_id = _create_user("Cat Keys User", "catkeys_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-03-01")
        result = get_quarterly_breakdown(user_id)
        cat = result[0]["categories"][0]
        for key in ("name", "amount", "percent"):
            assert key in cat, (
                f"Category dict must have '{key}' key; got keys: {list(cat.keys())}"
            )

    def test_category_names_match_inserted_categories(self, app):
        """Category 'name' values must match the category strings of inserted expenses."""
        user_id = _create_user("Cat Names User", "catnames_qb@example.com")
        _insert_expense(user_id, 200.00, "Transport", "2026-03-01")
        _insert_expense(user_id, 100.00, "Health", "2026-03-15")
        result = get_quarterly_breakdown(user_id)
        cat_names = {cat["name"] for cat in result[0]["categories"]}
        assert "Transport" in cat_names, "Category 'Transport' must appear in result"
        assert "Health" in cat_names, "Category 'Health' must appear in result"

    def test_single_category_gets_100_percent(self, app):
        """A quarter with only one expense category must show 100% for that category."""
        user_id = _create_user("Single Cat User", "singlecat_qb@example.com")
        _insert_expense(user_id, 300.00, "Food", "2026-01-01")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1
        cats = result[0]["categories"]
        assert len(cats) == 1, "Only one category should appear"
        assert cats[0]["percent"] == 100, (
            f"Single category must show 100%, got {cats[0]['percent']}%"
        )

    def test_two_category_percentages_sum_to_100(self, app):
        """Category percentages for a two-category quarter must sum to exactly 100."""
        user_id = _create_user("Two Cat Pct User", "twocatpct_qb@example.com")
        _insert_expense(user_id, 300.00, "Food", "2026-01-01")
        _insert_expense(user_id, 200.00, "Transport", "2026-02-01")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1, "Both expenses are in Q1 2026"
        total_pct = sum(cat["percent"] for cat in result[0]["categories"])
        assert total_pct == 100, (
            f"Two-category percentages must sum to 100, got {total_pct}"
        )

    def test_three_category_percentages_sum_to_100(self, app):
        """Category percentages for a three-category quarter must sum to exactly 100."""
        user_id = _create_user("Three Cat Pct User", "threecatpct_qb@example.com")
        _insert_expense(user_id, 300.00, "Food", "2026-01-01")
        _insert_expense(user_id, 200.00, "Transport", "2026-02-01")
        _insert_expense(user_id, 100.00, "Bills", "2026-03-01")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1, "All three expenses are in Q1 2026"
        total_pct = sum(cat["percent"] for cat in result[0]["categories"])
        assert total_pct == 100, (
            f"Three-category percentages must sum to 100, got {total_pct}"
        )

    def test_seven_category_percentages_sum_to_100(self, app):
        """Category percentages for all 7 categories in one quarter must sum to 100."""
        user_id = _create_user("Seven Cat Pct User", "sevencatpct_qb@example.com")
        data = [
            (450.00, "Food"),
            (120.00, "Transport"),
            (1200.00, "Bills"),
            (350.00, "Health"),
            (500.00, "Entertainment"),
            (800.00, "Shopping"),
            (200.00, "Other"),
        ]
        for amount, category in data:
            _insert_expense(user_id, amount, category, "2026-04-01")
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 1, "All expenses are in Q2 2026"
        total_pct = sum(cat["percent"] for cat in result[0]["categories"])
        assert total_pct == 100, (
            f"Seven-category percentages must sum to 100, got {total_pct}"
        )

    def test_percent_values_are_integers(self, app):
        """Each category 'percent' must be an integer, not a float."""
        user_id = _create_user("Pct Type User", "pcttype_qb@example.com")
        _insert_expense(user_id, 300.00, "Food", "2026-04-01")
        _insert_expense(user_id, 100.00, "Bills", "2026-04-02")
        result = get_quarterly_breakdown(user_id)
        for cat in result[0]["categories"]:
            assert isinstance(cat["percent"], int), (
                f"Category percent must be an int, got {type(cat['percent'])} "
                f"for category '{cat['name']}'"
            )

    def test_categories_sorted_by_amount_descending(self, app):
        """Categories within a quarter must be sorted from highest to lowest amount."""
        user_id = _create_user("Sort User", "sort_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-04-01")
        _insert_expense(user_id, 500.00, "Bills", "2026-04-02")
        _insert_expense(user_id, 200.00, "Transport", "2026-04-03")
        result = get_quarterly_breakdown(user_id)
        cats = result[0]["categories"]
        assert cats[0]["name"] == "Bills", (
            f"Highest-amount category 'Bills' must be first, got '{cats[0]['name']}'"
        )
        assert cats[-1]["name"] == "Food", (
            f"Lowest-amount category 'Food' must be last, got '{cats[-1]['name']}'"
        )

    def test_most_recent_quarter_is_first_in_list_same_year(self, app):
        """get_quarterly_breakdown() must return the most-recent quarter first."""
        user_id = _create_user("Order User", "order_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-01-10")  # Q1
        _insert_expense(user_id, 200.00, "Bills", "2026-05-10") # Q2
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 2, "Expected two quarters"
        assert result[0]["label"] == "Q2 2026", (
            f"Most-recent quarter (Q2 2026) must be first; got '{result[0]['label']}'"
        )
        assert result[1]["label"] == "Q1 2026", (
            f"Older quarter (Q1 2026) must be second; got '{result[1]['label']}'"
        )

    def test_cross_year_most_recent_year_is_first(self, app):
        """Q1 2026 must come before Q4 2025 — 2026 is more recent than 2025."""
        user_id = _create_user("CrossYear User", "crossyear_qb@example.com")
        _insert_expense(user_id, 150.00, "Food", "2025-11-15")  # Q4 2025
        _insert_expense(user_id, 250.00, "Bills", "2026-01-20") # Q1 2026
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 2, "Expected two quarters"
        assert result[0]["label"] == "Q1 2026", (
            f"Q1 2026 must be first (more recent than Q4 2025); got '{result[0]['label']}'"
        )
        assert result[1]["label"] == "Q4 2025", (
            f"Q4 2025 must be second; got '{result[1]['label']}'"
        )

    def test_user_isolation_only_returns_own_expenses(self, app):
        """get_quarterly_breakdown() must only aggregate expenses for the given user_id."""
        user_a = _create_user("User A", "user_a_qb@example.com")
        user_b = _create_user("User B", "user_b_qb@example.com")
        _insert_expense(user_a, 500.00, "Bills", "2026-04-01")
        _insert_expense(user_b, 999.00, "Shopping", "2026-04-01")

        result_a = get_quarterly_breakdown(user_a)
        assert result_a[0]["total"] == "500.00", (
            f"User A's total should be '500.00', got '{result_a[0]['total']}'"
        )

        result_b = get_quarterly_breakdown(user_b)
        assert result_b[0]["total"] == "999.00", (
            f"User B's total should be '999.00', got '{result_b[0]['total']}'"
        )

    def test_user_isolation_does_not_inflate_totals(self, app):
        """Two users with expenses in the same quarter must not inflate each other's totals."""
        user_a = _create_user("Inflate A", "inflatoa_qb@example.com")
        user_b = _create_user("Inflate B", "inflatob_qb@example.com")
        _insert_expense(user_a, 300.00, "Food", "2026-04-01")
        _insert_expense(user_b, 700.00, "Food", "2026-04-01")

        result_a = get_quarterly_breakdown(user_a)
        assert result_a[0]["total"] == "300.00", (
            f"User A's Q2 total must be '300.00' (not inflated by User B); "
            f"got '{result_a[0]['total']}'"
        )

    def test_four_quarters_all_returned_with_correct_labels(self, app):
        """Expenses spread across all four quarters must produce four correctly-labelled items."""
        user_id = _create_user("All Four Q User", "allfourq_qb@example.com")
        _insert_expense(user_id, 100.00, "Food", "2026-02-01")     # Q1
        _insert_expense(user_id, 200.00, "Bills", "2026-05-01")    # Q2
        _insert_expense(user_id, 300.00, "Health", "2026-08-01")   # Q3
        _insert_expense(user_id, 400.00, "Shopping", "2026-11-01") # Q4
        result = get_quarterly_breakdown(user_id)
        assert len(result) == 4, f"Expected 4 quarters, got {len(result)}"
        labels = [q["label"] for q in result]
        # Most-recent first: Q4 → Q3 → Q2 → Q1
        assert labels[0] == "Q4 2026", (
            f"First (most-recent) must be 'Q4 2026', got '{labels[0]}'"
        )
        assert labels[1] == "Q3 2026", (
            f"Second must be 'Q3 2026', got '{labels[1]}'"
        )
        assert labels[2] == "Q2 2026", (
            f"Third must be 'Q2 2026', got '{labels[2]}'"
        )
        assert labels[3] == "Q1 2026", (
            f"Last (oldest) must be 'Q1 2026', got '{labels[3]}'"
        )
