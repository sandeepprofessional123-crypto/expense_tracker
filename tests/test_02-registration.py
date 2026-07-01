"""
Tests for Step 02: User Registration
Spec: .claude/specs/02-registration.md

Behaviors under test (derived from spec, not implementation):

GET /register:
  - Returns 200 — public route, no auth needed
  - Renders a <form> with method POST
  - Form has all four required input fields: name, email, password, confirm_password

POST /register — Happy Path:
  - Valid submission → 302 redirect to /login
  - Exactly one user row created in the DB
  - Stored name and email match submission
  - password_hash is not plaintext; verifies via check_password_hash
  - Following the redirect lands on the login page
  - A success flash message is visible after redirect

POST /register — Validation Errors (re-render form, HTTP 200, no DB insert):
  - Any single missing field (name, email, password, confirm_password) → error
  - All empty fields → error
  - Whitespace-only name (stripped to empty) → error, no insert
  - Whitespace-only email (stripped to empty) → error, no insert
  - Passwords do not match → "Passwords do not match" error, no insert
  - Duplicate email → "Email already registered" error, still only 1 user in DB

Edge cases:
  - SQL injection in name/email handled safely (no 500, tables intact)
  - Very long name does not cause a 500
  - Two identical valid POSTs result in exactly 1 user in DB

Unit tests for create_user() helper:
  - Returns a positive integer id
  - Inserts a row with correct name and email
  - Does not store plaintext password
  - Stored hash verifies against the original password
  - Raises sqlite3.IntegrityError on duplicate email
  - Different users receive different ids
  - Same name but different email — both users created
"""

import sqlite3

import pytest
from werkzeug.security import check_password_hash

import database.db as db_module
from app import app as flask_app
from database.db import create_user, init_db


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def db_path(tmp_path):
    """Return the path to a fresh, isolated SQLite database file (unique per test)."""
    return str(tmp_path / "test_spendly.db")


