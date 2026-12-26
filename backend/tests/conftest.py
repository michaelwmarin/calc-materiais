"""Pytest fixtures with isolated SQLite DB and in-memory session revocation store."""

from collections.abc import Generator
import os

import bcrypt
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("REDIS_URL", "memory://")
os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-bytes-long-123456")

from app.core import security
from app.core.audit_store import AuditStore, audit_store
from app.core.database import Base, get_db
from app.core.redis import reset_session_store
from app.core.security import hash_password
from app.main import create_app
from app.models.user import User


@pytest.fixture(scope="session", autouse=True)
def _cheap_password_hashes() -> Generator[None, None, None]:
    """The production cost takes most of the time of the suite; it only changes while pytest runs."""
    gensalt = bcrypt.gensalt
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(bcrypt, "gensalt", lambda rounds=12, prefix=b"2b": gensalt(4, prefix))
        # Computed when the module is imported, still with the production cost
        patch.setattr(security, "_DUMMY_HASH", security.hash_password("unused"))
        yield


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    reset_session_store("memory://")
    # No writer thread: it would share the single SQLite connection. Tests call audit_store.drain()
    monkeypatch.setattr(AuditStore, "start", lambda self: None)
    audit_store.__init__(sessionmaker(bind=db_session.get_bind(), expire_on_commit=False))
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def admin_user(db_session: Session) -> User:
    user = User(
        email="admin@calcmateriais.com",
        full_name="Admin Teste",
        hashed_password=hash_password("AdminPass123!"),
        role="admin",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def admin_headers(client: TestClient, admin_user: User) -> dict[str, str]:
    resp = client.post(
        "/api/auth/login",
        json={"email": admin_user.email, "password": "AdminPass123!"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
