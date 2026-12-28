"""Quick calculator without an account: flag, figures, no database, limits and refused requests."""

from collections.abc import Iterator
import json
import logging
import re

from fastapi.testclient import TestClient
import pytest
import redis
from sqlalchemy import event, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core import rate_limit
from app.core.audit_store import audit_store
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.redis import SessionStore, StoreUnavailableError, get_session_store
from app.models.audit_event import AuditEvent
from app.models.project import Project
from app.models.room import Room
from app.schemas.room import RoomCreate
from app.services.comparison import calculate_room_list

URL = "/api/public/calculate"
MAX = rate_limit.PUBLIC_CALCULATOR.max_hits

PLAIN = {
    "name": "Sala",
    "width_m": 4,
    "length_m": 5,
    "ceiling_height_m": 2.7,
    "openings_area_m2": 3.2,
    "masonry_config": {"enabled": True},
    "plaster_config": {"enabled": True, "contrapiso": {"enabled": True}},
    "tiling_config": {"enabled": True, "wall_enabled": True},
    "painting_config": {"enabled": True},
}
FULL = {
    **PLAIN,
    "extras_config": {
        "openings": [
            {"kind": "porta", "width_m": 0.8, "height_m": 2.1, "quantity": 1, "wall": "INFERIOR", "offset_m": 0.5},
            {"kind": "janela", "width_m": 1.5, "height_m": 1.2, "quantity": 2},
        ],
        "finishes": {
            "enabled": True,
            "baseboard": {"enabled": True, "unit": "BARRA"},
            "threshold": {"enabled": True},
            "sill": {"enabled": True},
        },
        "waterproofing": {"enabled": True, "reinforcement_enabled": True, "protection": {"enabled": True}},
        "drywall_ceiling": {
            "enabled": True,
            "joiners_enabled": True,
            "metal_screws_enabled": True,
            "anchors_enabled": True,
            "insulation_enabled": True,
        },
        "drywall_wall": {"enabled": True, "source": "MANUAL", "manual_length_m": 3, "insulation_enabled": True},
    },
}
WALL = {
    "name": "Divisória",
    "surface_type": "MURO",
    "length_m": 10,
    "ceiling_height_m": 2.7,
    "extras_config": {"drywall_wall": {"enabled": True}},
}


@pytest.fixture()
def calculator_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "public_calculator_enabled", True)


@pytest.fixture()
def low_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.api.routes.public.PUBLIC_CALCULATOR", rate_limit.Limit("public-calculator", 2, 600))


@pytest.fixture()
def statements(client: TestClient) -> Iterator[list[str]]:
    """Every SQL statement sent by any engine during the test."""
    seen: list[str] = []

    def record(_conn, _cursor, statement, *_) -> None:
        seen.append(statement)

    event.listen(Engine, "before_cursor_execute", record)
    yield seen
    event.remove(Engine, "before_cursor_execute", record)


def post(client: TestClient, body: object, ip: str = "203.0.113.1"):
    return client.post(URL, json=body, headers={"X-Forwarded-For": ip})


# --- Flag ------------------------------------------------------------------------------