@pytest.fixture
def app(db_path, monkeypatch):
    """
    Flask test app backed by an isolated temp SQLite DB.

    monkeypatch replaces DB_PATH in database.db so every call to get_db() —
    whether from route handlers or helper functions — uses the temp database,
    never the real spendly.db.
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
    """Flask test client with an empty, initialised database."""
    return app.test_client()


# ---------------------------------------------------------------------------
# Shared valid registration payload
# ---------------------------------------------------------------------------

_VALID_REG_DATA = {
    "name": "Alice Smith",
    "email": "alice@example.com",
    "password": "securePass1",
    "confirm_password": "securePass1",
}


# ---------------------------------------------------------------------------
# DB query helpers (use the already-patched get_db())
# ---------------------------------------------------------------------------


def _count_users():
    """Return the number of rows currently in the users table."""
    conn = db_module.get_db()
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    return count


def _get_user_by_email(email):
    """Fetch a single user row by email, or None if not found."""
    conn = db_module.get_db()
    row = conn.execute(
        "SELECT * FROM users WHERE email = ?", (email,)
    ).fetchone()
    conn.close()
    return row


# ===========================================================================
# GET /register
# ===========================================================================


class TestGetRegister:
    def test_get_register_returns_200(self, client):
        """GET /register must return HTTP 200."""
        response = client.get("/register")
        assert response.status_code == 200, "GET /register should return 200"

    def test_get_register_is_publicly_accessible(self, client):
        """GET /register must not redirect unauthenticated visitors."""
        response = client.get("/register")
        assert response.status_code != 302, (
            "GET /register must not redirect unauthenticated visitors"
        )

    def test_get_register_renders_html_form(self, client):
        """GET /register must render a page containing a <form> element."""
        response = client.get("/register")
        body = response.data.decode()
        assert "<form" in body.lower(), "Registration page must contain a <form> element"

    def test_get_register_form_uses_post_method(self, client):
        """The registration form must declare method POST."""
        response = client.get("/register")
        body = response.data.decode()
        assert "post" in body.lower(), (
            "Registration form must declare method='post' (case-insensitive)"
        )

    def test_get_register_form_has_name_field(self, client):
        """GET /register must render an input with name='name'."""
        response = client.get("/register")
        body = response.data.decode()
        assert 'name="name"' in body, "Form must contain an input with name='name'"

    def test_get_register_form_has_email_field(self, client):
        """GET /register must render an input with name='email'."""
        response = client.get("/register")
        body = response.data.decode()
        assert 'name="email"' in body, "Form must contain an input with name='email'"

    def test_get_register_form_has_password_field(self, client):
        """GET /register must render an input with name='password'."""
        response = client.get("/register")
        body = response.data.decode()
        assert 'name="password"' in body, (
            "Form must contain an input with name='password'"
        )

    def test_get_register_form_has_confirm_password_field(self, client):
        """GET /register must render an input with name='confirm_password'."""
        response = client.get("/register")
        body = response.data.decode()
        assert 'name="confirm_password"' in body, (
            "Form must contain an input with name='confirm_password'"
        )


# ===========================================================================
# POST /register — Happy Path
# ===========================================================================


class TestPostRegisterHappyPath:
    def test_valid_registration_returns_302(self, client):
        """POST /register with all valid fields must return 302 redirect."""
        response = client.post("/register", data=_VALID_REG_DATA)
        assert response.status_code == 302, (
            "Valid registration POST must respond with 302 redirect"
        )

    def test_valid_registration_redirects_to_login(self, client):
        """POST /register with valid data must redirect to /login."""
        response = client.post("/register", data=_VALID_REG_DATA)
        location = response.headers.get("Location", "")
        assert "/login" in location, (
            f"Valid registration must redirect to /login, got Location: '{location}'"
        )

    def test_valid_registration_creates_exactly_one_user(self, client):
        """POST /register with valid data must insert exactly one user into the DB."""
        assert _count_users() == 0, "DB should start empty"
        client.post("/register", data=_VALID_REG_DATA)
        assert _count_users() == 1, (
            "Exactly one user row must be in the DB after successful registration"
        )

    def test_valid_registration_stores_correct_name(self, client):
        """The registered user's name must match the submitted value."""
        client.post("/register", data=_VALID_REG_DATA)
        user = _get_user_by_email(_VALID_REG_DATA["email"])
        assert user is not None, "User must exist in DB after registration"
        assert user["name"] == _VALID_REG_DATA["name"], (
            f"Expected name '{_VALID_REG_DATA['name']}', got '{user['name']}'"
        )

    def test_valid_registration_stores_correct_email(self, client):
        """The registered user's email must match the submitted value."""
        client.post("/register", data=_VALID_REG_DATA)
        user = _get_user_by_email(_VALID_REG_DATA["email"])
        assert user is not None, "User must exist in DB after registration"
        assert user["email"] == _VALID_REG_DATA["email"], (
            f"Expected email '{_VALID_REG_DATA['email']}', got '{user['email']}'"
        )

    def test_valid_registration_does_not_store_plaintext_password(self, client):
        """The password must never be stored as plaintext in password_hash."""
        client.post("/register", data=_VALID_REG_DATA)
        user = _get_user_by_email(_VALID_REG_DATA["email"])
        assert user is not None, "User must exist in DB"
        assert user["password_hash"] != _VALID_REG_DATA["password"], (
            "password_hash must not equal the plaintext password"
        )

    def test_valid_registration_password_hash_verifies(self, client):
        """The stored hash must verify correctly against the original password."""
        client.post("/register", data=_VALID_REG_DATA)
        user = _get_user_by_email(_VALID_REG_DATA["email"])
        assert user is not None, "User must exist in DB"
        assert check_password_hash(user["password_hash"], _VALID_REG_DATA["password"]), (
            "check_password_hash must return True for the submitted password"
        )

    def test_valid_registration_follow_redirect_shows_login_page(self, client):
        """Following the redirect after registration must land on the login page."""
        response = client.post(
            "/register", data=_VALID_REG_DATA, follow_redirects=True
        )
        assert response.status_code == 200, (
            "Following the registration redirect must yield 200 on the login page"
        )
        body = response.data.decode()
        assert "login" in body.lower(), (
            "After registration, the redirected page must contain login-related content"
        )

    def test_valid_registration_shows_success_flash_message(self, client):
        """A success flash message must appear after valid registration and redirect."""
        response = client.post(
            "/register", data=_VALID_REG_DATA, follow_redirects=True
        )
        body = response.data.decode()
        assert any(
            phrase in body.lower()
            for phrase in ["account", "created", "success", "sign in"]
        ), "A success flash message must be shown after successful registration"


