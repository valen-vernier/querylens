"""Exporta el esquema OpenAPI de FastAPI para generar tipos TypeScript."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TARGET = BACKEND_ROOT.parent / "frontend" / "src" / "types" / "openapi.json"


def main() -> None:
    """Escribe el esquema OpenAPI en la ruta indicada o en la ubicación por defecto."""
    sys.path.insert(0, str(BACKEND_ROOT))
    from app.main import app

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TARGET
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
