# QueryLens

Plataforma de análisis de datos que convierte preguntas en lenguaje natural en SQL validado y ejecutado sobre PostgreSQL.

Estado actual: **Fase 6 completada en local** (frontend completo: historial, consultas guardadas, SQL manual, gráficos, dashboards y WebSocket). La hoja de ruta y las convenciones están en [`AGENTS.md`](AGENTS.md).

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
├── frontend/src/{app,features,shared,types,test}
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

Compose crea el esquema con `alembic upgrade head` antes de iniciar la API. El dataset `demo` se carga de forma explícita y reproducible:

```bash
docker compose exec backend python -m seeds.demo_seed --orders 100000 --reset
```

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
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Clave y modelo del proveedor Anthropic cuando `LLM_PROVIDER=anthropic`. |
| `CORS_ORIGINS` | Orígenes permitidos por la API. |
| `STATEMENT_TIMEOUT_SECONDS`, `DEFAULT_QUERY_LIMIT`, `MAX_QUERY_LIMIT` | Límites de ejecución y paginación de consultas. |
| `SEED_ORDERS`, `SEED_RANDOM_SEED` | Tamaño y semilla del dataset reproducible. |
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

## Flujo de la Fase 2

1. Registrar usuario con `POST /auth/register` o usar el formulario del frontend. El registro asigna el rol `viewer`.
2. Obtener tokens con `POST /auth/login`.
3. Enviar `Authorization: Bearer <access_token>` a `POST /ask` con `{"question": "..."}` y, opcionalmente, `limit`.
4. El servicio genera SQL con el proveedor configurado, la valida con sqlglot, la ejecuta en modo solo lectura sobre `demo` y guarda historial y auditoría en `app`.

El frontend expone `/login` y `/ask`, guarda los tokens en `localStorage` y muestra la SQL generada junto con la tabla de resultados.

## Fase 4: ejecución segura y visualización

- `POST /ask` valida la SQL generada con el guardián AST y devuelve la tabla de resultados junto con la sugerencia de gráfico (`line`, `bar`, `metric`, `pie` o `table`).
- `POST /api/v1/sql/execute` acepta SQL manual de `analyst`/`admin` con los mismos límites y validación; el campo `explain` solicita `EXPLAIN (ANALYZE, BUFFERS)`.
- Toda consulta se ejecuta con el rol `analyst_ro`, `search_path=demo,pg_catalog`, timeout y transacción de solo lectura.

Ejemplo de SQL manual:

```bash
curl -X POST http://localhost:8000/api/v1/sql/execute \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT status, count(*) AS total FROM demo.orders GROUP BY status", "explain": false}'
```

## Fase 5: historial, dashboards y WebSocket

- `GET /api/v1/history` y `GET /api/v1/history/{id}` consultan el historial del usuario autenticado.
- `/api/v1/queries` permite guardar, listar, actualizar, borrar y ejecutar consultas SQL propias; la SQL se valida con el mismo guardián antes de guardarse o ejecutarse.
- `/api/v1/dashboards` gestiona dashboards y widgets anidados. Los roles `viewer`, `analyst` y `admin` pueden leer y ejecutar widgets; solo `analyst`/`admin` pueden crear o modificar.
- `ws://localhost:8000/ws/ask?token=<access_token>` acepta `{"question": "...", "limit": 100}` y envía mensajes de estado (`status`), resultado (`result`) y errores (`error`) con la envoltura unificada.

Ejemplo de cliente WebSocket:

```javascript
const socket = new WebSocket("ws://localhost:8000/ws/ask?token=<access_token>");
socket.onmessage = (event) => console.log(JSON.parse(event.data));
socket.onopen = () => socket.send(JSON.stringify({ question: "ventas por estado" }));
```

## Fase 6: frontend completo

La UI React consume los endpoints de las fases 4 y 5 sin nuevas dependencias:

- `/history`: historial paginado con estado, duración y SQL generada.
- `/queries`: alta, edición, borrado y ejecución de consultas guardadas; el resultado se muestra con tabla y gráfico según la sugerencia del backend.
- `/sql`: editor CodeMirror para SQL manual de `analyst`/`admin`, con límite y `EXPLAIN` opcional.
- `/dashboards` y `/dashboards/:dashboardId`: alta y borrado de dashboards y widgets, y ejecución segura de cada widget.
- `/ask/ws`: progreso en vivo de `/ws/ask` con estados, resultado final y errores unificados.

El resultado de `/ask`, consultas guardadas, SQL manual, widgets y WebSocket comparte los componentes de tabla, gráfico y plan de ejecución. La navegación y las guardias reflejan el RBAC del backend: SQL manual y escrituras de dashboards requieren `analyst` o `admin`.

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

## Estado de las fases completadas

- Fase 1: API con `/health` y errores unificados, modelos del esquema `app`, migración inicial, `UnitOfWork` y base del frontend.
- Fase 2: autenticación JWT con refresh, roles `viewer`/`analyst`/`admin`, módulo `users`, proveedores `mock` y Anthropic, validación AST de SQL, ejecución solo lectura, historial/auditoría y endpoints `/auth/*`, `/users`, `/ask`.
- Frontend: navegación protegida, login, consulta en lenguaje natural y visualización de resultados.
- Fase 3: esquema `demo` con siete tablas, `v_sales_daily`, `mv_top_products`, índices compuestos, seed determinista con Faker, rol `analyst_ro` y endpoints `/api/v1/schema/*`.
- Fase 4: guardián AST con 57 payloads maliciosos y 23 consultas válidas, ejecución solo lectura con EXPLAIN opcional, sugerencia de gráfico y endpoint `/api/v1/sql/execute`.
- Fase 5: historial personal, consultas guardadas con ejecución segura, dashboards/widgets con RBAC y canal WebSocket `/ws/ask` con progreso.
- Fase 6: frontend conectado a historial, consultas guardadas, SQL manual, gráficos, dashboards/widgets y `/ws/ask`, con guardias por rol y componentes de resultado compartidos.
- Verificación local: 209 tests backend pasados y 3 omitidos sin Docker (cobertura 87%); 19 tests frontend pasados; linters, typecheck, format y build en verde.
- Nota: las fases 1-5 están sincronizadas con `origin/main` en `https://github.com/valen-vernier/querylens.git`; la Fase 6 está confirmada en local y pendiente de push autorizado.