# ===========================================================================
# POST /register — Validation Errors
# ===========================================================================


class TestPostRegisterValidationMissingFields:
    """Each required field, when absent, must cause a 200 re-render with an error."""

    @pytest.mark.parametrize(
        "missing_field",
        ["name", "email", "password", "confirm_password"],
    )
    def test_missing_field_returns_200(self, client, missing_field):
        """Omitting any required field must re-render the form (200), not redirect."""
        data = dict(_VALID_REG_DATA)
        data[missing_field] = ""
        response = client.post("/register", data=data)
        assert response.status_code == 200, (
            f"Missing '{missing_field}' should re-render the form with 200, not redirect"
        )

    @pytest.mark.parametrize(
        "missing_field",
        ["name", "email", "password", "confirm_password"],
    )
    def test_missing_field_shows_error_message(self, client, missing_field):
        """Omitting any required field must display a validation error message."""
        data = dict(_VALID_REG_DATA)
        data[missing_field] = ""
        response = client.post("/register", data=data)
        body = response.data.decode()
        assert any(
            phrase in body.lower()
            for phrase in ["required", "all fields", "error", "empty", "must"]
        ), (
            f"Missing '{missing_field}' must render an error message in the response"
        )

    @pytest.mark.parametrize(
        "missing_field",
        ["name", "email", "password", "confirm_password"],
    )
    def test_missing_field_does_not_insert_user(self, client, missing_field):
        """Omitting any required field must not create a row in the users table."""
        data = dict(_VALID_REG_DATA)
        data[missing_field] = ""
        client.post("/register", data=data)
        assert _count_users() == 0, (
            f"No user must be inserted when '{missing_field}' is missing"
        )


class TestPostRegisterValidationAllEmpty:
    def test_all_empty_fields_returns_200(self, client):
        """Submitting all empty fields must return 200 (re-render, not redirect)."""
        response = client.post(
            "/register",
            data={"name": "", "email": "", "password": "", "confirm_password": ""},
        )
        assert response.status_code == 200, (
            "All-empty submission must re-render the form with 200"
        )

    def test_all_empty_fields_does_not_insert_user(self, client):
        """Submitting all empty fields must not insert any row into the DB."""
        client.post(
            "/register",
            data={"name": "", "email": "", "password": "", "confirm_password": ""},
        )
        assert _count_users() == 0, (
            "No user must be inserted when all fields are empty"
        )


class TestPostRegisterValidationWhitespace:
    def test_whitespace_only_name_returns_200(self, client):
        """A name of only whitespace must be stripped to empty → re-render form (200)."""
        data = dict(_VALID_REG_DATA)
        data["name"] = "   "
        response = client.post("/register", data=data)
        assert response.status_code == 200, (
            "Whitespace-only name must be treated as empty and re-render the form"
        )

    def test_whitespace_only_name_does_not_insert_user(self, client):
        """A name of only whitespace must not create a DB row."""
        data = dict(_VALID_REG_DATA)
        data["name"] = "   "
        client.post("/register", data=data)
        assert _count_users() == 0, (
            "No user must be inserted when name is whitespace-only"
        )

    def test_whitespace_only_email_returns_200(self, client):
        """An email of only whitespace must be stripped to empty → re-render form (200)."""
        data = dict(_VALID_REG_DATA)
        data["email"] = "   "
        response = client.post("/register", data=data)
        assert response.status_code == 200, (
            "Whitespace-only email must be treated as empty and re-render the form"
        )

    def test_whitespace_only_email_does_not_insert_user(self, client):
        """An email of only whitespace must not create a DB row."""
        data = dict(_VALID_REG_DATA)
        data["email"] = "   "
        client.post("/register", data=data)
        assert _count_users() == 0, (
            "No user must be inserted when email is whitespace-only"
        )


