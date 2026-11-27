"""Punto de entrada de la API QueryLens."""

from fastapi import FastAPI

from app.core.errors import register_exception_handlers

app = FastAPI(title="QueryLens", version="0.1.0")
register_exception_handlers(app)


@app.get("/health")
async def health() -> dict[str, str]:
    """Informa que el servicio está disponible."""
    return {"status": "ok"}
