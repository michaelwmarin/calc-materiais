"""API tests for public self-registration and its runtime flag."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.user import User

PAYLOAD = {
    "full_name": "  Maria Souza  ",
    "email": "Maria.Souza@Example.com",
    "password": "SenhaForte123!",
    "accepted_terms": True,
}


@pytest.fixture()
def registration_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "allow_public_registration", True)


@pytest.fixture()
def registration_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "allow_public_registration", False)


def _register(client: TestClient, **overrides: str) -> dict[str, str]:
    """Register a user and return bearer headers, dropping the session cookie."""
    res = client.post("/api/auth/register", json={**PAYLOAD, **overrides})
    assert res.status_code == 201, res.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_flag_reads_environment_and_defaults_to_false(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ALLOW_PUBLIC_REGISTRATION", raising=False)
    assert Settings(_env_file=None).allow_public_registration is False
    monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "true")
    assert Settings(_env_file=None).allow_public_registration is True


def test_public_config_when_open(client: TestClient, registration_open: None) -> None:
    res = client.get("/api/auth/config")
    assert res.status_code == 200
    assert res.json()["allow_public_registration"] is True
    assert res.json()["public_calculator_enabled"] is False


def test_public_config_when_closed(client: TestClient, registration_closed: None) -> None:
    assert client.get("/api/auth/config").json()["allow_public_registration"] is False


def test_register_creates_regular_user_and_signs_in(
    client: TestClient, registration_open: None
) -> None:
    res = client.post("/api/auth/register", json=PAYLOAD)
    assert res.status_code == 201
    user = res.json()["user"]
    assert user["email"] == "maria.souza@example.com"
    assert user["full_name"] == "Maria Souza"
    assert user["role"] == "user"
    assert "password" not in res.text

    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=headers).json()["id"] == user["id"]
    login = client.post(
        "/api/auth/login", json={"email": PAYLOAD["email"], "password": PAYLOAD["password"]}
    )
    assert login.status_code == 200


def test_register_ignores_role_and_cannot_use_admin_routes(
    client: TestClient, db_session: Session, registration_open: None
) -> None:
    headers = _register(client, role="admin")
    user = db_session.scalar(select(User).where(User.email == "maria.souza@example.com"))
    assert user is not None and user.role == "user"

    new_user = {
        "email": "outro@example.com",
        "full_name": "Outro",
        "password": "SenhaForte123!",
        "role": "admin",
    }
    assert client.get("/api/users", headers=headers).status_code == 403
    assert client.post("/api/users", headers=headers, json=new_user).status_code == 403
    assert client.post("/api/users", json=new_user).status_code == 401


@pytest.mark.parametrize("payload", [PAYLOAD, {}])
def test_register_blocked_when_disabled(
    client: TestClient, db_session: Session, registration_closed: None, payload: dict
) -> None:
    res = client.post("/api/auth/register", json=payload)
    assert res.status_code == 403
    assert "desativado" in res.json()["detail"]
    assert db_session.scalar(select(func.count(User.id))) == 0


def test_register_duplicate_email_is_case_insensitive(
    client: TestClient, registration_open: None
) -> None:
    _register(client)
    res = client.post(
        "/api/auth/register", json={**PAYLOAD, "email": "MARIA.SOUZA@example.com"}
    )
    assert res.status_code == 409
    assert "Já existe uma conta" in res.json()["detail"]


@pytest.mark.parametrize(
    "overrides",
    [{"password": "curta1!"}, {"email": "invalido"}, {"full_name": "   "}],
)
def test_register_rejects_invalid_fields(
    client: TestClient, registration_open: None, overrides: dict[str, str]
) -> None:
    assert client.post("/api/auth/register", json={**PAYLOAD, **overrides}).status_code == 422


def test_projects_are_isolated_between_registered_users(
    client: TestClient, registration_open: None
) -> None:
    ana = _register(client, email="ana@example.com")
    bia = _register(client, email="bia@example.com")

    created = client.post("/api/templates/reforma-banheiro/clone", headers=ana)
    assert created.status_code == 201
    url = f"/api/projects/{created.json()['id']}"

    assert len(client.get("/api/projects", headers=ana).json()) == 1
    assert client.get("/api/projects", headers=bia).json() == []
    for path in (url, f"{url}/shopping-list", f"{url}/export/csv", f"{url}/export/pdf"):
        assert client.get(path, headers=bia).status_code == 403
    assert client.put(url, headers=bia, json={"name": "Invadida"}).status_code == 403
    assert client.delete(url, headers=bia).status_code == 403
    assert client.get(url, headers=ana).status_code == 200
