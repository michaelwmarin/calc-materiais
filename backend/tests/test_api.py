"""API integration tests covering health, auth/2FA, admin, projects, rooms, templates, CSV/PDF exports."""

from fastapi.testclient import TestClient
import pyotp

from app.models.user import User


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "calc-materiais-backend"


def test_auth_login_logout_revokes_token(client: TestClient, admin_user: User) -> None:
    login = client.post(
        "/api/auth/login",
        json={"email": admin_user.email, "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == admin_user.email

    logout = client.post("/api/auth/logout", headers=headers)
    assert logout.status_code == 200

    # Revoked token must fail
    me_after = client.get("/api/auth/me", headers=headers)
    assert me_after.status_code == 401


def test_two_factor_lifecycle(client: TestClient, admin_user: User, admin_headers: dict[str, str]) -> None:
    setup = client.post("/api/auth/2fa/setup", headers=admin_headers)
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    assert "<svg" in setup.json()["qr_svg"]

    totp = pyotp.TOTP(secret)
    enable = client.post("/api/auth/2fa/enable", headers=admin_headers, json={"code": totp.now()})
    assert enable.status_code == 200
    assert enable.json()["totp_enabled"] is True

    # Login now requires 2FA
    login = client.post(
        "/api/auth/login",
        json={"email": admin_user.email, "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    assert login.json()["requires_2fa"] is True
    temp_token = login.json()["temp_token"]

    verify = client.post(
        "/api/auth/verify-2fa",
        json={"temp_token": temp_token, "code": totp.now()},
    )
    assert verify.status_code == 200
    assert verify.json()["access_token"]

    # Disable 2FA
    disable = client.post(
        "/api/auth/2fa/disable",
        headers=admin_headers,
        json={"password": "AdminPass123!", "code": totp.now()},
    )
    assert disable.status_code == 200
    assert disable.json()["totp_enabled"] is False


def test_admin_user_and_smtp_management(client: TestClient, admin_headers: dict[str, str]) -> None:
    created = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "email": "eng@obra.com",
            "full_name": "Engenheira Ana",
            "password": "StrongPassword99!",
            "role": "user",
        },
    )
    assert created.status_code == 201
    uid = created.json()["id"]

    listed = client.get("/api/users", headers=admin_headers)
    assert listed.status_code == 200
    assert any(u["id"] == uid for u in listed.json())

    smtp_put = client.put(
        "/api/settings/smtp",
        headers=admin_headers,
        json={
            "host": "smtp.example.com",
            "port": 587,
            "username": "user@example.com",
            "password": "secret",
            "from_email": "noreply@calcmateriais.com",
            "use_tls": True,
        },
    )
    assert smtp_put.status_code == 200
    assert smtp_put.json()["has_password"] is True


def test_project_template_clone_and_exports(client: TestClient, admin_headers: dict[str, str]) -> None:
    tpls = client.get("/api/templates", headers=admin_headers)
    assert tpls.status_code == 200
    assert len(tpls.json()) == 3

    cloned = client.post("/api/templates/reforma-banheiro/clone", headers=admin_headers)
    assert cloned.status_code == 201
    project = cloned.json()
    project_id = project["id"]
    assert project["room_count"] == 1

    # Add technical header
    updated = client.put(
        f"/api/projects/{project_id}",
        headers=admin_headers,
        json={
            "technical_responsible": "Eng. Carlos Silva",
            "art_rrt_number": "ART-2026-004512",
            "permit_number": "ALV-9981",
            "address": "Rua das Flores, 120 - Curitiba/PR",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["art_rrt_number"] == "ART-2026-004512"

    # Shopping list with loss override
    sl = client.get(f"/api/projects/{project_id}/shopping-list?loss_override_pct=15", headers=admin_headers)
    assert sl.status_code == 200
    assert sl.json()["loss_override_pct"] == 15.0
    assert len(sl.json()["items"]) > 0
    # Additive fields: calculation memory per item and the text for WhatsApp
    memory = sl.json()["categories"][0]["items"][0]["calculation"]
    assert memory["parcels"][0]["room_name"] == project["rooms"][0]["name"]
    assert memory["parcels"][0]["loss_pct"] == 15.0
    assert sl.json()["whatsapp_text"].startswith(f"*Lista de materiais*\nObra: *{project['name']}*")

    # CSV Export
    csv_resp = client.get(f"/api/projects/{project_id}/export/csv", headers=admin_headers)
    assert csv_resp.status_code == 200
    csv_text = csv_resp.content.decode("utf-8-sig")
    assert "Eng. Carlos Silva" in csv_text
    assert "ABNT NBR 15575" in csv_text
    assert "ABNT NBR 16280" in csv_text
    assert "lata(s)" not in csv_text
    assert "galão(ões)" not in csv_text
    assert "caixa de 2,00 m²" in csv_text

    # PDF Export
    pdf_resp = client.get(f"/api/projects/{project_id}/export/pdf", headers=admin_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 1500
