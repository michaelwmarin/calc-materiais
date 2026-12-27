"""Admin user management routes."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import require_admin, start_session
from app.core.audit import audit
from app.core.audit_store import mask_email
from app.core.database import get_db
from app.core.rate_limit import clear_login_failures
from app.models.user import User
from app.schemas.user import AdminResetPasswordRequest, UserCreate, UserOut, UserUpdate
from app.services.accounts import EmailAlreadyRegisteredError, create_user_account, set_user_password

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserOut])
def list_users(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    users = db.scalars(select(User).order_by(User.created_at.asc())).all()
    return [UserOut.model_validate(u) for u in users]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserOut:
    try:
        user = create_user_account(
            db,
            email=payload.email,
            full_name=payload.full_name,
            password=payload.password,
            role=payload.role,
            is_active=payload.is_active,
        )
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe um usuário com este e-mail.",
        ) from exc
    audit("user_created", request, admin=admin.id, user=user.id, role=user.role, label=mask_email(user.email))
    return UserOut.model_validate(user)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    payload: UserUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserOut:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")

    if user.id == admin.id:
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Você não pode desativar a própria conta.",
            )
        if payload.role == "user":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Você não pode remover o próprio perfil de administrador.",
            )

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active

    db.add(user)
    db.commit()
    db.refresh(user)
    audit(
        "user_updated",
        request,
        admin=admin.id,
        user=user.id,
        role=user.role,
        active=user.is_active,
        label=mask_email(user.email),
    )
    return UserOut.model_validate(user)


@router.post("/{user_id}/reset-password")
def admin_reset_password(
    user_id: str,
    payload: AdminResetPasswordRequest,
    request: Request,
    response: Response,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")
    set_user_password(db, user, payload.new_password)
    db.add(user)
    db.commit()
    clear_login_failures(user.email)
    audit("password_reset_by_admin", request, admin=admin.id, user=user.id, label=mask_email(user.email))
    if user.id == admin.id:
        # Keep the admin signed in here; every other session of the account is over
        db.refresh(user)
        start_session(response, user)
    return {"message": "Senha do usuário redefinida com sucesso."}


@router.post("/{user_id}/2fa/disable", response_model=UserOut)
def admin_disable_2fa(
    user_id: str,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserOut:
    """Remove the 2FA of someone who lost the app, ending the sessions and pending 2FA steps of the account."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Para desativar o próprio 2FA, use Minha conta, com a senha e um código válido.",
        )
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")
    # Checked and written in one statement so that two simultaneous requests cannot both succeed
    disabled = db.execute(
        update(User)
        .where(User.id == user.id, User.totp_enabled.is_(True))
        .values(totp_enabled=False, totp_secret=None, token_version=User.token_version + 1)
        .execution_options(synchronize_session=False)
    )
    if disabled.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este usuário não está com o 2FA ativo.",
        )
    db.commit()
    db.refresh(user)
    audit(
        "2fa_disabled_by_admin",
        request,
        level=logging.WARNING,
        admin=admin.id,
        user=user.id,
        label=mask_email(user.email),
    )
    return UserOut.model_validate(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: str,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> None:
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Você não pode excluir a própria conta.",
        )
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")
    if user.role == "admin":
        active_admins = db.scalar(
            select(func.count(User.id)).where(User.role == "admin", User.is_active.is_(True))
        )
        if active_admins is not None and active_admins <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Não é possível excluir o único administrador ativo.",
            )
    db.delete(user)
    db.commit()
    audit("user_deleted", request, admin=admin.id, user=user_id, label=mask_email(user.email))
