import os

os.environ["MONGO_DB"] = "ecommerce_test"
os.environ["MONGO_URI"] = "mongodb://localhost:27017/ecommerce_test"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-auth-microservice"

import mongomock
import pytest
from fastapi.testclient import TestClient
from mongoengine import connect, disconnect

from app.services.auth.main import app
from app.shared.config import Settings
from app.shared.models.user_model import User
from app.shared.security import decode_access_token


@pytest.fixture()
def client():
    disconnect()
    connect(
        db="ecommerce_test",
        host="mongodb://localhost",
        mongo_client_class=mongomock.MongoClient,
        uuidRepresentation="standard",
    )
    with TestClient(app) as test_client:
        User.drop_collection()
        yield test_client
        User.drop_collection()
    disconnect()


def test_health(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "auth"}


def test_register_creates_new_user_and_login_returns_jwt(client: TestClient):
    register_payload = {
        "username": "alice_dev",
        "email": "Alice@Example.com",
        "name": "Alice Doe",
        "password": "StrongPassword123",
        "country": "India",
        "region": "West",
    }
    reg_res = client.post("/auth/register", json=register_payload)
    assert reg_res.status_code == 201
    reg_body = reg_res.json()
    assert reg_body["success"] is True
    assert reg_body["data"]["user"]["email"] == "alice@example.com"
    assert reg_body["data"]["user"]["username"] == "alice_dev"
    assert reg_body["data"]["user"]["name"] == "Alice Doe"
    assert reg_body["data"]["user"]["country"] == "India"
    assert reg_body["data"]["user"]["region"] == "West"
    assert reg_body["data"]["user"]["last_login_date"] is None
    assert "password_hash" not in reg_body["data"]["user"]

    # Duplicate email or username returns 409
    dup_res = client.post("/auth/register", json=register_payload)
    assert dup_res.status_code == 409
    assert dup_res.json()["success"] is False

    # Login by email updates last_login_date on the user record
    login_res = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123"},
    )
    assert login_res.status_code == 200
    login_body = login_res.json()
    assert login_body["success"] is True
    assert login_body["data"]["token_type"] == "bearer"
    first_login_date = login_body["data"]["user"]["last_login_date"]
    assert first_login_date is not None
    token = login_body["data"]["access_token"]
    assert token

    # Verify last_login_date persisted in MongoDB on the same User document
    stored_user = User.objects(email="alice@example.com").first()
    assert stored_user is not None
    assert stored_user.last_login_date is not None

    # Login by username also updates last_login_date
    login_username_res = client.post(
        "/auth/login",
        json={"username": "alice_dev", "password": "StrongPassword123"},
    )
    assert login_username_res.status_code == 200
    assert login_username_res.json()["data"]["access_token"]
    assert login_username_res.json()["data"]["user"]["last_login_date"] >= first_login_date

    # Verify JWT claims decode cleanly
    claims = decode_access_token(token)
    assert claims["sub"] == str(stored_user.id)
    assert claims["username"] == "alice_dev"
    assert claims["email"] == "alice@example.com"


def test_login_invalid_credentials(client: TestClient):
    client.post(
        "/auth/register",
        json={
            "username": "bob_user",
            "email": "bob@example.com",
            "password": "SecretPassword99",
        },
    )

    bad_pw = client.post(
        "/auth/login",
        json={"email": "bob@example.com", "password": "WrongPassword"},
    )
    assert bad_pw.status_code == 401
    assert bad_pw.json()["success"] is False

    unknown = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "SecretPassword99"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["success"] is False


def test_register_validation_errors(client: TestClient):
    missing = client.post(
        "/auth/register",
        json={"username": "charlie"},
    )
    assert missing.status_code == 400
    assert missing.json()["success"] is False

    short_pw = client.post(
        "/auth/register",
        json={
            "username": "charlie",
            "email": "charlie@example.com",
            "password": "short",
        },
    )
    assert short_pw.status_code == 400
    assert short_pw.json()["success"] is False

    bad_email = client.post(
        "/auth/register",
        json={
            "username": "charlie",
            "email": "not-an-email",
            "password": "ValidPassword123",
        },
    )
    assert bad_email.status_code == 400
    assert bad_email.json()["success"] is False

    missing_login = client.post("/auth/login", json={"password": "ValidPassword123"})
    assert missing_login.status_code == 400
    assert missing_login.json()["success"] is False


def test_inactive_user_cannot_login(client: TestClient):
    client.post(
        "/auth/register",
        json={
            "username": "inactive_user",
            "email": "inactive@example.com",
            "password": "ValidPassword123",
        },
    )
    user = User.objects(email="inactive@example.com").first()
    user.is_active = False
    user.save()

    res = client.post(
        "/auth/login",
        json={"email": "inactive@example.com", "password": "ValidPassword123"},
    )
    assert res.status_code == 403
    assert res.json()["success"] is False


def test_resolved_mongo_uri_encodes_credentials():
    cfg = Settings(
        _env_file=None,
        mongo_uri=None,
        mongo_db="ecommerce",
        mongo_host="localhost",
        mongo_port=27017,
        mongo_user="auth@user",
        mongo_password="p@ss:word/1#2",
        mongo_auth_source="ecommerce",
    )
    assert cfg.resolved_mongo_uri == (
        "mongodb://auth%40user:p%40ss%3Aword%2F1%232@localhost:27017"
        "/ecommerce?authSource=ecommerce"
    )

    explicit = Settings(_env_file=None, mongo_uri="mongodb://custom:27017/mydb")
    assert explicit.resolved_mongo_uri == "mongodb://custom:27017/mydb"
