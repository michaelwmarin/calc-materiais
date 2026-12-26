"""SMTP configuration storage and email delivery for password recovery."""

from email.message import EmailMessage
import smtplib
import ssl
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import decrypt_secret, encrypt_secret, is_encrypted
from app.models.setting import SystemSetting

SMTP_SETTING_KEY = "smtp_config"


def _load_stored_config(db: Session) -> dict[str, Any]:
    row = db.get(SystemSetting, SMTP_SETTING_KEY)
    return row.value if row and isinstance(row.value, dict) else {}


def _load_smtp_password(db: Session) -> str:
    """Decrypt the panel password, or fall back to SMTP_PASSWORD when none was saved."""
    stored = _load_stored_config(db)
    if "password" in stored:
        return decrypt_secret(stored["password"] or "")
    return get_settings().smtp_password


def load_smtp_config(db: Session) -> dict[str, Any]:
    """SMTP settings without the password, only whether there is one."""
    settings = get_settings()
    stored = _load_stored_config(db)
    return {
        "host": stored.get("host", settings.smtp_host),
        "port": int(stored.get("port", settings.smtp_port)),
        "username": stored.get("username", settings.smtp_user),
        "has_password": bool(stored.get("password", settings.smtp_password)),
        "from_email": stored.get("from_email", settings.smtp_from),
        "use_tls": bool(stored.get("use_tls", settings.smtp_use_tls)),
    }


def save_smtp_config(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    updated: dict[str, Any] = {
        "host": payload["host"],
        "port": int(payload["port"]),
        "username": payload["username"],
        "from_email": payload["from_email"],
        "use_tls": bool(payload["use_tls"]),
    }
    kept_password = _load_stored_config(db).get("password")
    if payload.get("password"):
        updated["password"] = encrypt_secret(payload["password"])
    elif kept_password:
        updated["password"] = (
            kept_password if is_encrypted(kept_password) else encrypt_secret(kept_password)
        )
    row = db.get(SystemSetting, SMTP_SETTING_KEY)
    if row is None:
        row = SystemSetting(key=SMTP_SETTING_KEY, value=updated)
        db.add(row)
    else:
        row.value = updated
    db.commit()
    return load_smtp_config(db)


def send_email(db: Session, to_email: str, subject: str, body: str) -> None:
    cfg = load_smtp_config(db)
    if not cfg.get("host"):
        raise RuntimeError("SMTP não configurado. Defina o servidor SMTP em Configurações.")

    password = _load_smtp_password(db) if cfg.get("username") else ""

    msg = EmailMessage()
    msg["From"] = cfg["from_email"]
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(cfg["host"], int(cfg["port"]), timeout=10) as server:
        if cfg.get("use_tls", True):
            # Without a context, smtplib accepts any certificate
            server.starttls(context=ssl.create_default_context())
        if cfg.get("username"):
            server.login(cfg["username"], password)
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
