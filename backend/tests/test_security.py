"""Secrets at rest and session invalidation after password changes."""

from pathlib import Path
import ssl
import subprocess
import sys
from typing import Any, ClassVar, Self

from fastapi.testclient import TestClient
import pyotp
import pytest
from sqlalchemy.orm import Session

from app import cli
from app.core import security
from app.core.config import get_settings
from app.core.crypto import SecretDecryptionError, decrypt_secret, encrypt_secret, is_encrypted
from app.core.security import create_jwt_token
from app.models.setting import SystemSetting
from app.models.user import User
from app.services import email as email_service

PASSWORD = "AdminPass123!"
NEW_PASSWORD = "NovaSenha456!"
SMTP_PASSWORD = "senha-smtp-de-teste"
SMTP_PAYLOAD = {
    "host": "smtp.example.com",
    "port": 587,
    "username": "envio",
    "password": SMTP_PASSWORD,
    "from_email": "noreply@example.com",
    "use_tls": True,
}


class FakeSMTP:
    logins: ClassVar[list[tuple[str, str]]] = []
    messages: ClassVar[list[Any]] = []

    def __init__(self, *_: Any, **__: Any) -> None:
        pass

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def starttls(self, *, context: ssl.SSLContext) -> None:
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname

    def login(self, username: str, password: str) -> None:
        self.logins.append((username, password))

    def send_message(self, message: Any) -> None:
        self.messages.append(message)


@pytest.fixture()
def smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSMTP]:
    monkeypatch.setattr(FakeSMTP, "logins", [])
    monkeypatch.setattr(FakeSMTP, "messages", [])
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)
    return FakeSMTP


@pytest.fixture()
def change_secret_key(monkeypatch: pytest.MonkeyPatch):
    def _change() -> None:
        monkeypatch.setattr(get_settings(), "secret_key", "another-secret-key-at-least-32-bytes-long")

    return _change


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login(client: TestClient, email: str, password: str) -> dict[str, Any]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    client.cookies.clear()
    return resp.json()


def me_status(client: TestClient, headers: dict[str, str]) -> int:
    return client.get("/api/auth/me", headers=headers).status_code


def enable_2fa(client: TestClient, headers: dict[str, str]) -> str:
    secret = client.post("/api/auth/2fa/setup", headers=headers).json()["secret"]
    resp = client.post(
        "/api/auth/2fa/enable", headers=headers, json={"code": pyotp.TOTP(secret).now()}
    )
    assert resp.status_code == 200, resp.text
    return secret


# --- Secrets at rest -------------------------------------------------------------------


def test_secret_round_trip_legacy_and_wrong_key(change_secret_key) -> None:
    stored = encrypt_secret("segredo")
    assert is_encrypted(stored)
    assert "segredo" not in stored
    assert decrypt_secret(stored) == "segredo"
    assert decrypt_secret("LEGADO") == "LEGADO"

    change_secret_key()
    with pytest.raises(SecretDecryptionError, match="SECRET_KEY"):
        decrypt_secret(stored)


def test_totp_secret_is_encrypted_and_never_returned(
    client: TestClient, db_session: Session, admin_user: User, admin_headers: dict[str, str]
) -> None:
    secret = enable_2fa(client, admin_headers)
    db_session.refresh(admin_user)
    assert is_encrypted(admin_user.totp_secret)
    assert secret not in admin_user.totp_secret

    challenge = login(client, admin_user.email, PASSWORD)
    assert challenge["requires_2fa"] is True
    assert challenge["access_token"] is None
    verified = client.post(
        "/api/auth/verify-2fa",
        json={"temp_token": challenge["temp_token"], "code": pyotp.TOTP(secret).now()},
    )
    assert verified.status_code == 200
    headers = bearer(verified.json()["access_token"])

    for resp in (
        verified,
        client.get("/api/auth/me", headers=headers),
        client.get("/api/users", headers=headers),
    ):
        assert resp.status_code == 200
        assert secret not in resp.text
        assert admin_user.totp_secret not in resp.text
        assert "totp_secret" not in resp.text


