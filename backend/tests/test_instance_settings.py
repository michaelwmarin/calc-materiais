"""Tests for the public sign-up switch of the panel: access, fallback, effect, auditing and migration."""

import os
from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.audit_store import audit_store
from app.core.config import get_settings
from app.core.security import hash_password
from app.models.audit_event import AuditEvent
from app.models.instance import InstanceSettings
from app.models.legal import LegalSettings
from app.models.user import User
from app.services.instance import save_registration

BACKEND = Path(__file__).resolve().parents[1]
PASSWORD = "SenhaForte123!"
ADMIN = "/api/settings/registration"
FIELD = "public_registration_enabled"


@pytest.fixture(autouse=True)
def environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "allow_public_registration", False)


def choose(client: TestClient, headers: dict[str, str], enabled: bool | None) -> dict[str, object]:
    res = client.put(ADMIN, json={FIELD: enabled}, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


def sign_up(client: TestClient, email: str, accepted: bool = True) -> int:
    client.cookies.clear()
    payload = {"full_name": "Pessoa Exemplo", "email": email, "password": PASSWORD, "accepted_terms": accepted}
    res = client.post("/api/auth/register", json=payload)
    client.cookies.clear()
    return res.status_code


def is_open(client: TestClient) -> bool:
    return client.get("/api/auth/config").json()["allow_public_registration"]


def count(db: Session) -> int:
    return db.scalar(select(func.count(InstanceSettings.id)))


# --- Access and validation ---


def test_only_administrators_read_and_change(
    client: TestClient, db_session: Session, admin_headers: dict[str, str]
) -> None:
    db_session.add(User(email="comum@example.com", full_name="Comum", hashed_password=hash_password(PASSWORD)))
    db_session.commit()
    res = client.post("/api/auth/login", json={"email": "comum@example.com", "password": PASSWORD})
    client.cookies.clear()
    regular = {"Authorization": f"Bearer {res.json()['access_token']}"}
    body = {FIELD: True}
    assert client.get(ADMIN).status_code == 401
    assert client.put(ADMIN, json=body).status_code == 401
    assert client.get(ADMIN, headers=regular).status_code == 403
    assert client.put(ADMIN, json=body, headers=regular).status_code == 403
    stranger = admin_headers | {"Origin": "https://outro.example.com"}
    assert client.put(ADMIN, json=body, headers=stranger).status_code == 403
    assert count(db_session) == 0
    assert is_open(client) is False


@pytest.mark.parametrize(
    "body", [{}, {FIELD: "true"}, {FIELD: 1}, {FIELD: ""}, {FIELD: True, "public_calculator_enabled": True}, []]
)
def test_refuses_anything_but_true_false_and_null(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], body: object
) -> None:
    assert client.put(ADMIN, json=body, headers=admin_headers).status_code == 422
    assert count(db_session) == 0


# --- Value in force ---


@pytest.mark.parametrize("default", [False, True])
@pytest.mark.parametrize("empty_row", [False, True])
def test_without_a_choice_the_environment_decides(
    client: TestClient,
    db_session: Session,
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    default: bool,
    empty_row: bool,
) -> None:
    monkeypatch.setattr(get_settings(), "allow_public_registration", default)
    if empty_row:
        db_session.add(InstanceSettings(id=1))
        db_session.commit()
    expected = {"effective": default, "saved": None, "server_default": default, "updated_at": None}
    assert client.get(ADMIN, headers=admin_headers).json() == expected
    assert is_open(client) is default
    assert sign_up(client, "pessoa@example.com") == (201 if default else 403)


def test_turning_on_off_and_back_to_the_environment(
    client: TestClient, db_session: Session, admin_user: User, admin_headers: dict[str, str]
) -> None:
    on = choose(client, admin_headers, True)
    assert (on["effective"], on["saved"], on["server_default"]) == (True, True, False)
    assert on["updated_at"]
    assert client.get(ADMIN, headers=admin_headers).json() == on
    assert is_open(client) is True
    assert sign_up(client, "sem-aceite@example.com", accepted=False) == 422
    assert sign_up(client, "aceita@example.com") == 201
    created = db_session.scalar(select(User).where(User.email == "aceita@example.com"))
    assert (created.role, created.terms_version) == ("user", get_settings().legal_version)
    assert db_session.scalar(select(InstanceSettings.updated_by_user_id)) == admin_user.id

    assert choose(client, admin_headers, False)["effective"] is False
    assert is_open(client) is False
    assert sign_up(client, "bloqueada@example.com") == 403
    # Who already has an account keeps signing in
    res = client.post("/api/auth/login", json={"email": "aceita@example.com", "password": PASSWORD})
    assert res.status_code == 200
    client.cookies.clear()

    choose(client, admin_headers, True)
    back = choose(client, admin_headers, None)
    assert (back["effective"], back["saved"]) == (False, None)
    assert is_open(client) is False
    assert sign_up(client, "depois@example.com") == 403
    assert count(db_session) == 1


