"""Attempt limits, cross-site protection, safe settings, exports, and the audit log."""

import logging
from typing import Any

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pyotp
import pytest
from sqlalchemy.orm import Session

from app.core import rate_limit
from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.main import create_app
from app.models.user import User

PASSWORD = "AdminPass123!"
NEW_PASSWORD = "NovaSenha456!"


def try_login(client: TestClient, email: str, password: str, ip: str = "203.0.113.1") -> int:
    resp = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers={"X-Forwarded-For": ip},
    )
    client.cookies.clear()
    return resp.status_code


@pytest.fixture()
def reset_links(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    links: list[str] = []
    monkeypatch.setattr(
        "app.api.routes.auth.send_password_reset_email", lambda _db, _to, link: links.append(link)
    )
    return links


# --- Attempt limits --------------------------------------------------------------------


def test_login_is_blocked_after_repeated_failures(client: TestClient, admin_user: User) -> None:
    for _ in range(rate_limit.LOGIN_IP_ACCOUNT.max_hits):
        assert try_login(client, admin_user.email, "errada") == 401
    assert try_login(client, admin_user.email, PASSWORD) == 429
    # The owner, at another address, is not locked out
    assert try_login(client, admin_user.email, PASSWORD, ip="203.0.113.2") == 200


def test_forged_forwarded_for_does_not_evade_the_limit(client: TestClient, admin_user: User) -> None:
    for i in range(rate_limit.LOGIN_IP_ACCOUNT.max_hits):
        assert try_login(client, admin_user.email, "errada", ip=f"10.0.0.{i}, 203.0.113.1") == 401
    assert try_login(client, admin_user.email, PASSWORD, ip="10.0.0.99, 203.0.113.1") == 429


def test_password_spraying_is_blocked_by_address(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "app.api.routes.auth.LOGIN_IP", rate_limit.Limit("login-ip-test", 3, 900)
    )
    for i in range(3):
        assert try_login(client, f"pessoa{i}@example.com", "errada") == 401
    assert try_login(client, "outra@example.com", "errada") == 429


def test_successful_login_clears_the_failures(client: TestClient, admin_user: User) -> None:
    for _ in range(2):
        for _ in range(rate_limit.LOGIN_IP_ACCOUNT.max_hits - 1):
            assert try_login(client, admin_user.email, "errada") == 401
        assert try_login(client, admin_user.email, PASSWORD) == 200


def start_2fa(client: TestClient, email: str) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    return resp.json()["temp_token"]


def test_2fa_code_works_once_and_guesses_are_limited(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    secret = pyotp.random_base32()
    admin_user.totp_secret = secret
    admin_user.totp_enabled = True
    db_session.commit()
    token = start_2fa(client, admin_user.email)

    def verify(code: str) -> int:
        return client.post(
            "/api/auth/verify-2fa", json={"temp_token": token, "code": code}
        ).status_code

    code = pyotp.TOTP(secret).now()
    assert verify(code) == 200
    assert verify(code) == 401
    wrong = str((int(code) + 1) % 1_000_000).zfill(6)
    for _ in range(rate_limit.TWO_FACTOR.max_hits - 1):
        assert verify(wrong) == 401
    assert verify(wrong) == 429


def test_password_confirmation_is_limited(client: TestClient, admin_headers: dict[str, str]) -> None:
    def change(current: str) -> int:
        return client.post(
            "/api/auth/change-password",
            headers=admin_headers,
            json={"current_password": current, "new_password": NEW_PASSWORD},
        ).status_code

    for _ in range(rate_limit.PASSWORD_CONFIRM.max_hits):
        assert change("errada") == 400
    assert change(PASSWORD) == 429


def test_forgot_password_answers_alike_and_limits_messages(
    client: TestClient, admin_user: User, reset_links: list[str]
) -> None:
    answers = [
        client.post("/api/auth/forgot-password", json={"email": email})
        for email in ["ninguem@example.com"] + [admin_user.email] * 5
    ]
    assert {(r.status_code, r.text) for r in answers} == {(200, answers[0].text)}
    assert len(reset_links) == rate_limit.FORGOT_ACCOUNT.max_hits


# --- Reset links -----------------------------------------------------------------------


def test_password_change_voids_every_reset_link(
    client: TestClient, admin_user: User, reset_links: list[str]
) -> None:
    for _ in range(2):
        client.post("/api/auth/forgot-password", json={"email": admin_user.email})
    first, second = (link.split("token=")[1] for link in reset_links)

    def reset(token: str) -> int:
        return client.post(
            "/api/auth/reset-password", json={"token": token, "new_password": NEW_PASSWORD}
        ).status_code

    assert reset(second) == 200
    assert reset(second) == 400
    assert reset(first) == 400


# --- Cross-site requests ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "null"}, 403),
        ({"Sec-Fetch-Site": "cross-site"}, 403),
        ({"Origin": "http://testserver"}, 201),
        ({"Origin": "https://localhost"}, 201),
        ({}, 201),
    ],
)
def test_state_changes_require_a_trusted_origin(
    client: TestClient, admin_headers: dict[str, str], headers: dict[str, str], expected: int
) -> None:
    # The session comes from the cookie set by the admin_headers login
    resp = client.post("/api/projects", json={"name": "Obra"}, headers=headers)
    assert resp.status_code == expected