def test_legacy_plain_totp_secret_still_works(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    secret = pyotp.random_base32()
    admin_user.totp_secret = secret
    admin_user.totp_enabled = True
    db_session.commit()

    challenge = login(client, admin_user.email, PASSWORD)
    verified = client.post(
        "/api/auth/verify-2fa",
        json={"temp_token": challenge["temp_token"], "code": pyotp.TOTP(secret).now()},
    )
    assert verified.status_code == 200


def test_unreadable_totp_secret_blocks_login_with_clear_error(
    client: TestClient, admin_user: User, admin_headers: dict[str, str], change_secret_key
) -> None:
    secret = enable_2fa(client, admin_headers)
    change_secret_key()

    challenge = login(client, admin_user.email, PASSWORD)
    assert challenge["requires_2fa"] is True
    resp = client.post(
        "/api/auth/verify-2fa",
        json={"temp_token": challenge["temp_token"], "code": pyotp.TOTP(secret).now()},
    )
    assert resp.status_code == 503
    assert "2FA" in resp.json()["detail"]


def test_smtp_password_is_encrypted_used_and_never_returned(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], smtp: type[FakeSMTP]
) -> None:
    saved = client.put("/api/settings/smtp", headers=admin_headers, json=SMTP_PAYLOAD)
    row = db_session.get(SystemSetting, "smtp_config")
    stored = row.value["password"]
    assert is_encrypted(stored)
    assert SMTP_PASSWORD not in str(row.value)

    # Saving with a blank password keeps the current one
    kept = client.put(
        "/api/settings/smtp", headers=admin_headers, json={**SMTP_PAYLOAD, "password": ""}
    )
    loaded = client.get("/api/settings/smtp", headers=admin_headers)
    for resp in (saved, kept, loaded):
        assert resp.status_code == 200
        assert resp.json()["has_password"] is True
        assert "password" not in resp.json()
        assert SMTP_PASSWORD not in resp.text
        assert stored not in resp.text

    email_service.send_email(db_session, "destino@example.com", "Assunto", "Corpo")
    assert smtp.logins == [("envio", SMTP_PASSWORD)]


def test_legacy_plain_smtp_password_is_used_and_encrypted_on_save(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], smtp: type[FakeSMTP]
) -> None:
    db_session.add(SystemSetting(key="smtp_config", value=dict(SMTP_PAYLOAD)))
    db_session.commit()
    email_service.send_email(db_session, "destino@example.com", "Assunto", "Corpo")
    assert smtp.logins == [("envio", SMTP_PASSWORD)]

    client.put("/api/settings/smtp", headers=admin_headers, json={**SMTP_PAYLOAD, "password": None})
    stored = db_session.get(SystemSetting, "smtp_config").value["password"]
    assert is_encrypted(stored)
    assert decrypt_secret(stored) == SMTP_PASSWORD


def test_env_smtp_password_is_used_but_not_copied_to_the_database(
    client: TestClient,
    db_session: Session,
    admin_headers: dict[str, str],
    smtp: type[FakeSMTP],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "smtp_password", "senha-do-env")
    resp = client.put(
        "/api/settings/smtp", headers=admin_headers, json={**SMTP_PAYLOAD, "password": ""}
    )
    assert resp.json()["has_password"] is True
    assert "password" not in db_session.get(SystemSetting, "smtp_config").value
    email_service.send_email(db_session, "destino@example.com", "Assunto", "Corpo")
    assert smtp.logins == [("envio", "senha-do-env")]


def test_unreadable_smtp_password_reports_error_and_can_be_replaced(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    admin_headers: dict[str, str],
    smtp: type[FakeSMTP],
    change_secret_key,
) -> None:
    client.put("/api/settings/smtp", headers=admin_headers, json=SMTP_PAYLOAD)
    change_secret_key()
    headers = bearer(login(client, admin_user.email, PASSWORD)["access_token"])

    assert client.get("/api/settings/smtp", headers=headers).status_code == 200
    with pytest.raises(SecretDecryptionError):
        email_service.send_email(db_session, "destino@example.com", "Assunto", "Corpo")
    assert smtp.logins == []

    client.put("/api/settings/smtp", headers=headers, json=SMTP_PAYLOAD)
    email_service.send_email(db_session, "destino@example.com", "Assunto", "Corpo")
    assert smtp.logins == [("envio", SMTP_PASSWORD)]


# --- Session invalidation --------------------------------------------------------------


