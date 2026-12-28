"""Admin settings of the instance: SMTP, legal texts and public sign-up."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.audit import audit
from app.core.database import get_db
from app.models.legal import LEGAL_SETTINGS_ID, LegalSettings
from app.models.user import User
from app.schemas.instance import RegistrationSettingsOut, RegistrationSettingsUpdate
from app.schemas.legal import LegalPreset, LegalSaved, LegalSettingsOut, LegalSettingsUpdate
from app.schemas.setting import SmtpSettingsIn, SmtpSettingsOut, SmtpTestRequest
from app.services.email import load_smtp_config, save_smtp_config, send_email
from app.services.instance import registration_settings, save_registration
from app.services.legal import effective_metadata, legal_defaults, save_legal_settings
from app.services.legal_preset import OPEN_SOURCE_OPERATOR, OPEN_SOURCE_PRIVACY, OPEN_SOURCE_TERMS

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


def _legal_settings(db: Session) -> LegalSettingsOut:
    row = db.get(LegalSettings, LEGAL_SETTINGS_ID)
    return LegalSettingsOut(
        saved=LegalSaved.model_validate(row) if row else LegalSaved(),
        defaults=legal_defaults(),
        effective=effective_metadata(db),
        updated_at=row.updated_at if row else None,
        open_source_preset=LegalPreset(
            operator_name=OPEN_SOURCE_OPERATOR,
            document="",
            terms_body=OPEN_SOURCE_TERMS,
            privacy_body=OPEN_SOURCE_PRIVACY,
        ),
    )


@router.get("/legal", response_model=LegalSettingsOut)
def get_legal_settings(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> LegalSettingsOut:
    return _legal_settings(db)


@router.put("/legal", response_model=LegalSettingsOut)
def update_legal_settings(
    payload: LegalSettingsUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> LegalSettingsOut:
    admin_id = admin.id
    changed = save_legal_settings(db, payload, admin_id)
    result = _legal_settings(db)
    if changed:
        # Which fields, never their content
        audit(
            "legal_settings_updated",
            request,
            admin=admin_id,
            fields=",".join(changed),
            terms_version=result.effective.legal_version,
        )
    return result


@router.get("/registration", response_model=RegistrationSettingsOut)
def get_registration_settings(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> RegistrationSettingsOut:
    return registration_settings(db)


@router.put("/registration", response_model=RegistrationSettingsOut)
def update_registration_settings(
    payload: RegistrationSettingsUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> RegistrationSettingsOut:
    admin_id = admin.id
    changed = save_registration(db, payload.public_registration_enabled, admin_id)
    result = registration_settings(db)
    if changed:
        audit(
            "instance_settings_updated",
            request,
            admin=admin_id,
            public_registration="on" if result.effective else "off",
            source="server" if result.saved is None else "panel",
        )
    return result