def test_cors_only_answers_configured_origins(client: TestClient) -> None:
    evil = client.get("/api/auth/config", headers={"Origin": "https://evil.example"})
    allowed = client.get("/api/auth/config", headers={"Origin": "https://localhost"})
    assert "access-control-allow-origin" not in evil.headers
    assert allowed.headers["access-control-allow-origin"] == "https://localhost"


# --- Settings --------------------------------------------------------------------------


@pytest.mark.parametrize("secret", ["", "curta", "change-me-to-a-64-char-random-secret-key"])
def test_production_refuses_weak_secret_key(secret: str) -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(ENVIRONMENT="production", SECRET_KEY=secret)
    Settings(ENVIRONMENT="development", SECRET_KEY=secret)


def test_wildcard_cors_is_refused() -> None:
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        Settings(CORS_ORIGINS="https://localhost,*")


def test_session_cookie_is_secure_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("COOKIE_SECURE")
    assert Settings().cookie_secure is True


def test_api_docs_are_closed_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    paths = ("/api/docs", "/api/redoc", "/api/openapi.json")
    with TestClient(create_app()) as production:
        assert [production.get(p).status_code for p in paths] == [404, 404, 404]
    monkeypatch.setattr(get_settings(), "environment", "development")
    with TestClient(create_app()) as development:
        assert [development.get(p).status_code for p in paths] == [200, 200, 200]


# --- Input, output, and access ---------------------------------------------------------


@pytest.mark.parametrize("payload", [{"name": None}, {"name": "   "}, {"usage_type": None}])
def test_required_fields_cannot_be_cleared(
    client: TestClient, admin_headers: dict[str, str], payload: dict[str, Any]
) -> None:
    project = client.post("/api/projects", json={"name": "Obra"}, headers=admin_headers).json()
    resp = client.put(f"/api/projects/{project['id']}", json=payload, headers=admin_headers)
    assert resp.status_code == 422


def test_csv_does_not_export_formulas(client: TestClient, admin_headers: dict[str, str]) -> None:
    project = client.post(
        "/api/projects",
        headers=admin_headers,
        json={"name": '=HYPERLINK("http://evil.example")', "address": "Rua A - Centro"},
    ).json()
    csv_text = client.get(f"/api/projects/{project['id']}/export/csv", headers=admin_headers).text
    assert "'=HYPERLINK" in csv_text
    assert ";Rua A - Centro" in csv_text


def test_other_users_cannot_reach_projects_or_admin_routes(
    client: TestClient, db_session: Session, admin_headers: dict[str, str]
) -> None:
    project = client.post("/api/projects", json={"name": "Obra"}, headers=admin_headers).json()
    db_session.add(
        User(email="ana@example.com", full_name="Ana", hashed_password=hash_password(PASSWORD))
    )
    db_session.commit()
    login = client.post("/api/auth/login", json={"email": "ana@example.com", "password": PASSWORD})
    ana = {"Authorization": f"Bearer {login.json()['access_token']}"}
    base = f"/api/projects/{project['id']}"
    for path in (base, f"{base}/rooms", f"{base}/export/pdf", "/api/users", "/api/settings/smtp"):
        assert client.get(path, headers=ana).status_code == 403, path
    assert client.delete(base, headers=ana).status_code == 403


def test_audit_log_records_failures_without_personal_data(
    client: TestClient, admin_user: User, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="calcmateriais.audit"):
        try_login(client, admin_user.email, "senha-digitada")
    assert "event=login_failed ip=203.0.113.1" in caplog.text
    assert admin_user.email not in caplog.text
    assert "senha-digitada" not in caplog.text