class TestPostRegisterValidationPasswordMismatch:
    def test_passwords_mismatch_returns_200(self, client):
        """Mismatched passwords must re-render the form (200), not redirect."""
        data = dict(_VALID_REG_DATA)
        data["confirm_password"] = "TotallyDifferent!"
        response = client.post("/register", data=data)
        assert response.status_code == 200, (
            "Mismatched passwords must re-render the form with 200"
        )

    def test_passwords_mismatch_shows_error_message(self, client):
        """Mismatched passwords must display a 'passwords do not match' error."""
        data = dict(_VALID_REG_DATA)
        data["confirm_password"] = "TotallyDifferent!"
        response = client.post("/register", data=data)
        body = response.data.decode()
        assert any(
            phrase in body.lower()
            for phrase in ["do not match", "don't match", "mismatch", "password", "match"]
        ), (
            "Mismatched passwords must render an error message indicating a mismatch"
        )

    def test_passwords_mismatch_does_not_insert_user(self, client):
        """Mismatched passwords must not create any DB row."""
        data = dict(_VALID_REG_DATA)
        data["confirm_password"] = "TotallyDifferent!"
        client.post("/register", data=data)
        assert _count_users() == 0, (
            "No user must be inserted when passwords do not match"
        )


class TestPostRegisterValidationDuplicateEmail:
    def test_duplicate_email_returns_200(self, client):
        """Re-registering with a taken email must re-render the form (200)."""
        client.post("/register", data=_VALID_REG_DATA)
        data = dict(_VALID_REG_DATA)
        data["name"] = "Bob Jones"  # different name, same email
        response = client.post("/register", data=data)
        assert response.status_code == 200, (
            "Duplicate email must re-render the form with 200, not redirect"
        )

    def test_duplicate_email_shows_already_registered_message(self, client):
        """Re-registering with a taken email must show an 'already registered' error."""
        client.post("/register", data=_VALID_REG_DATA)
        data = dict(_VALID_REG_DATA)
        data["name"] = "Bob Jones"
        response = client.post("/register", data=data)
        body = response.data.decode()
        assert "already registered" in body.lower(), (
            "Duplicate email must display an 'Email already registered' error message"
        )

    def test_duplicate_email_does_not_create_second_user(self, client):
        """Re-registering with a taken email must not insert a second DB row."""
        client.post("/register", data=_VALID_REG_DATA)
        data = dict(_VALID_REG_DATA)
        data["name"] = "Bob Jones"
        client.post("/register", data=data)
        assert _count_users() == 1, (
            "Only 1 user must exist after a duplicate-email registration attempt"
        )


# ===========================================================================
# Edge Cases
# ===========================================================================


class TestRegistrationEdgeCases:
    def test_sql_injection_in_name_handled_safely(self, client):
        """SQL injection in the name field must not cause a 500 or corrupt the DB."""
        data = dict(_VALID_REG_DATA)
        data["name"] = "'; DROP TABLE users; --"
        response = client.post("/register", data=data)
        assert response.status_code in (200, 302), (
            "SQL injection in name must not cause a server error"
        )
        conn = db_module.get_db()
        try:
            conn.execute("SELECT COUNT(*) FROM users").fetchone()
        except Exception as exc:
            pytest.fail(f"users table is inaccessible after injection attempt: {exc}")
        finally:
            conn.close()

    def test_sql_injection_in_email_handled_safely(self, client):
        """SQL injection in the email field must not cause a 500 or corrupt the DB."""
        data = dict(_VALID_REG_DATA)
        data["email"] = "'; DROP TABLE users; --"
        response = client.post("/register", data=data)
        assert response.status_code in (200, 302), (
            "SQL injection in email must not cause a server error"
        )
        conn = db_module.get_db()
        try:
            conn.execute("SELECT COUNT(*) FROM users").fetchone()
        except Exception as exc:
            pytest.fail(f"users table is inaccessible after injection attempt: {exc}")
        finally:
            conn.close()

    def test_very_long_name_does_not_cause_server_error(self, client):
        """A very long name must not cause a 500 error."""
        data = dict(_VALID_REG_DATA)
        data["name"] = "A" * 1000
        response = client.post("/register", data=data)
        assert response.status_code in (200, 302), (
            "A very long name must not result in a 500 server error"
        )

    def test_repeated_valid_registration_same_email_creates_only_one_user(self, client):
        """Two identical valid POSTs for the same email must yield only 1 user in DB."""
        client.post("/register", data=_VALID_REG_DATA)
        client.post("/register", data=_VALID_REG_DATA)
        assert _count_users() == 1, (
            "Two identical registrations must result in exactly 1 user — no duplicate"
        )


