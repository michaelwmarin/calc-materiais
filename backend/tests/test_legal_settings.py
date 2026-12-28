"""Tests for the legal texts edited in the panel: access, validation, fallback, auditing and migration."""

import os
from pathlib import Path
import re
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
from app.models.legal import LegalSettings
from app.models.user import User
from app.services import legal as legal_service
from app.services.legal_preset import OPEN_SOURCE_OPERATOR, OPEN_SOURCE_PRIVACY, OPEN_SOURCE_TERMS

BACKEND = Path(__file__).resolve().parents[1]
PASSWORD = "SenhaForte123!"
ADMIN = "/api/settings/legal"
ENVIRONMENT = {
    "operator_name": "Empresa do Ambiente",
    "contact_email": "ambiente@example.com",
    "document": "CNPJ do ambiente",
    "version": "env-1",
}
CUSTOM = {
    "operator_name": "Projeto Exemplo",
    "contact_email": "contato@example.com",
    "contact_url": "https://example.com/projeto/issues?tipo=privacidade#novo",
    "document": "Documento de exemplo",
    "version": "2031-05-06",
    "terms_body": "Primeiro parágrafo.\n\n## Regras\n\n- uma\n- duas\n\n<script>alert(1)</script>",
    "privacy_body": "Texto próprio\tde privacidade.",
}
METADATA = ("operator_name", "contact_email", "contact_url", "document", "version")


@pytest.fixture(autouse=True)
def environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in ENVIRONMENT.items():
        monkeypatch.setattr(get_settings(), f"legal_{name}", value)


@pytest.fixture()
def user_headers(client: TestClient, db_session: Session) -> dict[str, str]:
    db_session.add(User(email="comum@example.com", full_name="Comum", hashed_password=hash_password(PASSWORD)))
    db_session.commit()
    res = client.post("/api/auth/login", json={"email": "comum@example.com", "password": PASSWORD})
    client.cookies.clear()
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def metadata(source: dict[str, str]) -> dict[str, str]:
    return {f"legal_{name}": source.get(name, "") for name in METADATA}


def public(client: TestClient) -> dict[str, object]:
    """What both public routes show, without a session."""
    client.cookies.clear()
    res = client.get("/api/legal")
    assert res.status_code == 200
    legal = res.json()
    config = client.get("/api/auth/config").json()
    assert {k: v for k, v in config.items() if k.startswith("legal_")} == {k: legal[k] for k in metadata({})}
    # The texts would weigh on every login screen
    assert not {"terms_body", "privacy_body"} & set(config)
    return legal


def count(db: Session) -> int:
    return db.scalar(select(func.count(LegalSettings.id)))


# --- Access ---


def test_only_administrators_read_and_write(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], user_headers: dict[str, str]
) -> None:
    client.cookies.clear()
    for method in ("GET", "PUT"):
        body = CUSTOM if method == "PUT" else None
        assert client.request(method, ADMIN, json=body).status_code == 401
        assert client.request(method, ADMIN, json=body, headers=user_headers).status_code == 403
    foreign = admin_headers | {"Origin": "https://outro.example.com"}
    assert client.put(ADMIN, json=CUSTOM, headers=foreign).status_code == 403
    assert count(db_session) == 0
    # The same request, from the site itself
    assert client.put(ADMIN, json=CUSTOM, headers=admin_headers | {"Origin": "http://testserver"}).status_code == 200


