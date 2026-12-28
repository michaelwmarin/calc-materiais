"""Authentication, 2FA (TOTP), password change, and SMTP password recovery routes."""

from datetime import UTC, datetime, timedelta
import logging
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import (
    clear_auth_cookie,
    get_current_token_payload,
    get_current_user,
    is_token_current,
    start_session,
)
from app.core.audit import audit, email_fingerprint
from app.core.audit_store import mask_email
from app.core.config import get_settings
from app.core.crypto import SecretDecryptionError, decrypt_secret, encrypt_secret
from app.core.database import get_db
from app.core.rate_limit import (
    FORGOT_ACCOUNT,
    FORGOT_IP,
    LOGIN_ACCOUNT,
    LOGIN_IP,
    LOGIN_IP_ACCOUNT,
    PASSWORD_CONFIRM,
    REGISTER_IP,
    TWO_FACTOR,
    clear_hits,
    clear_login_failures,
    client_network,
    ensure_allowed,
    is_known_network,
    record_hit,
    remember_network,
)
from app.core.redis import get_session_store
from app.core.security import (
    build_totp_provisioning_uri,
    build_totp_qr_svg,
    create_jwt_token,
    decode_jwt_token,
    generate_totp_secret,
    hash_reset_token,
    verify_password,
    verify_password_or_dummy,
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
from app.services.instance import is_public_registration_enabled
from app.services.legal import default_metadata, effective_metadata

logger = logging.getLogger("calcmateriais.security")

router = APIRouter(prefix="/api/auth", tags=["auth"])

# A code is accepted for up to 90 seconds (valid_window=1)
TOTP_REPLAY_SECONDS = 120


def _issue_session(request: Request, response: Response, user: User) -> AuthResponse:
    """Finish a sign-in, after the 2FA code when the account uses it."""
    remember_network(request, user.email)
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


def _confirm_password(request: Request, user: User, password: str, error: str) -> None:
    """Check the password of a signed-in user, limiting guesses made with a stolen session."""
    ensure_allowed(request, (PASSWORD_CONFIRM, user.id))
    if not verify_password(password, user.hashed_password):
        record_hit(PASSWORD_CONFIRM, user.id)
        audit("password_confirm_failed", request, level=logging.WARNING, user=user.id)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=error)
    clear_hits(PASSWORD_CONFIRM, user.id)


def require_public_registration(db: Session = Depends(get_db)) -> None:
    """Read on every request: closing the sign-up in the panel takes effect at once."""
    if not is_public_registration_enabled(db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="O cadastro público está desativado. Solicite acesso ao administrador.",
        )


@router.get("/config", response_model=PublicAuthConfig)
def public_auth_config(db: Session = Depends(get_db)) -> PublicAuthConfig:
    # The login screen needs an answer even without the database
    try:
        legal = effective_metadata(db)
    except SQLAlchemyError as exc:
        db.rollback()  # PostgreSQL refuses the next query otherwise
        logger.error("Dados legais não lidos do banco (%s); usando os do ambiente.", type(exc).__name__)
        legal = default_metadata()
    try:
        registration = is_public_registration_enabled(db)
    except SQLAlchemyError as exc:
        # Not the environment: the administrator may have closed the sign-up, which would fail anyway
        logger.error("Cadastro público não lido do banco (%s); mostrado como desligado.", type(exc).__name__)
        registration = False
    return PublicAuthConfig(
        allow_public_registration=registration,
        public_calculator_enabled=get_settings().public_calculator_enabled,
        **legal.model_dump(),
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_public_registration)],
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Create a regular (never admin) account and sign it in."""
    network = client_network(request)
    ensure_allowed(request, (REGISTER_IP, network))
    record_hit(REGISTER_IP, network)
    try:
        user = create_user_account(
            db,
            email=payload.email,
            full_name=payload.full_name,
            password=payload.password,
            role="user",
            terms_version=effective_metadata(db).legal_version,
        )
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma conta com este e-mail. Entre ou recupere sua senha.",
        ) from exc
    audit("user_registered", request, user=user.id, terms_version=user.terms_version)
    return _issue_session(request, response, user)


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    email = payload.email.strip().lower()
    network = client_network(request)
    account = email_fingerprint(email)
    limits = (
        (LOGIN_IP_ACCOUNT, f"{network}:{account}"),
        (LOGIN_IP, network),
        (LOGIN_ACCOUNT, account),
    )
    # The per-account limit comes last
    ensure_allowed(request, *(limits[:-1] if is_known_network(request, email) else limits))
    user = db.scalar(select(User).where(User.email == email))
    password_ok = verify_password_or_dummy(payload.password, user.hashed_password if user else None)
    if not user or not password_ok:
        for limit, subject in limits:
            record_hit(limit, subject)
        audit(
            "login_failed",
            request,
            level=logging.WARNING,
            account=account,
            actor_label=mask_email(email),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta desativada. Contate o administrador.",
        )
    clear_hits(*limits[0])

    if user.totp_enabled and user.totp_secret:
        settings = get_settings()
        temp_token, _, _ = create_jwt_token(
            subject=user.id,
            purpose="2fa",
            expires_minutes=settings.twofa_token_expire_minutes,
            extra={"tv": user.token_version},
        )
        return AuthResponse(requires_2fa=True, temp_token=temp_token)

    audit("login_succeeded", request, user=user.id)
    return _issue_session(request, response, user)


@router.post("/verify-2fa", response_model=AuthResponse)
def verify_2fa(
    payload: Verify2FARequest,
    request: Request,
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
    ensure_allowed(request, (TWO_FACTOR, user.id))
    code = payload.code.strip().replace(" ", "")
    if (
        not _is_totp_code_valid(user, code)
        # Each code signs in only once
        or get_session_store().increment(f"totp:used:{user.id}:{code}", TOTP_REPLAY_SECONDS) > 1
    ):
        record_hit(TWO_FACTOR, user.id)
        audit("2fa_failed", request, level=logging.WARNING, user=user.id)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Código 2FA inválido.",
        )
    clear_hits(TWO_FACTOR, user.id)
    audit("login_succeeded", request, user=user.id, two_factor=True)
    return _issue_session(request, response, user)


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    payload: dict = Depends(get_current_token_payload),
) -> dict[str, str]:
    jti = str(payload.get("jti", ""))
    exp = int(payload.get("exp", 0))
    now_ts = int(datetime.now(UTC).timestamp())
    if jti:
        get_session_store().revoke_jti(jti, max(60, exp - now_ts))
    clear_auth_cookie(response)
    audit("logout", request, user=payload["sub"])
    return {"message": "Sessão encerrada com sucesso."}


@router.get("/me", response_model=UserProfile)
def me(current_user: User = Depends(get_current_user)) -> UserProfile:
    return UserProfile.model_validate(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Change the password, end every other session, and renew only the current one."""
    _confirm_password(request, current_user, payload.current_password, "Senha atual incorreta.")
    set_user_password(db, current_user, payload.new_password)
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    audit("password_changed", request, user=current_user.id)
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
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfile:
    if not current_user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inicie a configuração do 2FA primeiro.",
        )
    ensure_allowed(request, (TWO_FACTOR, current_user.id))
    if not _is_totp_code_valid(current_user, payload.code):
        record_hit(TWO_FACTOR, current_user.id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Código 2FA inválido.",
        )
    clear_hits(TWO_FACTOR, current_user.id)
    current_user.totp_enabled = True
    db.add(current_user)
    db.commit()
    audit("2fa_enabled", request, user=current_user.id)
    db.refresh(current_user)
    return UserProfile.model_validate(current_user)


