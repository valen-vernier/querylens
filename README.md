# QueryLens

Plataforma de análisis de datos que convierte preguntas en lenguaje natural en SQL validado y ejecutado sobre PostgreSQL.

Estado actual: Fase 1 (scaffolding y modelo de datos interno). Ver `AGENTS.md` para convenciones y hoja de ruta.

## Arranque

```bash
cp .env.example .env
docker compose up --build
```

API: `http://localhost:8000/docs` · Frontend: `http://localhost:5173`