def test_the_panel_can_close_what_the_environment_opens(
    client: TestClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "allow_public_registration", True)
    assert choose(client, admin_headers, False)["server_default"] is True
    assert is_open(client) is False
    assert sign_up(client, "bloqueada@example.com") == 403
    assert choose(client, admin_headers, None)["effective"] is True
    assert sign_up(client, "aceita@example.com") == 201


def test_public_config_when_the_switch_cannot_be_read(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """For instance, the new code before the migration: closed, whatever the environment says."""

    def fail(*_: object) -> None:
        raise OperationalError("select", {}, Exception("no such table: instance_settings"))

    monkeypatch.setattr(get_settings(), "allow_public_registration", True)
    monkeypatch.setattr("app.api.routes.auth.is_public_registration_enabled", fail)
    res = client.get("/api/auth/config")
    assert res.status_code == 200
    assert res.json()["allow_public_registration"] is False
    assert res.json()["legal_version"] == get_settings().legal_version


def test_first_save_by_two_administrators(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """The row appears between the read and the insert."""
    db_session.add(InstanceSettings(id=1, public_registration_enabled=True))
    db_session.commit()
    real = db_session.get

    def not_there_yet(*args: object, **options: object) -> object:
        monkeypatch.setattr(db_session, "get", real)
        db_session.expunge_all()

    monkeypatch.setattr(db_session, "get", not_there_yet)
    assert save_registration(db_session, False, "id") is True
    assert count(db_session) == 1
    assert db_session.scalar(select(InstanceSettings.public_registration_enabled)) is False


# --- Auditing ---


def test_audit_only_when_the_choice_changes(
    client: TestClient, db_session: Session, admin_user: User, admin_headers: dict[str, str]
) -> None:
    for enabled in (None, True, True, False, False, None, None):
        choose(client, admin_headers, enabled)
    client.put(ADMIN, json={FIELD: "sim"}, headers=admin_headers)
    audit_store.drain()
    events = list(
        db_session.scalars(
            select(AuditEvent).where(AuditEvent.event_type == "instance_settings_updated").order_by(AuditEvent.id)
        )
    )
    assert [event.details for event in events] == [
        {"public_registration": "on", "source": "panel"},
        {"public_registration": "off", "source": "panel"},
        {"public_registration": "off", "source": "server"},
    ]
    assert {(event.actor_user_id, event.status) for event in events} == {(admin_user.id, "success")}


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

    def untouched() -> list[tuple]:
        with engine.begin() as db:
            return [tuple(r) for t in ("users", "legal_settings") for r in db.execute(text(f"select * from {t}"))]

    alembic("upgrade", "0010_legal_settings")
    before = set(inspect(engine).get_table_names())
    with Session(engine) as db:
        db.add(User(id="u", email="u@example.com", full_name="U", hashed_password="x", terms_version="aceita"))
        db.flush()
        db.add(LegalSettings(id=1, terms_body="texto", updated_by_user_id="u"))
        db.commit()
    rows = untouched()
    alembic("upgrade", "0011_instance_settings")
    found = inspect(engine)
    assert set(found.get_table_names()) - before == {"instance_settings"}
    columns = {c["name"]: (str(c["type"]), c["nullable"]) for c in found.get_columns("instance_settings")}
    model = InstanceSettings.__table__
    assert columns == {c.name: (c.type.compile(engine.dialect), c.nullable) for c in model.columns}
    assert [name for name, (_, nullable) in columns.items() if not nullable] == ["id"]
    assert untouched() == rows

    with Session(engine) as db:
        db.execute(text("PRAGMA foreign_keys=ON"))
        db.add(InstanceSettings(id=1, public_registration_enabled=True, updated_by_user_id="u"))
        db.commit()
        db.add(InstanceSettings(id=2))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        # Deleting the administrator keeps the choice
        db.execute(text("PRAGMA foreign_keys=ON"))
        db.execute(text("delete from users where id = 'u'"))
        chosen = db.execute(text("select public_registration_enabled, updated_by_user_id from instance_settings"))
        assert chosen.one() == (1, None)
        db.rollback()

    alembic("downgrade", "0010_legal_settings")
    assert set(inspect(engine).get_table_names()) == before
    assert untouched() == rows
    alembic("upgrade", "0011_instance_settings")
    with Session(engine) as db:
        assert count(db) == 0
