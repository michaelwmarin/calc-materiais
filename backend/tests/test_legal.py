"""Tests for the public legal settings, the acceptance of the terms at sign-up and its migration."""

from datetime import UTC, datetime
import os
from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.orm import Session

from app.core.audit_store import audit_store
from app.core.config import LEGAL_VERSION, Settings, get_settings
from app.models.audit_event import AuditEvent
from app.models.user import User

BACKEND = Path(__file__).resolve().parents[1]
PASSWORD = "SenhaForte123!"
PAYLOAD = {"full_name": "Pessoa Exemplo", "email": "pessoa@example.com", "password": PASSWORD}
LEGAL = ("legal_operator_name", "legal_contact_email", "legal_document", "legal_version")


@pytest.fixture()
def registration_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "allow_public_registration", True)
    monkeypatch.setattr(get_settings(), "legal_version", "2030-01-02")


# --- Settings ---


def test_settings_are_empty_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in LEGAL:
        monkeypatch.delenv(name.upper(), raising=False)
    settings = Settings(_env_file=None)
    assert [getattr(settings, name) for name in LEGAL] == ["", "", "", "2026-12-27"]


def test_settings_read_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in LEGAL:
        monkeypatch.setenv(name.upper(), f"  {name[:12]}  ")
    settings = Settings(_env_file=None)
    assert [getattr(settings, name) for name in LEGAL] == [name[:12] for name in LEGAL]


@pytest.mark.parametrize("value", ["", "   "])
def test_empty_version_falls_back_to_the_default(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("LEGAL_VERSION", value)
    assert Settings(_env_file=None).legal_version == LEGAL_VERSION


def test_version_must_fit_the_column(monkeypatch: pytest.MonkeyPatch) -> None:
    assert User.__table__.c.terms_version.type.length == 32
    monkeypatch.setenv("LEGAL_VERSION", "x" * 32)
    assert Settings(_env_file=None).legal_version == "x" * 32
    monkeypatch.setenv("LEGAL_VERSION", "x" * 33)
    with pytest.raises(ValidationError, match="LEGAL_VERSION"):
        Settings(_env_file=None)


def test_public_config_exposes_only_what_is_public(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    values = dict(zip(LEGAL, ("", "", "", LEGAL_VERSION), strict=True))
    for name, value in values.items():
        monkeypatch.setattr(get_settings(), name, value)
    flags = {"allow_public_registration": False, "public_calculator_enabled": False}
    assert client.get("/api/auth/config").json() == flags | {"legal_contact_url": ""} | values

    values = dict(zip(LEGAL, ("Empresa Exemplo", "contato@example.com", "CNPJ de exemplo", "v2"), strict=True))
    for name, value in values.items():
        monkeypatch.setattr(get_settings(), name, value)
    assert client.get("/api/auth/config").json() == flags | {"legal_contact_url": ""} | values


# --- Sign-up ---


@pytest.mark.parametrize(
    "extra", [{}, *({"accepted_terms": v} for v in (False, None, "true", 1, "on"))], ids=lambda e: str(e or "missing")
)
def test_sign_up_requires_the_acceptance(
    client: TestClient, db_session: Session, registration_open: None, extra: dict[str, object]
) -> None:
    res = client.post("/api/auth/register", json=PAYLOAD | extra)
    assert res.status_code == 422
    (error,) = res.json()["detail"]
    assert error["loc"] == ["body", "accepted_terms"]
    assert "é preciso concordar com os Termos de Uso" in error["msg"]
    assert PASSWORD not in res.text
    assert db_session.scalar(select(func.count(User.id))) == 0


def test_sign_up_records_when_and_which_version(
    client: TestClient, db_session: Session, registration_open: None
) -> None:
    before = datetime.now(UTC)
    # The version comes from the server, never from the browser
    forged = {"terms_version": "forjada", "terms_accepted_at": "2000-01-01T00:00:00Z"}
    res = client.post("/api/auth/register", json=PAYLOAD | forged | {"accepted_terms": True})
    assert res.status_code == 201
    user = db_session.scalar(select(User))
    assert user.terms_version == "2030-01-02"
    assert before <= user.terms_accepted_at.replace(tzinfo=UTC) <= datetime.now(UTC)

    audit_store.drain()
    event = db_session.scalar(select(AuditEvent).where(AuditEvent.event_type == "user_registered"))
    assert (event.actor_user_id, event.details) == (user.id, {"terms_version": "2030-01-02"})


def test_accounts_without_the_acceptance_keep_working(
    client: TestClient, db_session: Session, admin_user: User, admin_headers: dict[str, str]
) -> None:
    assert (admin_user.terms_accepted_at, admin_user.terms_version) == (None, None)
    client.cookies.clear()
    created = client.post("/api/users", headers=admin_headers, json=PAYLOAD | {"role": "user"})
    assert created.status_code == 201, created.text
    user = db_session.get(User, created.json()["id"])
    assert (user.terms_accepted_at, user.terms_version) == (None, None)

    login = client.post("/api/auth/login", json={"email": PAYLOAD["email"], "password": PASSWORD})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/projects", headers=headers).status_code == 200


# --- Migration ---


def test_migration_up_down_and_up(tmp_path: Path) -> None:
    """In a file of its own; the same is done by hand on PostgreSQL before each release."""
    url = f"sqlite:///{tmp_path}/m.db"
    engine = create_engine(url)

    def alembic(*args: str) -> None:
        environment = {**os.environ, "DATABASE_URL": url, "PYTHONDONTWRITEBYTECODE": "1"}
        subprocess.run(
            [sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=environment, check=True, capture_output=True
        )

    def columns() -> dict[str, tuple[str, bool]]:
        return {c["name"]: (str(c["type"]), c["nullable"]) for c in inspect(engine).get_columns("users")}

    alembic("upgrade", "0008_project_revisions")
    before = columns()
    with engine.begin() as db:
        db.execute(
            text(
                "insert into users (id, email, full_name, hashed_password, role, is_active, totp_enabled,"
                " token_version, created_at, updated_at) values ('u', 'antiga@example.com', 'Antiga', 'x', 'user',"
                " 1, 0, 0, '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
            )
        )
    alembic("upgrade", "0009_terms_acceptance")
    added = {name: value for name, value in columns().items() if name not in before}
    model = User.__table__.c
    assert added == {
        name: (model[name].type.compile(engine.dialect), True) for name in ("terms_accepted_at", "terms_version")
    }
    with Session(engine) as db:
        old = db.get(User, "u")
        assert (old.email, old.terms_accepted_at, old.terms_version) == ("antiga@example.com", None, None)

    alembic("downgrade", "0008_project_revisions")
    assert columns() == before
    alembic("upgrade", "0009_terms_acceptance")
    with Session(engine) as db:
        assert db.get(User, "u").email == "antiga@example.com"
