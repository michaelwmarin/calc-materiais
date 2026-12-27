"""Cria as tabelas e as contas dos testes de interface. Só aceita o banco descartável de check-e2e.sh."""

import os
import sys

from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.crypto import encrypt_secret
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
import app.main  # noqa: F401 - registra todos os modelos
from app.models.user import User

# Uma conta por papel e por tela: os testes rodam em paralelo sem dividir sessão, obra nem limite de tentativas
SCREENS = ("celular", "tablet", "desktop")
ACCOUNTS = {
    # papel: (perfil, com 2FA)
    "admin": ("admin", True),
    "sair": ("admin", False),
    "alvo": ("user", True),
    "entrada": ("user", False),
    "obra": ("user", False),
}


def main() -> None:
    url = make_url(get_settings().database_url)
    if (url.host, url.database) != ("127.0.0.1", "calcmateriais_e2e"):
        sys.exit("[ERRO] Este script só roda no banco descartável dos testes de interface.")

    # Pelos modelos, e não pelo Alembic: os testes de interface não exercitam as migrações
    Base.metadata.create_all(engine)
    password = hash_password(os.environ["E2E_PASSWORD"])
    secret = encrypt_secret(os.environ["E2E_TOTP_SECRET"])
    with SessionLocal() as db:
        for screen in SCREENS:
            for name, (role, two_factor) in ACCOUNTS.items():
                db.add(
                    User(
                        email=f"{name}-{screen}@example.com",
                        full_name=f"{name.title()} de Souza Exemplo ({screen})",
                        hashed_password=password,
                        role=role,
                        totp_enabled=two_factor,
                        totp_secret=secret if two_factor else None,
                    )
                )
        db.commit()


main()
