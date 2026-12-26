"""Branding of the PDF reports: logo sanitizing, isolation between accounts, audit and PDF header."""

import io
import logging
import re
import struct
from typing import Any
import zlib

from fastapi.testclient import TestClient
from PIL import Image, PngImagePlugin
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.audit_store import audit_store
from app.core.security import hash_password
from app.models.audit_event import AuditEvent
from app.models.branding import UserBranding
from app.models.user import User
from app.services import exporter
from app.services.branding import LOGO_MAX_BYTES, InvalidLogoError, process_logo

URL = "/api/account/branding"
LOGO = f"{URL}/logo"
BRAND = {
    "company_name": "Estúdio Exemplo",
    "phone": "(00) 90000-0000",
    "email": "contato@example.com",
    "website": "www.example.com",
    "registration": "CAU A00000-0",
}
EMPTY = dict.fromkeys(BRAND) | {"has_logo": False, "logo_updated_at": None}
SECRET = b"segredo-escondido"


def _image(kind: str = "PNG", size: tuple[int, int] = (300, 100), mode: str = "RGB", **options: Any) -> bytes:
    output = io.BytesIO()
    Image.new(mode, size, options.pop("color", "red")).save(output, kind, **options)
    return output.getvalue()


def _open(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def _png_declaring(width: int, height: int) -> bytes:
    """A tiny file whose header announces huge dimensions."""

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"\0" * 1000)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


