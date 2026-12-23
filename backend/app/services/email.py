"""SMTP configuration storage and email delivery for password recovery."""

from email.message import EmailMessage
import smtplib
from typing import Any
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.setting import SystemSetting

SMTP_SETTING_KEY = "smtp_config"


def load_smtp_config(db: Session) -> dict[str, Any]:
    settings = get_settings()
    row = db.get(SystemSetting, SMTP_SETTING_KEY)
    stored = row.value if row and isinstance(row.value, dict) else {}
    return {
        "host": stored.get("host", settings.smtp_host),
        "port": int(stored.get("port", settings.smtp_port)),
        "username": stored.get("username", settings.smtp_user),
        "password": stored.get("password", settings.smtp_password),
        "from_email": stored.get("from_email", settings.smtp_from),
        "use_tls": bool(stored.get("use_tls", settings.smtp_use_tls)),
    }


def save_smtp_config(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    existing = load_smtp_config(db)
    updated = {
        "host": payload["host"],
        "port": int(payload["port"]),
        "username": payload["username"],
        "password": (
            payload["password"]
            if payload.get("password") not in (None, "")
            else existing.get("password", "")
        ),
        "from_email": payload["from_email"],
        "use_tls": bool(payload["use_tls"]),
    }
    row = db.get(SystemSetting, SMTP_SETTING_KEY)
    if row is None:
        row = SystemSetting(key=SMTP_SETTING_KEY, value=updated)
        db.add(row)
    else:
        row.value = updated
    db.commit()
    return updated


def send_email(db: Session, to_email: str, subject: str, body: str) -> None:
    cfg = load_smtp_config(db)
    if not cfg.get("host"):
        raise RuntimeError("SMTP não configurado. Defina o servidor SMTP em Configurações.")

    msg = EmailMessage()
    msg["From"] = cfg["from_email"]
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(cfg["host"], int(cfg["port"]), timeout=10) as server:
        if cfg.get("use_tls", True):
            server.starttls()
        if cfg.get("username"):
            server.login(cfg["username"], cfg.get("password", ""))
        server.send_message(msg)


def send_password_reset_email(db: Session, to_email: str, reset_link: str) -> bool:
    cfg = load_smtp_config(db)
    if not cfg.get("host"):
        return False
    subject = "CalcMateriais — Redefinição de senha"
    body = (
        "Você solicitou a redefinição da sua senha no CalcMateriais.\n\n"
        f"Acesse o link abaixo (válido por 60 minutos):\n{reset_link}\n\n"
        "Se você não solicitou esta alteração, ignore este e-mail."
    )
    send_email(db, to_email=to_email, subject=subject, body=body)
    return True
