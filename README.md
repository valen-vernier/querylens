# QueryLens

Plataforma de análisis de datos que convierte preguntas en lenguaje natural en SQL validado y ejecutado sobre PostgreSQL.

Estado actual: **Fase 1 completada** (scaffolding, configuración, esquema interno, migraciones y base del frontend). La hoja de ruta y las convenciones están en [`AGENTS.md`](AGENTS.md).

## Stack

| Capa | Tecnología |
| --- | --- |
| Base de datos | PostgreSQL 16 |
| Backend | Python 3.12, FastAPI, SQLModel/SQLAlchemy 2.0, Alembic, Pydantic v2, psycopg 3, sqlglot |
| Frontend | Node 20+, React 19, TypeScript estricto, Vite, React Router 7, Tailwind CSS 4, TanStack Query, Vitest |
| Tooling | Ruff, mypy, pytest, ESLint, Prettier, Docker Compose |

## Estructura

```text
querylens/
├── backend/
│   ├── app/{core,db,modules,ws}
│   ├── migrations/
│   ├── seeds/
│   └── tests/{unit,integration,e2e}
├── frontend/src/{app,types,test}
├── docker-compose.yml
├── .env.example
└── AGENTS.md
```

## Requisitos

- Docker y Docker Compose para el arranque recomendado.
- Si se trabaja sin Docker: Python 3.12, `uv`, Node 20.19+ y PostgreSQL 16.

## Arranque rápido con Docker

```bash
git clone https://github.com/valen-vernier/querylens.git
cd querylens
cp .env.example .env       # Windows: copy .env.example .env
docker compose up --build
```

Compose crea el esquema con `alembic upgrade head` antes de iniciar la API.

| Servicio | Dirección |
| --- | --- |
| API | `http://localhost:8000` |
| Documentación OpenAPI | `http://localhost:8000/docs` |
| Health check | `http://localhost:8000/health` |
| Frontend | `http://localhost:5173` |
| PostgreSQL | `localhost:5432` |

Para apagar y borrar el volumen de datos:

```bash
docker compose down -v
```

## Configuración

Copiar `.env.example` a `.env` y ajustar antes de usar el proyecto.

| Variable | Uso |
| --- | --- |
| `ENVIRONMENT` | Entorno de ejecución (`dev` por defecto). |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Credenciales del contenedor PostgreSQL. |
| `DATABASE_URL` | URL asíncrona usada por SQLAlchemy y Alembic. |
| `JWT_SECRET_KEY` | Secreto JWT; reemplazar en cualquier entorno compartido. |
| `LLM_PROVIDER` | Proveedor de lenguaje; `mock` por defecto. |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Configuración futura del proveedor Anthropic. |
| `CORS_ORIGINS` | Orígenes permitidos por la API. |
| `VITE_API_URL` | URL de la API incrustada en el build del frontend. |

Nunca commitear `.env` ni claves reales.

## Desarrollo local sin Docker

### Backend

Desde `backend/`:

```bash
python -m uv python install 3.12
python -m uv venv --python 3.12 .venv
python -m uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
.venv\Scripts\alembic upgrade head
.venv\Scripts\uvicorn app.main:app --reload
```

En Linux/macOS, sustituir `.venv\Scripts` por `.venv/bin`.

### Frontend

Desde `frontend/`:

```bash
npm install
npm run dev
```

El proyecto usa Alembic como única fuente de DDL; no se usa `SQLModel.metadata.create_all()`.

## Calidad y tests

Backend, desde `backend/`:

```bash
.venv\Scripts\python -m pytest
.venv\Scripts\python -m pytest --cov=app --cov-report=term-missing
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format --check .
.venv\Scripts\python -m mypy app
```

Los tests marcados como `integration` usan testcontainers y requieren Docker en ejecución.

Frontend, desde `frontend/`:

```bash
npm run lint
npm run typecheck
npm run test
npm run format:check
npm run build
```

## Estado de la Fase 1

- API con endpoint `/health` y formato de error unificado.
- Modelos del esquema `app`: usuarios, roles, historial, consultas guardadas, dashboards, widgets y auditoría.
- Migración inicial `20261127a001_create_app_schema.py` con upgrade y downgrade.
- `UnitOfWork` asíncrono para transacciones.
- Frontend inicial con Tailwind, Vitest, ESLint y Prettier.
- Verificación local: 23 tests backend pasados, 1 test de integración omitido sin Docker; frontend y linters en verde.