def test_flag_reads_environment_and_defaults_to_false(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PUBLIC_CALCULATOR_ENABLED", raising=False)
    assert Settings(_env_file=None).public_calculator_enabled is False
    monkeypatch.setenv("PUBLIC_CALCULATOR_ENABLED", "true")
    assert Settings(_env_file=None).public_calculator_enabled is True


@pytest.mark.parametrize("content", [json.dumps(PLAIN), "{", "x" * 70_000])
def test_turned_off_is_404_whatever_the_body(client: TestClient, content: str) -> None:
    assert client.get("/api/auth/config").json()["public_calculator_enabled"] is False
    res = client.post(URL, content=content, headers={"Content-Type": "application/json"})
    assert (res.status_code, res.json()) == (404, {"detail": "Not Found"})
    assert get_session_store().get_count("limit:public-calculator:unknown") == 0


def test_config_when_on(client: TestClient, calculator_on: None) -> None:
    config = client.get("/api/auth/config").json()
    assert config["public_calculator_enabled"] is True
    assert config["allow_public_registration"] is False


# --- Figures ---------------------------------------------------------------------------


@pytest.mark.parametrize("room", [PLAIN, FULL, WALL], ids=["plain", "full", "wall"])
def test_same_figures_as_the_shopping_list(client: TestClient, calculator_on: None, room: dict) -> None:
    res = post(client, room)
    assert res.status_code == 200, res.text
    body = res.json()
    expected = calculate_room_list(RoomCreate(**room))
    got = [(s["stage"], i["material"], i["specification"], i["quantity"], i["unit"], i["packaging_note"])
           for s in body["stages"] for i in s["items"]]
    assert got == [
        (i.stage, i.material, i.specification, i.quantity, i.unit, i.packaging_note) for i in expected.items
    ]
    assert [s["stage"] for s in body["stages"]] == [s.stage for s in expected.stages]
    assert body["item_count"] == len(expected.items) > 0
    assert body["room"]["wall_area_m2"] == expected.total_wall_area_m2
    assert body["room"]["floor_area_m2"] == expected.total_floor_area_m2
    assert all(i["formula"] and i["rounding"] for s in body["stages"] for i in s["items"])


def test_full_room_reaches_every_module(client: TestClient, calculator_on: None) -> None:
    body = post(client, FULL).json()
    assert [s["stage"] for s in body["stages"]] == [
        "ALVENARIA", "REVESTIMENTO_BASE", "IMPERMEABILIZACAO", "PISOS_AZULEJOS", "FORRO_DRYWALL",
        "RODAPES_SOLEIRAS", "PINTURA",
    ]
    names = " | ".join(i["material"] for s in body["stages"] for i in s["items"])
    for material in ("Tela", "Montante", "União F530", "Lã de vidro"):
        assert material in names
    # The list of openings replaces the manual figure: 0.8 × 2.1 + 2 × 1.5 × 1.2
    assert body["room"]["openings_area_m2"] == 5.28


def test_texts_speak_of_the_room_and_nothing_internal_leaks(client: TestClient, calculator_on: None) -> None:
    text = post(client, FULL).text
    body = json.loads(text)
    assert not re.search(r"\bobra\b", text, re.IGNORECASE)
    assert "\nCômodo: *Sala*" in body["whatsapp_text"]
    assert body["cement_note"].startswith("Cimento do cômodo") and body["cement_note"] in body["whatsapp_text"]
    assert "Não substitui projeto" in body["disclaimer"]
    for word in ("item_key", "project", "room_id", '"id"', "packages", "/api"):
        assert word not in text


def test_nothing_to_buy(client: TestClient, calculator_on: None) -> None:
    body = post(client, {"name": "Vazio", "width_m": 2, "length_m": 2}).json()
    assert (body["stages"], body["item_count"], body["whatsapp_text"]) == ([], 0, None)


# --- No session and no database --------------------------------------------------------


def test_never_touches_the_database(
    client: TestClient,
    db_session: Session,
    calculator_on: None,
    low_limit: None,
    statements: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden(*_: object) -> None:
        raise AssertionError("the public calculator used the database")

    client.app.dependency_overrides[get_db] = forbidden
    monkeypatch.setattr(audit_store, "enqueue", forbidden)
    codes = [post(client, body).status_code for body in (FULL, {"length_m": -1}, FULL)]
    assert codes == [200, 422, 429]
    assert statements == []
    assert client.cookies.get("calcmateriais_session") is None
    for model in (Project, Room, AuditEvent):
        assert db_session.scalar(select(func.count()).select_from(model)) == 0


def test_ignores_an_invalid_session(client: TestClient, calculator_on: None) -> None:
    res = client.post(URL, json=PLAIN, headers={"Authorization": "Bearer lixo"})
    assert res.status_code == 200


# --- Refused requests ------------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        [PLAIN, PLAIN],
        {"rooms": [PLAIN, PLAIN]},
        {**PLAIN, "rooms": [PLAIN]},
        {**PLAIN, "project_id": "1"},
        {**PLAIN, "id": "1"},
        {},
        "texto",
        {**PLAIN, "name": "  "},
        {**PLAIN, "length_m": 0},
        {**PLAIN, "length_m": -3},
        {**PLAIN, "length_m": 501},
        {**PLAIN, "ceiling_height_m": 31},
        {**PLAIN, "length_m": "NaN"},
        {**PLAIN, "openings_area_m2": "Infinity"},
        {**PLAIN, "masonry_config": {"enabled": True, "loss_pct": "nan"}},
        {**PLAIN, "surface_type": "TELHADO"},
        {**PLAIN, "extras_config": {"openings": [{"kind": "porta", "width_m": 1, "height_m": 2}] * 31}},
        {**PLAIN, "extras_config": {"drywall_wall": {"enabled": True, "stud_spacing_cm": 0}}},
    ],
)
def test_invalid_rooms_are_422(client: TestClient, calculator_on: None, body: object) -> None:
    res = post(client, body)
    assert res.status_code == 422, res.text
    assert all(set(error) == {"type", "loc", "msg"} for error in res.json()["detail"])


