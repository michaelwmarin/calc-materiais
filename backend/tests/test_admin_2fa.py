"""Removal of someone else's 2FA by an administrator."""

from fastapi.testclient import TestClient
import pyotp
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit_store import audit_store
from app.core.crypto import encrypt_secret
from app.core.security import hash_password
from app.models.audit_event import AuditEvent
from app.models.user import User

PASSWORD = "ComumPass123!"


@pytest.fixture()
def target(db_session: Session) -> User:
    """Common account with the 2FA active."""
    user = User(
        email="comum@example.com",
        full_name="Pessoa Comum",
        hashed_password=hash_password(PASSWORD),
        role="user",
        totp_secret=encrypt_secret(pyotp.random_base32()),
        totp_enabled=True,
    )
    db_session.add(user)
    db_session.commit()
    return user


def _set_2fa(db: Session, user: User, secret: str | None, enabled: bool) -> None:
    user.totp_secret = encrypt_secret(secret) if secret else None
    user.totp_enabled = enabled
    db.commit()


def _login(client: TestClient) -> dict:
    resp = client.post("/api/auth/login", json={"email": "comum@example.com", "password": PASSWORD})
    assert resp.status_code == 200
    client.cookies.clear()
    return resp.json()


def _verify(client: TestClient, temp_token: str, secret: str) -> int:
    code = pyotp.TOTP(secret).now()
    status = client.post("/api/auth/verify-2fa", json={"temp_token": temp_token, "code": code}).status_code
    client.cookies.clear()
    return status


def _me(client: TestClient, token: str) -> int:
    client.cookies.clear()
    return client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code


def _events(db: Session) -> list[AuditEvent]:
    audit_store.drain()
    return list(db.scalars(select(AuditEvent).where(AuditEvent.event_type == "2fa_disabled_by_admin")))


def _url(user_id: str) -> str:
    return f"/api/users/{user_id}/2fa/disable"


def _assert_untouched(db: Session, user: User, secret: str | None, version: int = 0) -> None:
    db.refresh(user)
    assert (user.totp_enabled, user.totp_secret, user.token_version) == (True, secret, version)
    assert _events(db) == []


def test_requires_a_session(client: TestClient, db_session: Session, target: User) -> None:
    secret = target.totp_secret
    assert client.post(_url(target.id)).status_code == 401
    _assert_untouched(db_session, target, secret)


def test_common_user_is_refused_even_for_the_own_account(
    client: TestClient, db_session: Session, target: User
) -> None:
    _set_2fa(db_session, target, None, False)
    headers = {"Authorization": f"Bearer {_login(client)['access_token']}"}
    _set_2fa(db_session, target, pyotp.random_base32(), True)
    secret = target.totp_secret

    assert client.post(_url(target.id), headers=headers).status_code == 403
    assert client.post(_url("nao-existe"), headers=headers).status_code == 403
    _assert_untouched(db_session, target, secret)


def test_other_sites_are_refused(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], target: User
) -> None:
    secret = target.totp_secret
    resp = client.post(_url(target.id), headers={**admin_headers, "Origin": "https://outro.example"})
    assert resp.status_code == 403
    _assert_untouched(db_session, target, secret)


def test_unknown_user_is_404(client: TestClient, db_session: Session, admin_headers: dict[str, str]) -> None:
    assert client.post(_url("nao-existe"), headers=admin_headers).status_code == 404
    assert _events(db_session) == []


def test_own_2fa_is_refused(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], admin_user: User
) -> None:
    _set_2fa(db_session, admin_user, pyotp.random_base32(), True)
    secret = admin_user.totp_secret
    resp = client.post(_url(admin_user.id), headers=admin_headers)
    assert resp.status_code == 400
    assert "Minha conta" in resp.json()["detail"]
    _assert_untouched(db_session, admin_user, secret)


@pytest.mark.parametrize("secret", [None, "JBSWY3DPEHPK3PXP"], ids=["never-set-up", "setup-not-finished"])
def test_inactive_2fa_is_409_and_keeps_the_sessions(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], target: User, secret: str | None
) -> None:
    _set_2fa(db_session, target, secret, False)
    saved = target.totp_secret
    token = _login(client)["access_token"]
    assert client.post(_url(target.id), headers=admin_headers).status_code == 409
    db_session.refresh(target)
    assert target.totp_secret == saved
    assert _me(client, token) == 200
    assert _events(db_session) == []


def test_removal_lets_in_with_the_password_and_ends_what_was_open(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], admin_user: User, target: User
) -> None:
    secret = pyotp.random_base32()
    _set_2fa(db_session, target, None, False)
    open_session = _login(client)["access_token"]
    _set_2fa(db_session, target, secret, True)
    encrypted = target.totp_secret
    pending = _login(client)
    assert pending["requires_2fa"] is True
    assert _me(client, open_session) == 200

    resp = client.post(_url(target.id), headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == target.id
    assert resp.json()["totp_enabled"] is False
    assert "secret" not in resp.text
    db_session.refresh(target)
    assert (target.totp_enabled, target.totp_secret, target.token_version) == (False, None, 1)

    # The open session and the login waiting for a code are over
    assert _me(client, open_session) == 401
    assert _verify(client, pending["temp_token"], secret) == 401
    # Only the password from now on, and the administrator stays signed in
    login = _login(client)
    assert login["requires_2fa"] is False
    assert _me(client, login["access_token"]) == 200
    assert client.get("/api/users", headers=admin_headers).status_code == 200

    # A second removal finds nothing to do
    assert client.post(_url(target.id), headers=admin_headers).status_code == 409
    [event] = _events(db_session)
    assert (event.status, event.actor_user_id) == ("success", admin_user.id)
    assert (event.resource_type, event.resource_id) == ("user", target.id)
    assert event.resource_label == "c***@example.com"
    assert event.details is None
    listed = client.get("/api/admin/audit-logs", headers=admin_headers).text
    assert "2fa_disabled_by_admin" in listed
    for private in (secret, encrypted, target.hashed_password):
        assert private not in listed
        assert private not in resp.text


def test_old_login_step_stays_invalid_after_a_new_activation(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], target: User
) -> None:
    pending = _login(client)["temp_token"]
    assert client.post(_url(target.id), headers=admin_headers).status_code == 200

    headers = {"Authorization": f"Bearer {_login(client)['access_token']}"}
    secret = client.post("/api/auth/2fa/setup", headers=headers).json()["secret"]
    code = pyotp.TOTP(secret).now()
    assert client.post("/api/auth/2fa/enable", headers=headers, json={"code": code}).status_code == 200

    assert _verify(client, pending, secret) == 401
    assert _verify(client, _login(client)["temp_token"], secret) == 200


def test_another_admin_can_be_helped(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], target: User
) -> None:
    target.role = "admin"
    db_session.commit()
    assert client.post(_url(target.id), headers=admin_headers).status_code == 200
    db_session.refresh(target)
    assert (target.role, target.is_active, target.totp_enabled) == ("admin", True, False)


def test_own_flow_still_requires_password_and_code(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], admin_user: User
) -> None:
    secret = pyotp.random_base32()
    _set_2fa(db_session, admin_user, secret, True)

    def disable(**body: str) -> int:
        return client.post("/api/auth/2fa/disable", headers=admin_headers, json=body).status_code

    code = pyotp.TOTP(secret).now()
    assert disable() == 422
    assert disable(password="errada", code=code) == 400
    assert disable(password="AdminPass123!", code="abcdef") == 400
    db_session.refresh(admin_user)
    assert admin_user.totp_enabled is True
    assert disable(password="AdminPass123!", code=code) == 200
    assert _events(db_session) == []
