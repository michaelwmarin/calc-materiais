"""Audit events in the database: recording, failures, flood protection, retention and reading."""

from datetime import datetime, timedelta, timezone
import json
import logging
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core import audit_store as store_module
from app.core.audit_store import (
    RETENTION_DAYS,
    AuditRecord,
    AuditStore,
    audit_store,
    clean_details,
    mask_email,
    purge_expired,
)
from app.core.database import Base
from app.core.redis import StoreUnavailableError
from app.core.security import hash_password
from app.models.audit_event import AuditEvent
from app.models.user import User

ROOM = {"name": "Sala", "width_m": 3, "length_m": 4, "ceiling_height_m": 2.7}


def _events(db: Session, event_type: str | None = None) -> list[AuditEvent]:
    audit_store.drain()
    query = select(AuditEvent).order_by(AuditEvent.id)
    if event_type:
        query = query.where(AuditEvent.event_type == event_type)
    return list(db.scalars(query))


def _record(event_type: str = "login_failed", source: str = "198.51.100.1", **fields) -> AuditRecord:
    return AuditRecord(event_type=event_type, ip_address=source, source=source, **fields)


def _add_event(db: Session, **fields) -> AuditEvent:
    values = {
        "created_at": datetime.now(timezone.utc),
        "event_type": "logout",
        "status": "success",
        "ip_address": "198.51.100.1",
    }
    event = AuditEvent(**{**values, **fields})
    db.add(event)
    db.commit()
    return event


@pytest.fixture()
def common_headers(client: TestClient, db_session: Session) -> dict[str, str]:
    db_session.add(
        User(
            email="comum@example.com",
            full_name="Pessoa Comum",
            hashed_password=hash_password("ComumPass123!"),
            role="user",
        )
    )
    db_session.commit()
    resp = client.post(
        "/api/auth/login", json={"email": "comum@example.com", "password": "ComumPass123!"}
    )
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# --- Recording ----------------------------------------------------------------------------


def test_projects_rooms_exports_and_logout_are_recorded(
    client: TestClient, db_session: Session, admin_user: User, admin_headers: dict[str, str]
) -> None:
    def call(method: str, path: str, **kwargs):
        resp = client.request(method, path, headers=admin_headers, **kwargs)
        assert resp.status_code < 300, resp.text
        return resp

    project = call("POST", "/api/projects", json={"name": "Casa", "usage_type": "REFORMA"}).json()["id"]
    call("PUT", f"/api/projects/{project}", json={"name": "Casa nova"})
    room = call("POST", f"/api/projects/{project}/rooms", json=ROOM).json()["id"]
    call("PUT", f"/api/projects/{project}/rooms/{room}", json={"name": "Sala maior"})
    copy = call("POST", f"/api/projects/{project}/duplicate").json()["id"]
    call("GET", f"/api/projects/{project}/export/csv")
    call("GET", f"/api/projects/{project}/export/pdf")
    call("DELETE", f"/api/projects/{project}/rooms/{room}")
    call("DELETE", f"/api/projects/{project}")
    call("POST", "/api/templates/reforma-banheiro/clone")
    call("POST", "/api/auth/logout")

    events = _events(db_session)
    assert [event.event_type for event in events] == [
        "login_succeeded",
        "project_created",
        "project_updated",
        "room_created",
        "room_updated",
        "project_duplicated",
        "export_csv",
        "export_pdf",
        "room_deleted",
        "project_deleted",
        "project_created",
        "logout",
    ]
    assert {(event.actor_user_id, event.status) for event in events} == {(admin_user.id, "success")}

    by_type = {event.event_type: event for event in events[:10]}
    updated = by_type["project_updated"]
    assert (updated.resource_type, updated.resource_id, updated.resource_label) == (
        "project",
        project,
        "Casa nova",
    )
    assert updated.details == {"fields": "name"}
    assert by_type["project_duplicated"].resource_id == copy
    assert by_type["project_duplicated"].details == {"source_project": project, "rooms": 1}
    deleted = by_type["room_deleted"]
    assert (deleted.resource_type, deleted.resource_id, deleted.resource_label) == (
        "room",
        room,
        "Sala maior",
    )
    assert deleted.details == {"project_id": project}


def test_failures_and_blocks_have_their_status(
    client: TestClient, db_session: Session, admin_user: User, common_headers: dict[str, str]
) -> None:
    ip = "2001:db8:1:2:3:4:5:6"
    for _ in range(6):
        client.post(
            "/api/auth/login",
            json={"email": admin_user.email, "password": "errada-123"},
            headers={"X-Forwarded-For": ip},
        )
    assert client.get("/api/users", headers=common_headers).status_code == 403
    assert (
        client.post("/api/auth/logout", headers={"Origin": "https://outro.example"}).status_code == 403
    )

    failures = _events(db_session, "login_failed")
    assert len(failures) == 5
    # The whole address is kept, and the e-mail typed is masked
    assert {(e.status, e.ip_address, e.actor_label, e.actor_user_id) for e in failures} == {
        ("failure", ip, "a***@calcmateriais.com", None)
    }
    for event_type in ("rate_limited", "admin_denied", "cross_site_blocked"):
        assert [e.status for e in _events(db_session, event_type)] == ["blocked"], event_type