@pytest.mark.parametrize("content", ["", "null", "{", "[" * 60_000, '{"length_m": NaN, "name": "x"}', b"\xff\xfe", '{"a":1}{}'])
def test_broken_json_is_422(client: TestClient, calculator_on: None, content: str | bytes) -> None:
    res = client.post(URL, content=content, headers={"Content-Type": "application/json"})
    assert res.status_code == 422, res.text


def test_own_messages_are_kept_for_the_screen(client: TestClient, calculator_on: None) -> None:
    opening = {"kind": "porta", "width_m": 3, "height_m": 2, "wall": "INFERIOR", "offset_m": 2}
    detail = post(client, {**PLAIN, "extras_config": {"openings": [opening]}}).json()["detail"]
    assert detail[0]["msg"].startswith("Value error, Porta 1")


@pytest.mark.parametrize("content_type", ["text/plain", "application/x-www-form-urlencoded", "multipart/form-data", ""])
def test_only_json(client: TestClient, calculator_on: None, content_type: str) -> None:
    res = client.post(URL, content=json.dumps(PLAIN), headers={"Content-Type": content_type})
    assert res.status_code == 415


def test_accepts_the_charset(client: TestClient, calculator_on: None) -> None:
    headers = {"Content-Type": "Application/JSON; charset=utf-8"}
    assert client.post(URL, content=json.dumps(PLAIN), headers=headers).status_code == 200


def test_body_limit(client: TestClient, calculator_on: None) -> None:
    def padded(size: int) -> bytes:
        text = json.dumps(PLAIN).encode()
        return text + b" " * (size - len(text))

    headers = {"Content-Type": "application/json"}
    assert client.post(URL, content=padded(64 * 1024), headers=headers).status_code == 200
    assert client.post(URL, content=padded(64 * 1024 + 1), headers=headers).status_code == 413
    # Without a declared size
    chunks = (padded(70_000)[i : i + 1000] for i in range(0, 70_000, 1000))
    assert client.post(URL, content=chunks, headers=headers).status_code == 413


def test_an_unexpected_failure_tells_nothing(
    client: TestClient, calculator_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_: object) -> None:
        raise RuntimeError("postgresql://segredo")

    monkeypatch.setattr("app.api.routes.public.calculate_public_room", broken)
    res = post(client, PLAIN)
    assert res.status_code == 500
    assert res.json() == {"detail": "Não foi possível calcular. Tente de novo."}


