"""FastAPI entrypoint for CalcMateriais."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.routes import (
    audit_logs,
    auth,
    branding,
    comparisons,
    elements,
    health,
    legal,
    projects,
    public,
    purchases,
    revisions,
    rooms,
    templates,
    users,
)
from app.api.routes import settings as settings_routes
from app.core.audit import configure_logging
from app.core.audit_store import audit_store
from app.core.config import get_settings
from app.core.middleware import install_security_middleware
from app.core.redis import StoreUnavailableError


class BasePathMiddleware:
    """Tells the application its URL prefix, whether the proxy removes it from the path or keeps it.

    Not the --root-path of Uvicorn: it adds the prefix to every path, and one that already has it becomes a 404.
    """

    def __init__(self, app: ASGIApp, base_path: str) -> None:
        self.app = app
        self.base_path = base_path

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket"):
            scope = {**scope, "root_path": self.base_path}
        await self.app(scope, receive, send)


def _store_unavailable(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(
        {"detail": "Serviço temporariamente indisponível. Tente novamente em instantes."}, status_code=503
    )


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    audit_store.start()
    yield
    audit_store.stop()


def create_app() -> FastAPI:
    cfg = get_settings()
    configure_logging()
    docs = cfg.api_docs_enabled
    app = FastAPI(
        title="CalcMateriais API",
        version=cfg.app_version,
        description="API de cálculo de materiais de construção — Suíte CalcObra (MIT).",
        docs_url="/api/docs" if docs else None,
        redoc_url="/api/redoc" if docs else None,
        lifespan=_lifespan,
        openapi_url="/api/openapi.json" if docs else None,
    )

    install_security_middleware(app, cfg)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    # The last one added is the first to run: the others already see the prefix
    if cfg.normalized_base_path:
        app.add_middleware(BasePathMiddleware, base_path=cfg.normalized_base_path)

    app.add_exception_handler(StoreUnavailableError, _store_unavailable)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(branding.router)
    app.include_router(settings_routes.router)
    app.include_router(audit_logs.router)
    app.include_router(templates.router)
    app.include_router(projects.router)
    app.include_router(rooms.router)
    app.include_router(elements.router)
    app.include_router(purchases.router)
    app.include_router(comparisons.router)
    app.include_router(revisions.router)
    app.include_router(public.router)
    app.include_router(legal.router)
    return app


app = create_app()
