"""Admin SMTP configuration routes."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.audit import audit
from app.core.database import get_db
from app.models.user import User
from app.schemas.setting import SmtpSettingsIn, SmtpSettingsOut, SmtpTestRequest
from app.services.email import load_smtp_config, save_smtp_config, send_email

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/smtp", response_model=SmtpSettingsOut)
def get_smtp_settings(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SmtpSettingsOut:
    cfg = load_smtp_config(db)
    return SmtpSettingsOut(
        host=cfg["host"],
        port=cfg["port"],
        username=cfg["username"],
        has_password=cfg["has_password"],
        from_email=cfg["from_email"],
        use_tls=cfg["use_tls"],
    )


@router.put("/smtp", response_model=SmtpSettingsOut)
def update_smtp_settings(
    payload: SmtpSettingsIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SmtpSettingsOut:
    cfg = save_smtp_config(db, payload.model_dump())
    audit("smtp_updated", request, admin=admin.id)
    return SmtpSettingsOut(
        host=cfg["host"],
        port=cfg["port"],
        username=cfg["username"],
        has_password=cfg["has_password"],
        from_email=cfg["from_email"],
        use_tls=cfg["use_tls"],
    )


@router.post("/smtp/test")
def test_smtp_settings(
    payload: SmtpTestRequest,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    try:
        send_email(
            db,
            to_email=payload.to_email,
            subject="CalcMateriais — Teste de SMTP",
            body="E-mail de teste enviado com sucesso pelo CalcMateriais (suíte CalcObra).",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Falha ao enviar e-mail de teste: {exc}",
        ) from exc
    return {"message": f"E-mail de teste enviado para {payload.to_email}."}
