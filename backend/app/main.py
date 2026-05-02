"""
Celias AI backend — FastAPI app instantiation.

Routes are registered here; route bodies live in app/routers/*.py.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import (
    admin,
    alerts,
    artifacts,
    audit,
    library,
    posture,
    profiles,
    questionnaire,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Phase A: open DB connection pool, warm caches, etc.
    yield
    # Phase A: close pool, flush metrics.


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Celias AI API",
        version="0.1.0-skeleton",
        description=(
            "Celias AI production API. All routes versioned at /v1. "
            "Auth via Auth0 JWT or X-Celias-API-Key header. Tenant isolation "
            "via Postgres row-level security; the auth middleware sets "
            "celias.current_org_id on every request."
        ),
        docs_url="/v1/docs" if settings.env != "production" else None,
        redoc_url=None,
        openapi_url="/v1/openapi.json" if settings.env != "production" else None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Celias-API-Key"],
    )

    # Phase A: app.add_middleware(AuthMiddleware) — validates Auth0 JWT or
    # X-Celias-API-Key, resolves user → org → role, sets celias.current_org_id
    # on the request transaction.

    app.include_router(profiles.router,      prefix="/v1/profiles",      tags=["profiles"])
    app.include_router(posture.router,       prefix="/v1/posture",       tags=["posture"])
    app.include_router(library.router,       prefix="/v1/library",       tags=["disclosure-library"])
    app.include_router(questionnaire.router, prefix="/v1/questionnaire", tags=["questionnaire"])
    app.include_router(alerts.router,        prefix="/v1/alerts",        tags=["change-alerts"])
    app.include_router(artifacts.router,     prefix="/v1/artifacts",     tags=["artifacts"])
    app.include_router(audit.router,         prefix="/v1/audit",         tags=["audit-log"])
    app.include_router(admin.router,         prefix="/v1/admin",         tags=["admin"])

    @app.get("/healthz")
    async def healthz() -> dict:
        return {"status": "ok", "version": app.version}

    return app


app = create_app()