# ===========================================================================
# Unit tests for create_user() in database/db.py
# ===========================================================================


class TestCreateUserUnit:
    """
    Direct unit tests for the create_user() DB helper.

    Each test uses the `app` fixture (not `client`) so that the DB is
    initialised and DB_PATH is patched, but we exercise the helper function
    directly without going through the HTTP layer.
    """

    def test_create_user_returns_positive_integer_id(self, app):
        """create_user() must return the new user's id as a positive integer."""
        uid = create_user("Alice", "alice@example.com", "secret")
        assert isinstance(uid, int), (
            f"create_user() must return an int, got {type(uid).__name__}"
        )
        assert uid > 0, "create_user() must return a positive integer id"

    def test_create_user_inserts_exactly_one_row(self, app):
        """create_user() must insert exactly one row into the users table."""
        assert _count_users() == 0, "DB must start empty for this test"
        create_user("Alice", "alice@example.com", "secret")
        assert _count_users() == 1, "create_user() must insert exactly one user row"

    def test_create_user_stores_correct_name(self, app):
        """create_user() must persist the provided name."""
        create_user("Alice Smith", "alice@example.com", "secret")
        user = _get_user_by_email("alice@example.com")
        assert user is not None, "User must exist in DB after create_user()"
        assert user["name"] == "Alice Smith", (
            f"Expected name 'Alice Smith', got '{user['name']}'"
        )

    def test_create_user_stores_correct_email(self, app):
        """create_user() must persist the provided email."""
        create_user("Alice", "alice@example.com", "secret")
        user = _get_user_by_email("alice@example.com")
        assert user is not None, "User must exist in DB after create_user()"
        assert user["email"] == "alice@example.com", (
            f"Expected email 'alice@example.com', got '{user['email']}'"
        )

    def test_create_user_does_not_store_plaintext_password(self, app):
        """create_user() must never store the password as plaintext in password_hash."""
        create_user("Alice", "alice@example.com", "plainpassword")
        user = _get_user_by_email("alice@example.com")
        assert user is not None, "User must exist in DB"
        assert user["password_hash"] != "plainpassword", (
            "password_hash must not be the plaintext password string"
        )

    def test_create_user_password_hash_verifies_against_original(self, app):
        """The hash stored by create_user() must verify against the original password."""
        password = "mySecurePass123"
        create_user("Alice", "alice@example.com", password)
        user = _get_user_by_email("alice@example.com")
        assert user is not None, "User must exist in DB"
        assert check_password_hash(user["password_hash"], password), (
            "check_password_hash(stored_hash, original_password) must return True"
        )

    def test_create_user_raises_integrity_error_on_duplicate_email(self, app):
        """create_user() must raise sqlite3.IntegrityError for a duplicate email."""
        create_user("Alice", "alice@example.com", "pass1")
        with pytest.raises(sqlite3.IntegrityError):
            create_user("Bob", "alice@example.com", "pass2")

    def test_create_user_two_different_users_get_unique_ids(self, app):
        """Two distinct create_user() calls must produce different ids."""
        id1 = create_user("Alice", "alice@example.com", "pass1")
        id2 = create_user("Bob", "bob@example.com", "pass2")
        assert id1 != id2, "Two different users must have different ids"

    def test_create_user_same_name_different_email_both_inserted(self, app):
        """Two users with the same name but different emails must both be created."""
        id1 = create_user("John Doe", "john1@example.com", "pass1")
        id2 = create_user("John Doe", "john2@example.com", "pass2")
        assert _count_users() == 2, (
            "Two users sharing a name but with different emails must both be inserted"
        )
        assert id1 != id2, "They must receive different autoincrement ids"

    def test_create_user_returned_id_matches_db_row(self, app):
        """The id returned by create_user() must correspond to the actual DB row."""
        uid = create_user("Alice", "alice@example.com", "secret")
        conn = db_module.get_db()
        row = conn.execute(
            "SELECT id FROM users WHERE id = ?", (uid,)
        ).fetchone()
        conn.close()
        assert row is not None, (
            f"No row found in users with id={uid} returned by create_user()"
        )
        assert row["id"] == uid, (
            f"DB row id {row['id']} does not match value returned by create_user() ({uid})"
        )
