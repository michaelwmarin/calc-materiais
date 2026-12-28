"""Login limits: IPv6 networks, the per-account cap, 2FA guesses, and Redis outages."""

import time
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pyotp
import pytest
import redis
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.core.rate_limit import LOGIN_ACCOUNT, TWO_FACTOR, Limit, client_network
from app.core.redis import SessionStore, get_session_store
from app.models.user import User

PASSWORD = "AdminPass123!"
NEW_PASSWORD = "NovaSenha456!"
CAP = 3


def login(client: TestClient, email: str, password: str = "errada", ip: str = "203.0.113.1"):
    resp = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers={"X-Forwarded-For": ip},
    )
    client.cookies.clear()
    return resp


def attack(client: TestClient, email: str, count: int = CAP) -> None:
    """Fail from a different address each time, so that only the per-account cap is reached."""
    for i in range(count):
        assert login(client, email, ip=f"203.0.113.{100 + i}").status_code == 401


@pytest.fixture()
def low_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    limit = Limit(LOGIN_ACCOUNT.name, CAP, LOGIN_ACCOUNT.window_seconds)
    monkeypatch.setattr("app.api.routes.auth.LOGIN_ACCOUNT", limit)


@pytest.fixture()
def clock(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Clock of the in-memory store only: tokens and TOTP codes keep the real time."""
    fake = SimpleNamespace(offset=0.0)
    real = time.time
    monkeypatch.setattr("app.core.redis.time", SimpleNamespace(time=lambda: real() + fake.offset))
    return fake


def enable_totp(db: Session, user: User) -> str:
    secret = pyotp.random_base32()
    user.totp_secret = secret
    user.totp_enabled = True
    db.commit()
    return secret


def wrong_code(secret: str) -> str:
    now = int(time.time())
    valid = {pyotp.TOTP(secret).at(now + 30 * i) for i in range(-2, 4)}
    return next(c for c in ("000000", "111111", "222222", "333333", "444444", "555555", "666666") if c not in valid)


# --- Networks --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ip", "expected"),
    [
        ("192.0.2.19", "192.0.2.19"),
        ("2001:db8:1234:5678:1234:56ff:fe78:9abc", "2001:db8:1234:5678::/64"),
        ("2001:db8:1234:5678::1", "2001:db8:1234:5678::/64"),
        ("2001:db8:1234:5679::1", "2001:db8:1234:5679::/64"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("invalido", "unknown"),
    ],
)
def test_client_network(ip: str, expected: str) -> None:
    request = Request({"type": "http", "headers": [(b"x-forwarded-for", ip.encode())]})
    assert client_network(request) == expected


def test_changing_address_inside_the_64_does_not_evade_the_limit(
    client: TestClient, admin_user: User
) -> None:
    codes = [login(client, admin_user.email, ip=f"2001:db8:1:1::{i}").status_code for i in range(1, 7)]
    assert codes == [401] * 5 + [429]
    assert login(client, admin_user.email, PASSWORD, ip="2001:db8:1:2::1").status_code == 200


def test_mapped_ipv4_shares_the_ipv4_limit(client: TestClient, admin_user: User) -> None:
    for i in range(5):
        ip = "::ffff:203.0.113.7" if i % 2 else "203.0.113.7"
        assert login(client, admin_user.email, ip=ip).status_code == 401
    assert login(client, admin_user.email, PASSWORD, ip="::ffff:203.0.113.7").status_code == 429


def test_register_and_forgot_password_group_the_64(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.auth.FORGOT_IP", Limit("forgot-ip-test", 2, 900))
    monkeypatch.setattr("app.api.routes.auth.REGISTER_IP", Limit("register-ip-test", 2, 900))
    monkeypatch.setattr(
        "app.api.routes.auth.get_settings",
        lambda: SimpleNamespace(allow_public_registration=True, legal_version="v1"),
    )
    forgot, register = [], []
    for i in range(1, 4):
        headers = {"X-Forwarded-For": f"2001:db8:1:1::{i}"}
        email = f"pessoa{i}@example.com"
        forgot.append(
            client.post("/api/auth/forgot-password", json={"email": email}, headers=headers).status_code
        )
        payload = {"full_name": "Pessoa", "email": email, "password": PASSWORD, "accepted_terms": True}
        register.append(client.post("/api/auth/register", json=payload, headers=headers).status_code)
    assert forgot == [200, 200, 429]
    assert register == [201, 201, 429]


# --- Per-account cap -------------------------------------------------------------------


def test_cap_adds_up_addresses_and_ends_by_itself(
    client: TestClient, admin_user: User, low_cap: None, clock: SimpleNamespace
) -> None:
    attack(client, admin_user.email)
    clock.offset = LOGIN_ACCOUNT.window_seconds - 60
    # Insisting while blocked does not extend the window
    for i in range(CAP * 2):
        assert login(client, admin_user.email, ip=f"203.0.113.{200 + i}").status_code == 429
    assert login(client, admin_user.email, PASSWORD, ip="198.51.100.1").status_code == 429
    assert login(client, "outra@example.com", ip="198.51.100.1").status_code == 401
    clock.offset = LOGIN_ACCOUNT.window_seconds + 1
    assert login(client, admin_user.email, PASSWORD, ip="198.51.100.1").status_code == 200


def test_cap_does_not_reveal_whether_the_account_exists(
    client: TestClient, admin_user: User, low_cap: None
) -> None:
    answers = []
    for email in (admin_user.email, "ninguem@example.com"):
        attack(client, email)
        answers.append(login(client, email, ip="198.51.100.1"))
    assert [r.status_code for r in answers] == [429, 429]
    assert answers[0].text == answers[1].text


def test_owner_still_signs_in_from_a_known_network(
    client: TestClient, admin_user: User, low_cap: None, clock: SimpleNamespace
) -> None:
    assert login(client, admin_user.email, PASSWORD, ip="2001:db8:aa:1::1").status_code == 200
    attack(client, admin_user.email)
    assert login(client, admin_user.email, PASSWORD, ip="2001:db8:aa:1::beef").status_code == 200
    # Signing in does not give the other networks new attempts
    assert login(client, admin_user.email, PASSWORD, ip="198.51.100.1").status_code == 429

    clock.offset = 31 * 24 * 60 * 60
    attack(client, admin_user.email)
    assert login(client, admin_user.email, PASSWORD, ip="2001:db8:aa:1::1").status_code == 429


def test_known_network_still_has_the_other_limits(client: TestClient, admin_user: User) -> None:
    assert login(client, admin_user.email, PASSWORD).status_code == 200
    codes = [login(client, admin_user.email).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_network_is_known_only_after_the_2fa_code(
    client: TestClient, db_session: Session, admin_user: User, low_cap: None
) -> None:
    secret = enable_totp(db_session, admin_user)
    home = "2001:db8:aa:1::1"
    # The right password alone is not enough
    token = login(client, admin_user.email, PASSWORD, ip=home).json()["temp_token"]
    attack(client, admin_user.email)
    assert login(client, admin_user.email, PASSWORD, ip=home).status_code == 429

    def verify(code: str) -> int:
        return client.post(
            "/api/auth/verify-2fa",
            json={"temp_token": token, "code": code},
            headers={"X-Forwarded-For": home},
        ).status_code

    assert verify(wrong_code(secret)) == 401
    assert login(client, admin_user.email, PASSWORD, ip=home).status_code == 429
    assert verify(pyotp.TOTP(secret).now()) == 200
    assert login(client, admin_user.email, PASSWORD, ip=home).status_code == 200


def test_resetting_the_password_unlocks_the_account(
    client: TestClient, admin_user: User, low_cap: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    links: list[str] = []
    monkeypatch.setattr(
        "app.api.routes.auth.send_password_reset_email", lambda _db, _to, link: links.append(link)
    )
    attack(client, admin_user.email)
    assert login(client, admin_user.email, PASSWORD, ip="198.51.100.1").status_code == 429
    client.post("/api/auth/forgot-password", json={"email": admin_user.email})
    payload = {"token": links[0].split("token=")[1], "new_password": NEW_PASSWORD}
    assert client.post("/api/auth/reset-password", json=payload).status_code == 200
    assert login(client, admin_user.email, NEW_PASSWORD, ip="198.51.100.1").status_code == 200


def test_admin_reset_unlocks_the_account(
    client: TestClient, admin_user: User, admin_headers: dict[str, str], low_cap: None
) -> None:
    user = {"email": "ana@example.com", "full_name": "Ana", "password": PASSWORD, "role": "user"}
    user_id = client.post("/api/users", json=user, headers=admin_headers).json()["id"]
    attack(client, user["email"])
    resp = client.post(
        f"/api/users/{user_id}/reset-password", json={"new_password": NEW_PASSWORD}, headers=admin_headers
    )
    assert resp.status_code == 200
    assert login(client, user["email"], NEW_PASSWORD, ip="198.51.100.1").status_code == 200


# --- 2FA activation --------------------------------------------------------------------


def test_2fa_activation_guesses_are_limited(
    client: TestClient, admin_user: User, admin_headers: dict[str, str], clock: SimpleNamespace
) -> None:
    secret = client.post("/api/auth/2fa/setup", headers=admin_headers).json()["secret"]

    def enable(code: str) -> int:
        return client.post("/api/auth/2fa/enable", json={"code": code}, headers=admin_headers).status_code

    for _ in range(TWO_FACTOR.max_hits):
        assert enable(wrong_code(secret)) == 400
    assert enable(pyotp.TOTP(secret).now()) == 429
    clock.offset = TWO_FACTOR.window_seconds + 1
    assert enable(pyotp.TOTP(secret).now()) == 200


# --- Redis outage ----------------------------------------------------------------------


class _RedisDown:
    def __getattr__(self, _name: str):
        def fail(*_args, **_kwargs):
            raise redis.ConnectionError("Redis offline simulado")

        return fail


@pytest.fixture()
def redis_down(monkeypatch: pytest.MonkeyPatch):
    return lambda: monkeypatch.setattr(get_session_store(), "_client", _RedisDown())


def test_redis_outage_refuses_guesses_but_keeps_sessions(
    client: TestClient, admin_user: User, admin_headers: dict[str, str], redis_down
) -> None:
    redis_down()
    resp = login(client, admin_user.email, PASSWORD)
    assert resp.status_code == 503
    assert "temporariamente indisponível" in resp.json()["detail"]
    assert client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).status_code == 503
    change = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post("/api/auth/change-password", json=change, headers=admin_headers).status_code == 503
    # Who is already signed in keeps working
    assert client.get("/api/auth/me", headers=admin_headers).status_code == 200
    assert client.get("/api/projects", headers=admin_headers).status_code == 200


def test_redis_outage_after_the_reset_is_saved_does_not_fail_the_request(
    client: TestClient, admin_user: User, redis_down, monkeypatch: pytest.MonkeyPatch
) -> None:
    links: list[str] = []
    monkeypatch.setattr(
        "app.api.routes.auth.send_password_reset_email", lambda _db, _to, link: links.append(link)
    )
    client.post("/api/auth/forgot-password", json={"email": admin_user.email})
    redis_down()
    payload = {"token": links[0].split("token=")[1], "new_password": NEW_PASSWORD}
    assert client.post("/api/auth/reset-password", json=payload).status_code == 200


def test_store_without_redis_uses_memory() -> None:
    store = SessionStore("memory://")
    assert [store.increment("k", 60), store.increment("k", 60), store.get_count("k")] == [1, 2, 2]
    store.mark("m", 60)
    assert store.get_count("m") == 1