def test_account_management_keeps_actor_and_target_apart(
    client: TestClient, db_session: Session, admin_user: User, admin_headers: dict[str, str]
) -> None:
    payload = {"full_name": "Nova", "email": "nova@example.com", "password": "NovaPass123!"}
    created = client.post("/api/users", json=payload, headers=admin_headers).json()["id"]
    assert client.delete(f"/api/users/{created}", headers=admin_headers).status_code < 300

    for event_type in ("user_created", "user_deleted"):
        (event,) = _events(db_session, event_type)
        assert event.actor_user_id == admin_user.id
        assert (event.resource_type, event.resource_id) == ("user", created)
        assert event.resource_label == "n***@example.com"


def test_no_credentials_reach_the_table(
    client: TestClient, db_session: Session, admin_user: User, admin_headers: dict[str, str]
) -> None:
    token = admin_headers["Authorization"].removeprefix("Bearer ")
    secrets = ["senha-errada-1", "AdminPass123!", "OutraSenha456!", "SmtpSegredo789", token]
    client.post("/api/auth/login", json={"email": admin_user.email, "password": secrets[0]})
    client.put(
        "/api/settings/smtp",
        headers=admin_headers,
        json={
            "host": "smtp.example.com",
            "port": 587,
            "username": "u",
            "password": secrets[3],
            "from_email": "obra@example.com",
            "use_tls": True,
        },
    )
    client.post("/api/auth/forgot-password", json={"email": admin_user.email})
    client.post(
        "/api/auth/change-password",
        headers=admin_headers,
        json={"current_password": secrets[1], "new_password": secrets[2]},
    )

    events = _events(db_session)
    assert {"login_failed", "smtp_updated", "password_reset_requested", "password_changed"} <= {
        event.event_type for event in events
    }
    stored = json.dumps(
        [[getattr(event, column.key) for column in AuditEvent.__table__.columns] for event in events],
        default=str,
    )
    db_session.refresh(admin_user)
    for secret in [*secrets, admin_user.hashed_password, admin_user.email]:
        assert secret not in stored
    # The fingerprint of the address stays in the text log only
    assert "account" not in stored


def test_details_are_cleaned() -> None:
    assert clean_details(
        {
            "password": "x",
            "nova_senha": "x",
            "reset_token": "x",
            "totp_code": "x",
            "hashed": "x",
            "account": "x",
            "nested": {"password": "x"},
            "rooms": 3,
            "text": "a\x00\n" + "b" * 500,
        }
    ) == {"rooms": 3, "text": "a  " + "b" * 116 + "…"}
    assert clean_details({"token": "x"}) is None
    assert len(clean_details({f"f{i}": i for i in range(50)}) or {}) == 10
    assert mask_email("sem-arroba") is None


# --- Isolation ----------------------------------------------------------------------------


