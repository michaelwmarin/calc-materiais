"""FastAPI entrypoint for CalcMateriais."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, health, projects, rooms, settings as settings_routes, templates, users
from app.core.config import get_settings


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="CalcMateriais API",
        version=cfg.app_version,
        description="API de cálculo de materiais de construção — Suíte CalcObra (MIT).",
        root_path=cfg.normalized_base_path,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(settings_routes.router)
    app.include_router(templates.router)
    app.include_router(projects.router)
    app.include_router(rooms.router)
    return app


app = create_app()