@router.post("/2fa/disable", response_model=UserProfile)
def disable_2fa(
    payload: TwoFactorDisableRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfile:
    if not current_user.totp_enabled or not current_user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="2FA não está ativado.",
        )
    _confirm_password(request, current_user, payload.password, "Senha incorreta.")
    ensure_allowed(request, (TWO_FACTOR, current_user.id))
    if not _is_totp_code_valid(current_user, payload.code):
        record_hit(TWO_FACTOR, current_user.id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Código 2FA inválido.",
        )
    current_user.totp_enabled = False
    current_user.totp_secret = None
    db.add(current_user)
    db.commit()
    audit("2fa_disabled", request, level=logging.WARNING, user=current_user.id)
    db.refresh(current_user)
    return UserProfile.model_validate(current_user)


def _create_and_send_reset_link(db: Session, email: str) -> None:
    user = db.scalar(select(User).where(User.email == email))
    if not user or not user.is_active:
        return
    settings = get_settings()
    raw_token = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=datetime.now(UTC) + timedelta(minutes=settings.reset_token_expire_minutes),
        )
    )
    db.commit()
    base = f"{settings.public_app_url.rstrip('/')}{settings.normalized_base_path}"
    try:
        send_password_reset_email(db, user.email, f"{base}/redefinir-senha?token={raw_token}")
    except Exception as exc:  # noqa: BLE001 - the answer cannot reveal that the e-mail failed
        # Only the type: SMTP messages may carry addresses and server details
        logger.error("Falha ao enviar o e-mail de redefinição: %s", type(exc).__name__)


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Answer the same way, in the same time, whether or not the account exists."""
    email = payload.email.strip().lower()
    network = client_network(request)
    account = email_fingerprint(email)
    ensure_allowed(request, (FORGOT_IP, network))
    record_hit(FORGOT_IP, network)
    audit("password_reset_requested", request, account=account, actor_label=mask_email(email))
    if record_hit(FORGOT_ACCOUNT, account) <= FORGOT_ACCOUNT.max_hits:
        background_tasks.add_task(_create_and_send_reset_link, db, email)

    return {
        "message": "Se o e-mail estiver cadastrado e o SMTP configurado, enviaremos as instruções de redefinição."
    }


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    token_hash = hash_reset_token(payload.token.strip())
    reset_row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    now = datetime.now(UTC)
    if not reset_row or reset_row.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de redefinição inválido ou já utilizado.",
        )
    expires_at = reset_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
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
    # Claimed in SQL so that two simultaneous requests cannot both use the token
    claimed = db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.id == reset_row.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de redefinição inválido ou já utilizado.",
        )
    set_user_password(db, user, payload.new_password)
    db.add(user)
    db.commit()
    clear_login_failures(user.email)
    audit("password_reset", request, user=user.id)
    return {"message": "Senha redefinida com sucesso."}