def test_database_failure_does_not_reach_the_request(
    client: TestClient,
    db_session: Session,
    admin_headers: dict[str, str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    def broken() -> Session:
        raise OperationalError("INSERT", {"valor": "conteudo-da-linha"}, Exception("sem tabela"))

    working = audit_store.session_factory
    audit_store.session_factory = broken
    with caplog.at_level(logging.INFO, logger="calcmateriais.audit"):
        resp = client.post(
            "/api/projects", json={"name": "Casa", "usage_type": "REFORMA"}, headers=admin_headers
        )
        audit_store.drain()
    assert resp.status_code == 201
    assert "event=project_created" in caplog.text
    assert "Auditoria não gravada no banco (OperationalError): event=project_created" in caplog.text
    assert "conteudo-da-linha" not in caplog.text

    # Later events are recorded again
    audit_store.session_factory = working
    assert client.get("/api/projects", headers=admin_headers).json()[0]["name"] == "Casa"
    client.post("/api/auth/logout", headers=admin_headers)
    assert len(_events(db_session, "logout")) == 1


def test_failure_to_enqueue_does_not_reach_the_request(
    client: TestClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(record: AuditRecord) -> None:
        raise RuntimeError

    monkeypatch.setattr(audit_store, "enqueue", broken)
    assert client.post("/api/auth/logout", headers=admin_headers).status_code == 200


def test_writer_thread_records_and_finishes(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path}/audit.db")
    Base.metadata.create_all(engine)
    store = AuditStore(sessionmaker(bind=engine))
    store.start()
    for _ in range(3):
        store.enqueue(_record("logout"))
    store.stop()
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(AuditEvent)) == 3
    engine.dispose()


# --- Flood protection ---------------------------------------------------------------------


def test_flood_from_one_source_leaves_a_summary(client: TestClient, db_session: Session) -> None:
    for _ in range(150):
        audit_store.enqueue(_record())
    audit_store.enqueue(_record(source="198.51.100.2"))

    events = _events(db_session, "login_failed")
    # 20 events, the summaries at 1, 10 and 100 discarded, and the other source
    assert len(events) == 24
    summaries = [event.details for event in events if event.details]
    assert summaries == [{"suppressed": n, "suppressed_scope": "source"} for n in (1, 10, 100)]
    assert events[-1].ip_address == "198.51.100.2"


def test_flood_from_many_sources_has_a_daily_limit(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    rule = store_module.EventRule("failure", per_source_hour=20, per_day=30)
    monkeypatch.setitem(store_module.EVENT_RULES, "login_failed", rule)
    for number in range(60):
        audit_store.enqueue(_record(source=f"198.51.100.{number}"))
    events = _events(db_session, "login_failed")
    assert len(events) == 32
    assert events[-1].details == {"suppressed": 10, "suppressed_scope": "all"}


def test_flood_protection_survives_without_redis(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    class Down:
        def increment(self, key: str, ttl_seconds: int) -> int:
            calls.append(key)
            raise StoreUnavailableError

    monkeypatch.setattr(store_module, "get_session_store", Down)
    for _ in range(50):
        audit_store.enqueue(_record())
    assert len(_events(db_session, "login_failed")) == 22
    assert len(calls) == 1  # does not wait for Redis at every event


def test_full_queue_never_blocks_and_keeps_room_for_accounts(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    for _ in range(store_module.QUEUE_SIZE * 2):
        audit_store.enqueue(_record())
    assert audit_store._queue.qsize() == store_module.QUEUE_SIZE // 2
    for _ in range(store_module.QUEUE_SIZE):
        audit_store.enqueue(_record("user_created"))
    assert audit_store._queue.qsize() == store_module.QUEUE_SIZE


# --- Retention ----------------------------------------------------------------------------


def test_purge_removes_only_expired_events_in_batches(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(store_module, "PURGE_BATCH", 2)
    now = datetime.now(timezone.utc)
    for days in (RETENTION_DAYS + 1, 100, 200, 300, 400, RETENTION_DAYS - 1, 0):
        _add_event(db_session, created_at=now - timedelta(days=days))
    factory = sessionmaker(bind=db_session.get_bind())
    assert purge_expired(factory) == 5
    assert purge_expired(factory) == 0
    assert db_session.scalar(select(func.count()).select_from(AuditEvent)) == 2


def test_purge_runs_once_per_period(monkeypatch: pytest.MonkeyPatch) -> None:
    runs = []
    monkeypatch.setattr(store_module, "purge_expired", lambda factory: runs.append(1) or 0)
    store = AuditStore()
    for _ in range(5):
        store._purge_if_due()
    assert len(runs) == 1


# --- Reading ------------------------------------------------------------------------------


def test_reading_requires_an_admin(client: TestClient, common_headers: dict[str, str]) -> None:
    assert client.get("/api/admin/audit-logs", headers=common_headers).status_code == 403
    client.cookies.clear()
    assert client.get("/api/admin/audit-logs").status_code == 401


def test_filters_and_pages(
    client: TestClient, db_session: Session, admin_user: User, admin_headers: dict[str, str]
) -> None:
    _events(db_session)  # login of the fixture
    now = datetime.now(timezone.utc)
    for number in range(5):
        _add_event(
            db_session,
            created_at=now - timedelta(minutes=number + 1),
            event_type="login_failed",
            status="failure",
            ip_address=f"203.0.113.{number}",
            actor_label="x***@example.com",
        )
    _add_event(
        db_session,
        created_at=now - timedelta(days=30),
        event_type="project_created",
        actor_user_id=admin_user.id,
        resource_type="project",
        resource_label="Obra 100% pronta",
    )

    def read(**params) -> dict:
        resp = client.get("/api/admin/audit-logs", params=params, headers=admin_headers)
        assert resp.status_code == 200, resp.text
        return resp.json()

    first = read(page_size=2)
    assert (first["total"], first["page"], first["page_size"], first["retention_days"]) == (6, 1, 2, 90)
    pages = [read(page_size=2, page=n)["items"] for n in (1, 2, 3, 4)]
    assert [len(items) for items in pages] == [2, 2, 2, 0]
    moments = [item["created_at"] for items in pages for item in items]
    assert moments == sorted(moments, reverse=True)
    assert all(moment.endswith(("Z", "+00:00")) for moment in moments)
    assert len({item["id"] for items in pages for item in items}) == 6

    assert read(days=90)["total"] == 7
    assert read(status="failure")["total"] == 5
    assert read(event_type="login_succeeded")["total"] == 1
    assert read(q="203.0.113.3")["total"] == 1
    assert read(q="X***@example")["total"] == 5
    assert read(q="100%", days=90)["total"] == 1
    assert read(q="%")["total"] == 0  # not a wildcard
    (item,) = read(q="admin teste", event_type="project_created", days=90)["items"]
    assert (item["actor_name"], item["actor_email"]) == ("Admin Teste", admin_user.email)

    for params in ({"page": 0}, {"page_size": 101}, {"days": 91}, {"status": "outro"}):
        resp = client.get("/api/admin/audit-logs", params=params, headers=admin_headers)
        assert resp.status_code == 422, params
