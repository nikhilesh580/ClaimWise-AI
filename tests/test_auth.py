import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from app import create_app
from app.extensions import db
from app.models.user import User
from app.models.claim import Claim


@pytest.fixture()
def app():
    application = create_app()
    application.config["TESTING"] = True
    application.config["WTF_CSRF_ENABLED"] = False

    with application.app_context():
        db.drop_all()
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def create_user():
    user = User(
        name="Test User",
        email="test@example.com",
        role="USER"
    )
    user.set_password("TestPassword123!")
    db.session.add(user)
    db.session.commit()
    return user


def test_public_pages(client):
    for path in ["/", "/auth/login", "/auth/register", "/admin/login", "/health"]:
        response = client.get(path)
        assert response.status_code == 200


def test_user_registration(client, app):
    response = client.post("/auth/register", data={
        "name": "New Test User",
        "email": "newuser@example.com",
        "password": "StrongPass123!",
        "confirm_password": "StrongPass123!"
    })

    assert response.status_code == 302

    with app.app_context():
        user = User.query.filter_by(email="newuser@example.com").first()
        assert user is not None
        assert user.role == "USER"
        assert user.check_password("StrongPass123!")


def test_registration_rejects_password_mismatch(client, app):
    response = client.post("/auth/register", data={
        "name": "Mismatch User",
        "email": "mismatch@example.com",
        "password": "StrongPass123!",
        "confirm_password": "DifferentPass123!"
    })

    assert response.status_code == 200

    with app.app_context():
        assert User.query.filter_by(email="mismatch@example.com").first() is None


def test_user_login(client, app):
    with app.app_context():
        create_user()

    response = client.post("/auth/login", data={
        "email": "test@example.com",
        "password": "TestPassword123!"
    })

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")


def test_invalid_login(client, app):
    with app.app_context():
        create_user()

    response = client.post("/auth/login", data={
        "email": "test@example.com",
        "password": "WrongPassword123!"
    })

    assert response.status_code == 200


def test_claim_pages_require_login(client):
    for path in ["/dashboard", "/claims", "/claims/new"]:
        response = client.get(path)
        assert response.status_code == 302


def test_claim_reference_generation():
    first = Claim.generate_reference()
    second = Claim.generate_reference()

    assert first.startswith("CW-")
    assert len(first) == 15
    assert first != second
