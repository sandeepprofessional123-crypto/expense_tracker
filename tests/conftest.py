import pytest
from app import app as flask_app
from database.db import init_db


@pytest.fixture
def app():
    flask_app.config.update({
        "TESTING": True,
        "DATABASE": ":memory:",
        "SECRET_KEY": "test-secret",
    })
    with flask_app.app_context():
        init_db()
    yield flask_app


@pytest.fixture
def client(app):
    return app.test_client()


def register_user(client, email="test@example.com", password="password123", name="Test User"):
    return client.post("/register", data={"name": name, "email": email, "password": password})


def login_user(client, email="test@example.com", password="password123"):
    return client.post("/login", data={"email": email, "password": password})


@pytest.fixture
def auth_client(client):
    """Test client with an already-authenticated session."""
    register_user(client)
    login_user(client)
    return client
