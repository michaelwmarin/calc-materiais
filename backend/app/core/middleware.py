"""Cross-site request protection and API response headers."""

import logging
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.audit import audit
from app.core.config import Settings

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _is_cross_site(request: Request, trusted_origins: set[str]) -> bool:
    origin = request.headers.get("origin")
    if origin is None:
        # Browsers send Origin on every unsafe request; scripts and API clients do not
        return request.headers.get("sec-fetch-site") == "cross-site"
    if origin.lower() in trusted_origins:
        return False
    host = urlsplit(origin).netloc.lower()
    return not host or host != request.headers.get("host", "").lower()


def install_security_middleware(app: FastAPI, settings: Settings) -> None:
    trusted_origins = settings.trusted_origins

    @app.middleware("http")
    async def protect(request: Request, call_next):
        if request.method not in SAFE_METHODS and _is_cross_site(request, trusted_origins):
            audit("cross_site_blocked", request, level=logging.WARNING, method=request.method)
            return JSONResponse({"detail": "Origem da requisição não autorizada."}, status_code=403)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Cache-Control", "no-store")
        return response
