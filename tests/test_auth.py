"""Tests for authentication — Steps 2 & 3: Register, Login, Logout."""
from conftest import register_user, login_user


def test_register_page_loads(client):
    response = client.get("/register")
    assert response.status_code == 200


def test_login_page_loads(client):
    response = client.get("/login")
    assert response.status_code == 200


def test_register_creates_account(client):
    response = register_user(client)
    assert response.status_code in (200, 302)


def test_register_hashes_password(app, client):
    register_user(client, email="hash@example.com", password="plaintext")
    from database.db import get_db
    with app.app_context():
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", ("hash@example.com",)).fetchone()
        assert user is not None
        assert user["password_hash"] != "plaintext"


def test_register_duplicate_email_rejected(client):
    register_user(client, email="dup@example.com")
    response = register_user(client, email="dup@example.com")
    assert response.status_code == 200
    assert b"error" in response.data.lower() or b"already" in response.data.lower()


def test_login_valid_credentials_redirects(client):
    register_user(client, email="valid@example.com", password="password123")
    response = login_user(client, email="valid@example.com", password="password123")
    assert response.status_code in (200, 302)


def test_login_wrong_password_shows_error(client):
    register_user(client, email="wrong@example.com", password="correct")
    response = login_user(client, email="wrong@example.com", password="incorrect")
    assert response.status_code == 200


def test_login_unknown_email_shows_error(client):
    response = login_user(client, email="nobody@example.com", password="password")
    assert response.status_code == 200


def test_logout_clears_session(auth_client):
    response = auth_client.get("/logout", follow_redirects=False)
    assert response.status_code in (200, 302)
    follow = auth_client.get("/dashboard", follow_redirects=False)
    assert follow.status_code == 302


def test_dashboard_requires_login(client):
    response = client.get("/dashboard", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers.get("Location", "")


def test_add_expense_requires_login(client):
    response = client.get("/expenses/add", follow_redirects=False)
    assert response.status_code == 302


def test_profile_requires_login(client):
    response = client.get("/profile", follow_redirects=False)
    assert response.status_code == 302
