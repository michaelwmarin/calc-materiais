"""Authentication, 2FA (TOTP), password change, and SMTP password recovery routes."""

from datetime import datetime, timedelta, timezone
import secrets
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    clear_auth_cookie,
    get_current_token_payload,
    get_current_user,
    is_token_current,
    start_session,
)
from app.core.config import get_settings
from app.core.crypto import SecretDecryptionError, decrypt_secret, encrypt_secret
from app.core.database import get_db
from app.core.redis import get_session_store
from app.core.security import (
    build_totp_provisioning_uri,
    build_totp_qr_svg,
    create_jwt_token,
    decode_jwt_token,
    generate_totp_secret,
    hash_reset_token,
    verify_password,
    verify_totp_code,
)
from app.models.reset_token import PasswordResetToken
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    PublicAuthConfig,
    RegisterRequest,
    ResetPasswordRequest,
    TwoFactorDisableRequest,
    TwoFactorEnableRequest,
    TwoFactorSetupResponse,
    UserProfile,
    Verify2FARequest,
)
from app.services.accounts import EmailAlreadyRegisteredError, create_user_account, set_user_password
from app.services.email import send_password_reset_email

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _issue_session(response: Response, user: User) -> AuthResponse:
    token = start_session(response, user)
    return AuthResponse(
        requires_2fa=False,
        access_token=token,
        user=UserProfile.model_validate(user),
    )


def _is_totp_code_valid(user: User, code: str) -> bool:
    try:
        secret = decrypt_secret(user.totp_secret or "")
    except SecretDecryptionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Não foi possível validar o 2FA desta conta. Contate o administrador.",
        ) from exc
    return verify_totp_code(secret, code)


def require_public_registration() -> None:
    if not get_settings().allow_public_registration:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="O cadastro público está desativado. Solicite acesso ao administrador.",
        )


@router.get("/config", response_model=PublicAuthConfig)
def public_auth_config() -> PublicAuthConfig:
    return PublicAuthConfig(allow_public_registration=get_settings().allow_public_registration)


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_public_registration)],
)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Create a regular (never admin) account and sign it in."""
    try:
        user = create_user_account(
            db,
            email=payload.email,
            full_name=payload.full_name,
            password=payload.password,
            role="user",
        )
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma conta com este e-mail. Entre ou recupere sua senha.",
        ) from exc
    return _issue_session(response, user)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> AuthResponse:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta desativada. Contate o administrador.",
        )

    if user.totp_enabled and user.totp_secret:
        settings = get_settings()
        temp_token, _, _ = create_jwt_token(
            subject=user.id,
            purpose="2fa",
            expires_minutes=settings.twofa_token_expire_minutes,
            extra={"tv": user.token_version},
        )
        return AuthResponse(requires_2fa=True, temp_token=temp_token)

    return _issue_session(response, user)


@router.post("/verify-2fa", response_model=AuthResponse)
def verify_2fa(
    payload: Verify2FARequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    token_data = decode_jwt_token(payload.temp_token, expected_purpose="2fa")
    if not token_data or not token_data.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão de verificação expirada. Faça login novamente.",
        )
    user = db.get(User, str(token_data["sub"]))
    if not user or not user.is_active or not user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inválido.",
        )
    if not is_token_current(token_data, user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão de verificação expirada. Faça login novamente.",
        )
    if not _is_totp_code_valid(user, payload.code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Código 2FA inválido.",
        )
    return _issue_session(response, user)


@router.post("/logout")
def logout(
    response: Response,
    payload: dict = Depends(get_current_token_payload),
) -> dict[str, str]:
    jti = str(payload.get("jti", ""))
    exp = int(payload.get("exp", 0))
    now_ts = int(datetime.now(timezone.utc).timestamp())
    if jti:
        get_session_store().revoke_jti(jti, max(60, exp - now_ts))
    clear_auth_cookie(response)
    return {"message": "Sessão encerrada com sucesso."}


@router.get("/me", response_model=UserProfile)
def me(current_user: User = Depends(get_current_user)) -> UserProfile:
    return UserProfile.model_validate(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Change the password, end every other session, and renew only the current one."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Senha atual incorreta.",
        )
    set_user_password(current_user, payload.new_password)
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    token = start_session(response, current_user)
    return {
        "message": "Senha alterada com sucesso. As outras sessões foram encerradas.",
        "access_token": token,
    }


@router.post("/2fa/setup", response_model=TwoFactorSetupResponse)
def setup_2fa(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TwoFactorSetupResponse:
    if current_user.totp_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A autenticação em dois fatores já está ativada.",
        )
    secret = generate_totp_secret()
    current_user.totp_secret = encrypt_secret(secret)
    db.add(current_user)
    db.commit()
    uri = build_totp_provisioning_uri(secret, current_user.email)
    return TwoFactorSetupResponse(
        secret=secret,
        otpauth_url=uri,
        qr_svg=build_totp_qr_svg(uri),
    )


@router.post("/2fa/enable", response_model=UserProfile)
def enable_2fa(
    payload: TwoFactorEnableRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfile:
    if not current_user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inicie a configuração do 2FA primeiro.",
        )
    if not _is_totp_code_valid(current_user, payload.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Código 2FA inválido.",
        )
    current_user.totp_enabled = True
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return UserProfile.model_validate(current_user)


@router.post("/2fa/disable", response_model=UserProfile)
def disable_2fa(
    payload: TwoFactorDisableRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfile:
    if not current_user.totp_enabled or not current_user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="2FA não está ativado.",
        )
    if not verify_password(payload.password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Senha incorreta.",
        )
    if not _is_totp_code_valid(current_user, payload.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Código 2FA inválido.",
        )
    current_user.totp_enabled = False
    current_user.totp_secret = None
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return UserProfile.model_validate(current_user)


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user and user.is_active:
        settings = get_settings()
        raw_token = secrets.token_urlsafe(32)
        reset_row = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.reset_token_expire_minutes),
        )
        db.add(reset_row)
        db.commit()
        base = f"{settings.public_app_url.rstrip('/')}{settings.normalized_base_path}"
        reset_link = f"{base}/redefinir-senha?token={raw_token}"
        try:
            send_password_reset_email(db, user.email, reset_link)
        except Exception:
            # Never leak SMTP internals or user existence on public endpoint
            pass

    return {
        "message": "Se o e-mail estiver cadastrado e o SMTP configurado, enviaremos as instruções de redefinição."
    }


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    token_hash = hash_reset_token(payload.token.strip())
    reset_row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    now = datetime.now(timezone.utc)
    if not reset_row or reset_row.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de redefinição inválido ou já utilizado.",
        )
    expires_at = reset_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de redefinição expirado.",
        )

    user = db.get(User, reset_row.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário indisponível.",
        )
    set_user_password(user, payload.new_password)
    reset_row.used_at = now
    db.add(user)
    db.add(reset_row)
    db.commit()
    return {"message": "Senha redefinida com sucesso."}
