"""Punto de entrada de la API QueryLens."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.db.session import dispose_engine
from app.modules.admin.router import router as admin_router
from app.modules.ask.router import router as ask_router
from app.modules.auth.router import router as auth_router
from app.modules.dashboards.router import router as dashboards_router
from app.modules.history.router import router as history_router
from app.modules.history.router import saved_router as saved_queries_router
from app.modules.jobs.router import router as jobs_router
from app.modules.schema_catalog.router import router as schema_router
from app.modules.sql.router import router as sql_router
from app.modules.users.router import router as users_router
from app.ws.router import router as ws_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Libera el pool de base de datos al apagar el proceso."""
    yield
    await dispose_engine()


settings = get_settings()
app = FastAPI(title="QueryLens", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_exception_handlers(app)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(admin_router)
app.include_router(ask_router)
app.include_router(history_router, prefix="/api/v1")
app.include_router(saved_queries_router, prefix="/api/v1")
app.include_router(jobs_router)
app.include_router(dashboards_router, prefix="/api/v1")
app.include_router(schema_router, prefix="/api/v1")
app.include_router(sql_router, prefix="/api/v1")
app.include_router(ws_router)


@app.get("/health")
async def health() -> dict[str, str]:
    """Informa que el servicio está disponible."""
    return {"status": "ok"}