@pytest.fixture
def other_headers(client: TestClient, db_session: Session) -> dict[str, str]:
    db_session.add(
        User(email="bia@example.com", full_name="Bia Exemplo", hashed_password=hash_password("SenhaForte123!"))
    )
    db_session.commit()
    resp = client.post("/api/auth/login", json={"email": "bia@example.com", "password": "SenhaForte123!"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _upload(
    client: TestClient, headers: dict[str, str], data: bytes, content_type: str = "image/png"
) -> Any:
    return client.put(LOGO, headers={**headers, "Content-Type": content_type}, content=data)


def _project(client: TestClient, headers: dict[str, str]) -> str:
    project = client.post("/api/projects", headers=headers, json={"name": "Casa", "usage_type": "REFORMA"}).json()
    room = {
        "name": "Muro", "surface_type": "MURO", "width_m": 0.14, "length_m": 25.0, "ceiling_height_m": 1.0,
        "masonry_config": {"enabled": True}, "painting_config": {"enabled": True},
    }
    assert client.post(f"/api/projects/{project['id']}/rooms", headers=headers, json=room).status_code == 201
    return project["id"]


@pytest.fixture
def pdf_text(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Downloads a report and returns its text and whether it has an image."""
    monkeypatch.setattr("reportlab.rl_config.pageCompression", 0)

    def download(client: TestClient, headers: dict[str, str], project: str, query: str = "") -> tuple[str, bool]:
        resp = client.get(f"/api/projects/{project}/export/pdf{query}", headers=headers)
        assert resp.status_code == 200, resp.text
        assert resp.content.startswith(b"%PDF-")
        drawn = b" ".join(re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", resp.content))
        drawn = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), drawn)
        return re.sub(rb"\\(.)", rb"\1", drawn).decode("cp1252"), b"/Subtype /Image" in resp.content

    return download


# --- Logo sanitizing ---


def test_png_is_rewritten_without_metadata_and_keeps_transparency() -> None:
    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", SECRET.decode())
    data = _image(size=(1600, 400), mode="RGBA", color=(255, 0, 0, 0), pnginfo=info) + SECRET
    assert SECRET in data

    content, content_type = process_logo(data)

    image = _open(content)
    assert (content_type, image.format, image.size) == ("image/png", "PNG", (800, 200))
    assert SECRET not in content
    assert not image.info
    # The color hidden under the transparent pixels is gone too
    assert image.getpixel((0, 0)) == (0, 0, 0, 0)


def test_jpeg_loses_exif_and_comment_but_keeps_its_orientation() -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # Rotate 90 degrees to display
    exif[0x010E] = SECRET.decode()
    data = _image("JPEG", (600, 200), exif=exif, comment=SECRET) + SECRET
    assert data.count(SECRET) == 3

    content, content_type = process_logo(data)

    image = _open(content)
    assert content_type == "image/jpeg"
    assert image.size == (133, 400)
    assert SECRET not in content
    assert b"Exif" not in content
    assert not image.getexif()


@pytest.mark.parametrize(
    ("kind", "mode", "color"),
    [("PNG", "P", 0), ("PNG", "LA", (10, 255)), ("PNG", "1", 0), ("PNG", "I;16", 5000), ("JPEG", "L", 20), ("JPEG", "CMYK", (0, 0, 0, 255))],
)
def test_every_color_mode_is_accepted(kind: str, mode: str, color: Any) -> None:
    content, _ = process_logo(_image(kind, (50, 40), mode, color=color))
    image = _open(content)
    assert image.size == (50, 40)
    assert max(image.convert("RGB").getpixel((20, 20))) < 60


@pytest.mark.parametrize(
    "data",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b"<!doctype html><script>alert(1)</script>",
        _image("GIF"),
        _image("WEBP"),
        b"",
        b"\x89PNG\r\n\x1a\n<script>alert(1)</script>",
        _image()[:-40],
        _image("JPEG")[:300],
    ],
    ids=["svg", "html", "gif", "webp", "empty", "html-with-png-signature", "cut-png", "cut-jpeg"],
)
def test_other_formats_and_broken_images_are_refused(data: bytes) -> None:
    with pytest.raises(InvalidLogoError):
        process_logo(data)


@pytest.mark.parametrize("size", [(50_000, 50_000), (30_000, 30_000), (9_000, 10), (5_000, 4_000)])
def test_excessive_dimensions_are_refused_before_decoding(
    size: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "PIL.ImageFile.ImageFile.load", lambda self: pytest.fail("the pixels should not be decoded")
    )
    with pytest.raises(InvalidLogoError, match="dimensões"):
        process_logo(_png_declaring(*size))


# --- Routes ---


def test_profile_starts_empty_and_is_saved(client: TestClient, admin_headers: dict[str, str]) -> None:
    assert client.get(URL, headers=admin_headers).json() == EMPTY
    messy = BRAND | {"company_name": "  Estúdio \n Exemplo\x00 "}
    saved = client.put(URL, headers=admin_headers, json=messy)
    assert saved.status_code == 200
    assert saved.json() == EMPTY | BRAND
    assert client.get(URL, headers=admin_headers).json() == EMPTY | BRAND
    # Blank clears the field
    assert client.put(URL, headers=admin_headers, json=BRAND | {"phone": " "}).json()["phone"] is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("company_name", "x" * 121),
        ("phone", "<b>11999990000</b>"),
        ("phone", "1234"),
        ("email", "contato"),
        ("website", "javascript:alert(1)"),
        ("website", "file:///etc/passwd"),
        ("website", "exemplo"),
        ("registration", "x" * 61),
    ],
)
def test_invalid_contact_is_refused(
    client: TestClient, admin_headers: dict[str, str], field: str, value: str
) -> None:
    assert client.put(URL, headers=admin_headers, json={field: value}).status_code == 422
    assert client.get(URL, headers=admin_headers).json() == EMPTY


def test_logo_is_uploaded_served_and_removed(client: TestClient, admin_headers: dict[str, str]) -> None:
    assert client.get(LOGO, headers=admin_headers).status_code == 404
    client.put(URL, headers=admin_headers, json=BRAND)

    resp = _upload(client, admin_headers, _image("JPEG"), "image/jpeg")
    assert resp.status_code == 200
    assert resp.json()["has_logo"] is True
    assert resp.json()["company_name"] == BRAND["company_name"]
    assert "logo_bytes" not in resp.json()

    logo = client.get(LOGO, headers=admin_headers)
    assert logo.headers["content-type"] == "image/jpeg"
    assert logo.headers["x-content-type-options"] == "nosniff"
    assert logo.headers["cache-control"] == "private, max-age=0, must-revalidate"
    assert _open(logo.content).size == (300, 100)
    same = client.get(LOGO, headers={**admin_headers, "If-None-Match": logo.headers["etag"]})
    assert (same.status_code, same.content) == (304, b"")

    # The stored type follows the content, not the header
    assert _upload(client, admin_headers, _image("PNG"), "image/jpeg").status_code == 200
    changed = client.get(LOGO, headers={**admin_headers, "If-None-Match": logo.headers["etag"]})
    assert (changed.status_code, changed.headers["content-type"]) == (200, "image/png")

    removed = client.delete(LOGO, headers=admin_headers)
    assert removed.json() == EMPTY | BRAND
    assert client.get(LOGO, headers=admin_headers).status_code == 404
    assert client.delete(LOGO, headers=admin_headers).status_code == 404


def test_refused_uploads_keep_the_current_logo(client: TestClient, admin_headers: dict[str, str]) -> None:
    _upload(client, admin_headers, _image())
    current = client.get(LOGO, headers=admin_headers).content
    svg = b"<svg xmlns='http://www.w3.org/2000/svg'/>"
    too_big = _image() + b"\0" * LOGO_MAX_BYTES

    assert _upload(client, admin_headers, svg, "image/svg+xml").status_code == 415
    assert _upload(client, admin_headers, b"{}", "application/json").status_code == 415
    assert _upload(client, admin_headers, svg).status_code == 422
    assert _upload(client, admin_headers, _png_declaring(50_000, 50_000)).status_code == 422
    assert _upload(client, admin_headers, too_big).status_code == 413
    # Without Content-Length the limit is applied while reading
    chunked = client.put(
        LOGO, headers={**admin_headers, "Content-Type": "image/png"}, content=(too_big[i : i + 65536] for i in range(0, len(too_big), 65536))
    )
    assert chunked.status_code == 413
    assert client.get(LOGO, headers=admin_headers).content == current


def test_largest_accepted_file(client: TestClient, admin_headers: dict[str, str]) -> None:
    data = _image()
    assert _upload(client, admin_headers, data + b"\0" * (LOGO_MAX_BYTES - len(data))).status_code == 200


def test_session_is_required_and_foreign_origin_is_blocked(client: TestClient, admin_user: User) -> None:
    for method, path in [("GET", URL), ("PUT", URL), ("GET", LOGO), ("PUT", LOGO), ("DELETE", LOGO)]:
        assert client.request(method, path).status_code == 401
        if method != "GET":
            origin = {"Origin": "https://origem-estranha.example"}
            assert client.request(method, path, headers=origin).status_code == 403


def test_accounts_only_reach_their_own_brand(
    client: TestClient, admin_headers: dict[str, str], other_headers: dict[str, str], pdf_text: Any
) -> None:
    client.put(URL, headers=admin_headers, json=BRAND)
    _upload(client, admin_headers, _image())
    assert client.get(URL, headers=other_headers).json() == EMPTY
    assert client.get(LOGO, headers=other_headers).status_code == 404
    assert client.delete(LOGO, headers=other_headers).status_code == 404

    client.put(URL, headers=other_headers, json={"company_name": "Obras da Bia"})
    assert client.get(URL, headers=admin_headers).json()["company_name"] == BRAND["company_name"]
    assert client.get(LOGO, headers=admin_headers).status_code == 200

    # The report carries the owner's brand, also when an administrator downloads it
    project = _project(client, other_headers)
    shown, has_image = pdf_text(client, admin_headers, project)
    assert "Obras da Bia" in shown
    assert BRAND["company_name"] not in shown
    assert not has_image
    own = _project(client, admin_headers)
    assert client.get(f"/api/projects/{own}/export/pdf", headers=other_headers).status_code in (403, 404)


def test_brand_goes_away_with_the_account(
    client: TestClient, admin_headers: dict[str, str], other_headers: dict[str, str], db_session: Session
) -> None:
    db_session.execute(text("PRAGMA foreign_keys=ON"))
    _upload(client, other_headers, _image())
    _upload(client, admin_headers, _image())
    other = db_session.scalar(select(User.id).where(User.email == "bia@example.com"))
    assert client.delete(f"/api/users/{other}", headers=admin_headers).status_code == 204
    owners = db_session.scalars(select(UserBranding.user_id)).all()
    assert len(owners) == 1
    assert other not in owners


def test_changes_are_audited_without_the_image(
    client: TestClient, admin_headers: dict[str, str], admin_user: User, db_session: Session
) -> None:
    client.put(URL, headers=admin_headers, json={"company_name": "Estúdio", "phone": "(00) 90000-0000"})
    client.put(URL, headers=admin_headers, json={"company_name": "Estúdio", "phone": "(00) 90000-0000"})
    _upload(client, admin_headers, _image())
    _upload(client, admin_headers, b"<svg/>")
    client.delete(LOGO, headers=admin_headers)
    audit_store.drain()
    events = db_session.scalars(
        select(AuditEvent).where(AuditEvent.event_type.startswith("branding")).order_by(AuditEvent.created_at)
    ).all()
    assert [e.event_type for e in events] == ["branding_updated", "branding_logo_updated", "branding_logo_removed"]
    assert {e.actor_user_id for e in events} == {admin_user.id}
    assert events[0].details == {"fields": "company_name,phone"}
    assert set(events[1].details) == {"format", "size"}
    assert events[1].details["format"] == "image/png"
    assert events[2].details is None


# --- Report ---


def test_report_without_brand_is_unchanged(
    client: TestClient, admin_headers: dict[str, str], pdf_text: Any, db_session: Session
) -> None:
    project = _project(client, admin_headers)
    before, has_image = pdf_text(client, admin_headers, project)
    assert not has_image
    # A saved profile with nothing filled in adds nothing either
    client.put(URL, headers=admin_headers, json={})
    assert db_session.scalar(select(func.count()).select_from(UserBranding)) == 1
    after, _ = pdf_text(client, admin_headers, project)
    strip = re.compile(r"Emitido em.*?\d\d:\d\d")
    assert strip.sub("", after) == strip.sub("", before)


@pytest.mark.parametrize("kind", ["PNG", "JPEG"])
@pytest.mark.parametrize("query", ["", "?stage=ALVENARIA"])
def test_report_shows_the_brand_and_keeps_the_rest(
    client: TestClient, admin_headers: dict[str, str], pdf_text: Any, kind: str, query: str
) -> None:
    client.put(URL, headers=admin_headers, json=BRAND)
    data = _image(kind, mode="RGBA" if kind == "PNG" else "RGB")
    assert _upload(client, admin_headers, data).status_code == 200
    shown, has_image = pdf_text(client, admin_headers, _project(client, admin_headers), query)
    assert has_image
    for expected in [*BRAND.values(), "Quantitativo e Lista de Compras", "Casa", "AVISO NORMATIVO", "CalcMateriais (CalcObra)"]:
        assert expected in shown
    assert ("Pintura" in shown) is (query == "")


def test_long_names_and_markup_are_drawn_as_text(
    client: TestClient, admin_headers: dict[str, str], pdf_text: Any
) -> None:
    name = "<b>Escritório</b> & " + "W" * 100
    body = {"company_name": name, "website": "www." + "a" * 140 + ".com"}
    assert client.put(URL, headers=admin_headers, json=body).status_code == 200
    _upload(client, admin_headers, _image(size=(100, 400)))
    shown, has_image = pdf_text(client, admin_headers, _project(client, admin_headers))
    assert has_image
    # ReportLab draws the pieces around the symbols apart
    assert "<b>Escritório</b>&" in shown.replace(" ", "")


@pytest.mark.parametrize("damaged", [b"nada", _image()[:-40], _image("JPEG")[:400]])
def test_damaged_logo_is_left_out_of_the_report(
    client: TestClient,
    admin_headers: dict[str, str],
    pdf_text: Any,
    db_session: Session,
    caplog: pytest.LogCaptureFixture,
    damaged: bytes,
) -> None:
    client.put(URL, headers=admin_headers, json=BRAND)
    _upload(client, admin_headers, _image())
    db_session.scalars(select(UserBranding)).one().logo_bytes = damaged
    db_session.commit()
    logging.getLogger("calcmateriais").propagate = True
    shown, has_image = pdf_text(client, admin_headers, _project(client, admin_headers))
    assert not has_image
    assert BRAND["company_name"] in shown
    assert "Logo ignorada no PDF" in caplog.text


def test_failure_while_drawing_the_logo_does_not_prevent_the_report(
    client: TestClient, admin_headers: dict[str, str], pdf_text: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _upload(client, admin_headers, _image())

    def fail(*_: object) -> None:
        raise OSError("sem suporte")

    monkeypatch.setattr(exporter.Image, "draw", fail)
    shown, has_image = pdf_text(client, admin_headers, _project(client, admin_headers))
    assert not has_image
    assert "Lista de Compras" in shown


def test_report_works_before_the_migration(
    client: TestClient, admin_headers: dict[str, str], pdf_text: Any, db_session: Session
) -> None:
    project = _project(client, admin_headers)
    db_session.execute(text("DROP TABLE user_branding"))
    db_session.commit()
    shown, _ = pdf_text(client, admin_headers, project)
    assert "Lista de Compras" in shown
