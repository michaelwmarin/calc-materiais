"""Branding of the signed-in user, shown in the PDF reports of their projects.

There is no user id in the paths: each account only reaches its own brand.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.audit import audit
from app.core.database import get_db
from app.models.branding import UserBranding
from app.models.user import User
from app.schemas.branding import BrandingOut, BrandingUpdate
from app.services.branding import LOGO_MAX_BYTES, InvalidLogoError, process_logo

router = APIRouter(prefix="/api/account/branding", tags=["branding"])

LOGO_CACHE = "private, max-age=0, must-revalidate"


def _serialize(branding: UserBranding | None) -> BrandingOut:
    if branding is None:
        return BrandingOut()
    out = BrandingOut.model_validate(branding)
    out.has_logo = branding.logo_content_type is not None
    return out


def _get_for_update(db: Session, user: User) -> UserBranding:
    """The user's brand, created on first use. The account row is the lock: the brand may not exist yet."""
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    branding = db.get(UserBranding, user.id, populate_existing=True)
    if branding is None:
        branding = UserBranding(user_id=user.id)
        db.add(branding)
    return branding


async def _read_logo(request: Request, _: User = Depends(get_current_user)) -> bytes:
    """Raw image of the request body, never holding more than the limit in memory."""
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type not in ("image/png", "image/jpeg"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Envie a logo em PNG ou JPEG."
        )
    too_large = HTTPException(status_code=413, detail="A logo deve ter no máximo 1 MB.")
    declared = request.headers.get("content-length", "")
    if declared.isdecimal() and int(declared) > LOGO_MAX_BYTES:
        raise too_large
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > LOGO_MAX_BYTES:
            raise too_large
        data += chunk
    return bytes(data)


@router.get("", response_model=BrandingOut)
def get_branding(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> BrandingOut:
    return _serialize(db.get(UserBranding, current_user.id))


@router.put("", response_model=BrandingOut)
def update_branding(
    payload: BrandingUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BrandingOut:
    branding = _get_for_update(db, current_user)
    changed = [name for name, value in payload.model_dump().items() if getattr(branding, name) != value]
    for name in changed:
        setattr(branding, name, getattr(payload, name))
    db.commit()
    if changed:
        audit("branding_updated", request, user=current_user.id, fields=",".join(changed))
    return _serialize(branding)


@router.get("/logo")
def get_logo(
    request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    branding = db.get(UserBranding, current_user.id)
    if branding is None or branding.logo_updated_at is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nenhuma logo cadastrada.")
    etag = f'"{current_user.id}-{int(branding.logo_updated_at.timestamp() * 1_000_000)}"'
    headers = {"Cache-Control": LOGO_CACHE, "ETag": etag, "X-Content-Type-Options": "nosniff"}
    if etag in request.headers.get("if-none-match", ""):
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(content=branding.logo_bytes, media_type=branding.logo_content_type, headers=headers)


@router.put("/logo", response_model=BrandingOut)
def upload_logo(
    request: Request,
    data: bytes = Depends(_read_logo),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BrandingOut:
    try:
        content, content_type = process_logo(data)
    except InvalidLogoError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    branding = _get_for_update(db, current_user)
    branding.logo_bytes = content
    branding.logo_content_type = content_type
    branding.logo_updated_at = datetime.now(timezone.utc)
    db.commit()
    audit("branding_logo_updated", request, user=current_user.id, format=content_type, size=len(content))
    return _serialize(branding)


@router.delete("/logo", response_model=BrandingOut)
def delete_logo(
    request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> BrandingOut:
    branding = db.get(UserBranding, current_user.id)
    if branding is None or branding.logo_content_type is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nenhuma logo cadastrada.")
    branding.logo_bytes = branding.logo_content_type = branding.logo_updated_at = None
    db.commit()
    audit("branding_logo_removed", request, user=current_user.id)
    return _serialize(branding)