def test_change_password_ends_other_sessions_and_renews_current(
    client: TestClient, admin_user: User, admin_headers: dict[str, str]
) -> None:
    other = bearer(login(client, admin_user.email, PASSWORD)["access_token"])
    assert me_status(client, other) == 200

    resp = client.post(
        "/api/auth/change-password",
        headers=admin_headers,
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert resp.status_code == 200
    # The renewed cookie alone keeps the current browser signed in
    assert client.get("/api/auth/me").status_code == 200
    client.cookies.clear()

    assert me_status(client, admin_headers) == 401
    assert me_status(client, other) == 401
    assert me_status(client, bearer(login(client, admin_user.email, NEW_PASSWORD)["access_token"])) == 200


def test_failed_change_password_keeps_sessions(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    resp = client.post(
        "/api/auth/change-password",
        headers=admin_headers,
        json={"current_password": "errada", "new_password": NEW_PASSWORD},
    )
    assert resp.status_code == 400
    assert me_status(client, admin_headers) == 200


def test_public_reset_password_ends_sessions(
    client: TestClient,
    admin_user: User,
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    links: list[str] = []
    monkeypatch.setattr(
        "app.api.routes.auth.send_password_reset_email", lambda _db, _to, link: links.append(link)
    )
    client.post("/api/auth/forgot-password", json={"email": admin_user.email})
    resp = client.post(
        "/api/auth/reset-password",
        json={"token": links[0].split("token=")[1], "new_password": NEW_PASSWORD},
    )
    assert resp.status_code == 200
    client.cookies.clear()
    assert me_status(client, admin_headers) == 401
    assert me_status(client, bearer(login(client, admin_user.email, NEW_PASSWORD)["access_token"])) == 200


def test_admin_reset_ends_only_the_target_sessions(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    created = client.post(
        "/api/users",
        headers=admin_headers,
        json={"email": "ana@example.com", "full_name": "Ana Teste", "password": PASSWORD, "role": "user"},
    )
    assert created.status_code == 201, created.text
    target = bearer(login(client, "ana@example.com", PASSWORD)["access_token"])

    resp = client.post(
        f"/api/users/{created.json()['id']}/reset-password",
        headers=admin_headers,
        json={"new_password": NEW_PASSWORD},
    )
    assert resp.status_code == 200
    assert "set-cookie" not in resp.headers
    assert me_status(client, target) == 401
    assert me_status(client, admin_headers) == 200
    assert me_status(client, bearer(login(client, "ana@example.com", NEW_PASSWORD)["access_token"])) == 200


def test_admin_resetting_own_password_keeps_only_current_session(
    client: TestClient, admin_user: User, admin_headers: dict[str, str]
) -> None:
    resp = client.post(
        f"/api/users/{admin_user.id}/reset-password",
        headers=admin_headers,
        json={"new_password": NEW_PASSWORD},
    )
    assert resp.status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    client.cookies.clear()
    assert me_status(client, admin_headers) == 401


def test_cli_reset_password_ends_sessions(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "SessionLocal", lambda: db_session)
    email, user_id = admin_user.email, admin_user.id
    client.cookies.clear()
    assert cli.reset_password(email, NEW_PASSWORD) == 0
    assert db_session.get(User, user_id).token_version == 1
    assert me_status(client, admin_headers) == 401
    assert me_status(client, bearer(login(client, email, NEW_PASSWORD)["access_token"])) == 200


def test_token_without_version_is_rejected(client: TestClient, admin_user: User) -> None:
    token, _, _ = create_jwt_token(subject=admin_user.id, purpose="access", extra={"role": "admin"})
    assert me_status(client, bearer(token)) == 401


def test_temp_token_is_not_a_session_and_expires_on_password_change(
    client: TestClient, admin_user: User, admin_headers: dict[str, str]
) -> None:
    secret = enable_2fa(client, admin_headers)
    temp_token = login(client, admin_user.email, PASSWORD)["temp_token"]
    assert me_status(client, bearer(temp_token)) == 401

    client.post(
        "/api/auth/change-password",
        headers=admin_headers,
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    client.cookies.clear()
    resp = client.post(
        "/api/auth/verify-2fa", json={"temp_token": temp_token, "code": pyotp.TOTP(secret).now()}
    )
    assert resp.status_code == 401


def test_passwords_keep_the_strong_cost_outside_the_tests() -> None:
    """A new process does not have the cheap hashes of conftest.py: it runs the code as in production."""
    assert security.hash_password(PASSWORD).startswith("$2b$04$")
    code = "from app.core import security as s; print(s.hash_password('x')[:7], s._DUMMY_HASH[:7])"
    backend = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=backend, capture_output=True, text=True, check=True, timeout=30
    )
    assert result.stdout.split() == ["$2b$12$", "$2b$12$"]