# --- Validation ---


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com",
        "http://example.com/contato",
        "HTTPS://example.com:8443/a?b=c&d=e#f",
        "https://example.com/" + "a" * 480,
    ],
)
def test_contact_link_accepts_http_and_https(client: TestClient, admin_headers: dict[str, str], url: str) -> None:
    res = client.put(ADMIN, json={"contact_url": f"  {url} "}, headers=admin_headers)
    assert res.status_code == 200, res.text
    assert res.json()["effective"]["legal_contact_url"] == url


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "JavaScript:alert(1)//https://example.com",
        "java\nscript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "file:///etc/passwd",
        "ftp://example.com",
        "//example.com",
        "example.com",
        "https://",
        "https:///caminho",
        "https://:443/",
        "https:example.com",
        "https://example.com:porta/",
        "https://example.com:99999/",
        "https://[::1",
        "https://conhecido.example.com@outro.example.com/",
        "https://exam ple.com",
        "https://example.com/\nhttps://outro.example.com",
        'https://example.com/"onclick="alert(1)',
        "https://example.com\\@outro.example.com",
    ],
)
def test_contact_link_refuses_the_rest(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    res = client.put(ADMIN, json=CUSTOM | {"contact_url": url}, headers=admin_headers)
    assert res.status_code == 422
    assert [e["loc"] for e in res.json()["detail"]] == [["body", "contact_url"]]
    assert res.json()["detail"][0]["msg"].startswith("Value error, ")
    assert count(db_session) == 0


@pytest.mark.parametrize(
    "email",
    ["sem-arroba", "a b@example.com", "a@example.com\nBcc: b@example.com", "a@b@example.com", "a@", "a@localhost",
     "a?bcc=b@example.com", "<a@example.com>", "a@example.com,b@example.com"],
)
def test_invalid_contact_email(client: TestClient, admin_headers: dict[str, str], email: str) -> None:
    res = client.put(ADMIN, json={"contact_email": email}, headers=admin_headers)
    assert res.status_code == 422
    assert res.json()["detail"][0]["loc"] == ["body", "contact_email"]


# The version has to fit users.terms_version, or public sign-ups would fail in PostgreSQL
LIMITS = {
    "operator_name": 160,
    "contact_url": 500,
    "document": 40,
    "version": 32,
    "terms_body": 20_000,
    "privacy_body": 20_000,
}


@pytest.mark.parametrize(("field", "limit"), LIMITS.items())
def test_size_limits(client: TestClient, admin_headers: dict[str, str], field: str, limit: int) -> None:
    start = "https://example.com/" if field == "contact_url" else ""
    fits = start + "ç" * (limit - len(start))
    assert client.put(ADMIN, json={field: fits}, headers=admin_headers).json()["saved"][field] == fits
    res = client.put(ADMIN, json={field: fits + "x"}, headers=admin_headers)
    assert res.status_code == 422
    assert f"no máximo {limit:,} caracteres".replace(",", ".") in res.json()["detail"][0]["msg"]


def test_email_size_limit(client: TestClient, admin_headers: dict[str, str]) -> None:
    long = "a@" + ".".join(["b" * 60] * 5) + ".example.com"
    assert client.put(ADMIN, json={"contact_email": long}, headers=admin_headers).status_code == 422


def test_control_characters(client: TestClient, admin_headers: dict[str, str]) -> None:
    for field in ("operator_name", "document", "version", "terms_body", "privacy_body"):
        for char in ("\x00", "\x07", "\x1b", "\x7f", "\u202e"):
            res = client.put(ADMIN, json={field: f"a{char}b"}, headers=admin_headers)
            assert res.status_code == 422, (field, char)
        for char in "\n\r\t":
            expected = 200 if field.endswith("_body") else 422
            assert client.put(ADMIN, json={field: f"a{char}b"}, headers=admin_headers).status_code == expected


def test_unknown_fields_do_not_erase_what_is_saved(client: TestClient, admin_headers: dict[str, str]) -> None:
    client.put(ADMIN, json=CUSTOM, headers=admin_headers)
    assert client.put(ADMIN, json={"termos": "x"}, headers=admin_headers).status_code == 422
    assert client.get(ADMIN, headers=admin_headers).json()["saved"] == CUSTOM


# --- Fallback ---


def test_saved_values_win_and_clearing_returns_to_the_environment(
    client: TestClient, db_session: Session, admin_user: User, admin_headers: dict[str, str]
) -> None:
    standard = {"terms_body": None, "privacy_body": None, "has_custom_terms": False, "has_custom_privacy": False}
    assert public(client) == metadata(ENVIRONMENT) | standard
    before = client.get(ADMIN, headers=admin_headers).json()
    assert (before["saved"], before["updated_at"]) == (dict.fromkeys(CUSTOM), None)
    assert before["defaults"] == ENVIRONMENT

    saved = client.put(ADMIN, json=CUSTOM, headers=admin_headers).json()
    assert (saved["saved"], saved["defaults"]) == (CUSTOM, ENVIRONMENT)
    assert saved["effective"] == metadata(CUSTOM)
    assert saved["updated_at"]
    assert client.get(ADMIN, headers=admin_headers).json() == saved
    # The text goes out as it was typed: nothing is escaped nor removed in the server
    texts = {name: CUSTOM[name] for name in ("terms_body", "privacy_body")}
    assert public(client) == metadata(CUSTOM) | texts | {"has_custom_terms": True, "has_custom_privacy": True}
    row = db_session.scalar(select(LegalSettings))
    assert (row.id, row.updated_by_user_id) == (1, admin_user.id)

    # Field by field: only what is blank comes from the environment
    client.put(ADMIN, json={"operator_name": "Só o nome", "version": "  "}, headers=admin_headers)
    assert public(client) == metadata(ENVIRONMENT | {"operator_name": "Só o nome"}) | standard

    cleared = client.put(ADMIN, json=dict.fromkeys(CUSTOM, ""), headers=admin_headers)
    assert cleared.json()["saved"] == dict.fromkeys(CUSTOM)
    assert public(client) == metadata(ENVIRONMENT) | standard
    assert count(db_session) == 1


def test_blank_value_in_the_database_counts_as_empty(client: TestClient, db_session: Session) -> None:
    db_session.add(LegalSettings(id=1, operator_name="  ", version=" \n", terms_body=" \n "))
    db_session.commit()
    legal = public(client)
    assert (legal["legal_operator_name"], legal["legal_version"]) == ("Empresa do Ambiente", "env-1")
    assert (legal["terms_body"], legal["has_custom_terms"]) == (None, False)


def test_public_config_survives_a_failing_database(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """For instance, the new code before the migration: the login screen still knows what to show."""

    def fail(*_: object) -> None:
        raise OperationalError("select", {}, Exception("no such table: legal_settings"))

    monkeypatch.setattr("app.api.routes.auth.effective_metadata", fail)
    res = client.get("/api/auth/config")
    assert res.status_code == 200
    assert res.json()["legal_operator_name"] == "Empresa do Ambiente"


def test_open_source_preset_is_neutral_and_can_be_saved(client: TestClient, admin_headers: dict[str, str]) -> None:
    preset = client.get(ADMIN, headers=admin_headers).json()["open_source_preset"]
    assert preset == {
        "operator_name": OPEN_SOURCE_OPERATOR,
        "document": "",
        "terms_body": OPEN_SOURCE_TERMS,
        "privacy_body": OPEN_SOURCE_PRIVACY,
    }
    everything = " ".join(preset.values())
    assert not re.search(r"@|https?:|www\.|<|\d{3}\.\d{3}|\*\*", everything)
    for body in (OPEN_SOURCE_TERMS, OPEN_SOURCE_PRIVACY):
        for line in body.splitlines():
            assert not line.startswith(("#", "-")) or line.startswith(("## ", "- ")), line
    res = client.put(ADMIN, json=preset, headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["saved"]["terms_body"] == OPEN_SOURCE_TERMS


def test_first_save_by_two_administrators(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The row appears between the read and the insert."""
    db_session.add(LegalSettings(id=1, operator_name="Outro administrador"))
    db_session.commit()
    real = db_session.get

    def not_there_yet(entity: type, *args: object, **options: object) -> object:
        if entity is LegalSettings and options.get("with_for_update"):
            monkeypatch.setattr(db_session, "get", real)
            db_session.expunge_all()
            return None
        return real(entity, *args, **options)

    monkeypatch.setattr(db_session, "get", not_there_yet)
    payload = legal_service.LegalSettingsUpdate(**CUSTOM)
    assert "operator_name" in legal_service.save_legal_settings(db_session, payload, "id")
    assert (count(db_session), public(client)["legal_operator_name"]) == (1, "Projeto Exemplo")


# --- Sign-up ---


def test_sign_up_records_the_version_in_force(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "allow_public_registration", True)

    def sign_up(email: str) -> str:
        client.cookies.clear()
        payload = {"full_name": "Pessoa Exemplo", "email": email, "password": PASSWORD, "accepted_terms": True}
        assert client.post("/api/auth/register", json=payload).status_code == 201
        return db_session.scalar(select(User.terms_version).where(User.email == email))

    assert sign_up("antes@example.com") == "env-1"
    longest = "v" * 32
    client.put(ADMIN, json=CUSTOM | {"version": longest}, headers=admin_headers)
    assert sign_up("durante@example.com") == longest
    client.put(ADMIN, json={}, headers=admin_headers)
    assert sign_up("depois@example.com") == "env-1"
    # Each acceptance keeps the version of its own time
    assert db_session.scalar(select(User.terms_version).where(User.email == "durante@example.com")) == longest


# --- Auditing ---


def test_audit_says_which_fields_changed_and_never_their_content(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    admin_headers: dict[str, str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    def events() -> list[AuditEvent]:
        audit_store.drain()
        query = select(AuditEvent).where(AuditEvent.event_type == "legal_settings_updated").order_by(AuditEvent.id)
        return list(db_session.scalars(query))

    with caplog.at_level("INFO"):
        client.put(ADMIN, json=CUSTOM, headers=admin_headers)
        client.put(ADMIN, json=CUSTOM, headers=admin_headers)
        client.put(ADMIN, json=CUSTOM | {"version": None, "terms_body": "Outro texto"}, headers=admin_headers)
        client.put(ADMIN, json=CUSTOM | {"contact_url": "javascript:alert(1)"}, headers=admin_headers)
    # Saving without changes and refused requests leave no event
    first, second = events()
    assert first.actor_user_id == admin_user.id
    assert first.details == {"fields": ",".join(CUSTOM), "terms_version": "2031-05-06"}
    assert second.details == {"fields": "version,terms_body", "terms_version": "env-1"}
    recorded = caplog.text + str(first.details) + str(second.details)
    for name in ("operator_name", "contact_email", "contact_url", "document", "terms_body", "privacy_body"):
        assert CUSTOM[name] not in recorded, name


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

    def acceptances() -> list[tuple[str, str]]:
        with engine.begin() as db:
            return [tuple(row) for row in db.execute(text("select terms_accepted_at, terms_version from users"))]

    alembic("upgrade", "0009_terms_acceptance")
    before = set(inspect(engine).get_table_names())
    with Session(engine) as db:
        db.add(User(id="u", email="u@example.com", full_name="U", hashed_password="x", terms_version="aceita"))
        db.commit()
    accepted = acceptances()
    alembic("upgrade", "0010_legal_settings")
    found = inspect(engine)
    assert set(found.get_table_names()) - before == {"legal_settings"}
    columns = {c["name"]: (str(c["type"]), c["nullable"]) for c in found.get_columns("legal_settings")}
    model = LegalSettings.__table__
    assert columns == {c.name: (c.type.compile(engine.dialect), c.nullable) for c in model.columns}
    assert [name for name, (_, nullable) in columns.items() if not nullable] == ["id"]

    with Session(engine) as db:
        db.execute(text("PRAGMA foreign_keys=ON"))
        db.add(LegalSettings(id=1, terms_body="texto", updated_by_user_id="u"))
        db.commit()
        db.add(LegalSettings(id=2))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    alembic("downgrade", "0009_terms_acceptance")
    assert set(inspect(engine).get_table_names()) == before
    assert acceptances() == accepted
    alembic("upgrade", "0010_legal_settings")
    with Session(engine) as db:
        assert count(db) == 0
        # Deleting the administrator keeps the texts
        db.execute(text("PRAGMA foreign_keys=ON"))
        db.add(LegalSettings(id=1, terms_body="texto", updated_by_user_id="u"))
        db.commit()
        db.execute(text("PRAGMA foreign_keys=ON"))
        db.execute(text("delete from users"))
        assert db.execute(text("select terms_body, updated_by_user_id from legal_settings")).one() == ("texto", None)