def test_other_sites_are_refused(client: TestClient, calculator_on: None) -> None:
    res = client.post(URL, json=PLAIN, headers={"Origin": "https://outro.example"})
    assert res.status_code == 403


def test_only_post(client: TestClient, calculator_on: None) -> None:
    assert client.get(URL).status_code == 405


# --- Limit -----------------------------------------------------------------------------


def test_sixty_requests_in_ten_minutes(client: TestClient, calculator_on: None, caplog: pytest.LogCaptureFixture) -> None:
    assert (MAX, rate_limit.PUBLIC_CALCULATOR.window_seconds) == (60, 600)
    small = {"name": "x", "length_m": 1}
    assert {post(client, small).status_code for _ in range(MAX)} == {200}
    with caplog.at_level(logging.WARNING, logger="calcmateriais.security"):
        blocked = [post(client, small) for _ in range(3)]
    assert [res.status_code for res in blocked] == [429] * 3
    assert all(590 <= int(res.headers["retry-after"]) <= 600 for res in blocked)
    assert "Aguarde" in blocked[0].json()["detail"]
    assert len(caplog.records) == 1
    assert post(client, small, ip="203.0.113.2").status_code == 200


def test_ipv6_shares_the_quota_of_its_64(client: TestClient, calculator_on: None, low_limit: None) -> None:
    ips = ("2001:db8:1:1::1", "2001:db8:1:1:ffff::2", "2001:db8:1:1::3", "2001:db8:1:2::1")
    assert [post(client, PLAIN, ip=ip).status_code for ip in ips] == [200, 200, 429, 200]


def test_only_the_address_written_by_the_proxy_counts(client: TestClient, calculator_on: None, low_limit: None) -> None:
    ips = [f"198.51.100.{i}, 203.0.113.9" for i in range(3)]
    assert [post(client, PLAIN, ip=ip).status_code for ip in ips] == [200, 200, 429]


def test_invalid_requests_use_the_quota(client: TestClient, calculator_on: None, low_limit: None) -> None:
    assert [post(client, body).status_code for body in ({}, {}, PLAIN)] == [422, 422, 429]


def test_the_quota_comes_back(
    client: TestClient, calculator_on: None, low_limit: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    codes = [post(client, PLAIN).status_code for _ in range(4)]
    counters = get_session_store()._memory_counters
    counters.update({key: (count, 0.0) for key, (count, _) in counters.items()})
    assert [*codes, post(client, PLAIN).status_code] == [200, 200, 429, 429, 200]


def test_without_redis_it_answers_503(
    client: TestClient, calculator_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SessionStore("redis://127.0.0.1:1/0")
    monkeypatch.setattr("app.core.rate_limit.get_session_store", lambda: store)
    res = post(client, PLAIN)
    assert res.status_code == 503
    assert "temporariamente indisponível" in res.json()["detail"]


def test_seconds_left_with_redis(monkeypatch: pytest.MonkeyPatch) -> None:
    store = SessionStore("redis://127.0.0.1:1/0")
    for ttl, expected in ((321, 321), (-2, 1), (0, 1)):
        monkeypatch.setattr(store._client, "ttl", lambda _key, value=ttl: value)
        assert store.seconds_left("x") == expected

    def down(_key: str) -> int:
        raise redis.ConnectionError

    monkeypatch.setattr(store._client, "ttl", down)
    with pytest.raises(StoreUnavailableError):
        store.seconds_left("x")


# --- What stays closed -----------------------------------------------------------------


def test_private_routes_stay_private(client: TestClient, calculator_on: None) -> None:
    for path in ("/api/projects", "/api/projects/1/shopping-list", "/api/templates/rooms", "/api/admin/audit-logs"):
        assert client.get(path).status_code == 401
    assert client.post("/api/projects/1/compare", json={"a": PLAIN, "b": PLAIN}).status_code == 401
    foreign = {"Origin": "https://outro.example"}
    assert client.post("/api/projects", json={}, headers=foreign).status_code == 403
