"""Operational CLI for seeding the initial admin account and resetting passwords."""

import argparse
import sys

from sqlalchemy import select

from app.core.audit_store import RETENTION_DAYS, purge_expired
from app.core.database import SessionLocal
from app.core.security import generate_strong_password, hash_password
from app.models.user import User
from app.services.accounts import set_user_password

DEFAULT_ADMIN_EMAIL = "admin@calcmateriais.com"


def seed_admin(email: str = DEFAULT_ADMIN_EMAIL) -> int:
    normalized = email.strip().lower()
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == normalized))
        if existing is not None:
            print(f"[INFO] Administrador já existe: {normalized}")
            return 0

        password = generate_strong_password(16)
        admin = User(
            email=normalized,
            full_name="Administrador CalcMateriais",
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()

        print("=" * 64)
        print("  CalcMateriais — Credenciais iniciais do administrador")
        print(f"  E-mail: {normalized}")
        print(f"  Senha:  {password}")
        print("  ATENÇÃO: esta senha é exibida uma única vez. Salve-a agora.")
        print("=" * 64)
        return 0


def reset_password(email: str, password: str | None) -> int:
    normalized = email.strip().lower()
    new_pwd = password.strip() if password else generate_strong_password(16)
    if len(new_pwd) < 8:
        print("[ERRO] A senha deve ter pelo menos 8 caracteres.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == normalized))
        if user is None:
            print(f"[ERRO] Usuário não encontrado: {normalized}", file=sys.stderr)
            return 1
        set_user_password(db, user, new_pwd)
        user.is_active = True
        db.add(user)
        db.commit()

    print("=" * 64)
    print(f"  Senha redefinida para: {normalized}")
    if not password:
        print(f"  Nova senha gerada: {new_pwd}")
    print("=" * 64)
    return 0


def purge_audit() -> int:
    removed = purge_expired(SessionLocal)
    print(f"[INFO] Eventos de auditoria com mais de {RETENTION_DAYS} dias removidos: {removed}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p_seed = sub.add_parser("seed-admin", help="Cria o usuário admin inicial se não existir")
    p_seed.add_argument("--email", default=DEFAULT_ADMIN_EMAIL)

    p_reset = sub.add_parser("reset-password", help="Redefine a senha de um usuário")
    p_reset.add_argument("--email", default=DEFAULT_ADMIN_EMAIL)
    p_reset.add_argument("--password", default=None)

    sub.add_parser("purge-audit", help=f"Remove eventos de auditoria com mais de {RETENTION_DAYS} dias")

    args = parser.parse_args()
    if args.command == "seed-admin":
        return seed_admin(args.email)
    if args.command == "reset-password":
        return reset_password(args.email, args.password)
    if args.command == "purge-audit":
        return purge_audit()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
