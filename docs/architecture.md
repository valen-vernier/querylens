# Arquitectura

## Visión general

QueryLens separa una API FastAPI asíncrona de un frontend React. PostgreSQL tiene dos esquemas: `app` para entidades internas y `demo` para datos consultables. Alembic es la única fuente de DDL; el seed reproducible puebla `demo` y crea usuarios de demostración por rol.

```mermaid
flowchart TB
  subgraph Cliente
    UI[React 19 / Vite]
    Q[TanStack Query]
    WS[useWebSocket]
  end

  subgraph API[FastAPI]
    AUTH[auth / users / admin]
    ASK[ask / jobs]
    SQL[sql_guard / execution]
    BIZ[history / dashboards]
    CAT[schema_catalog]
    CORE[prompt_builder / TTLCache]
  end

  subgraph Datos
    APP[(app: users, history, audit)]
    DEMO[(demo: orders, products)]
    LLM[LLM provider: mock / Anthropic]
  end

  UI --> Q --> API
  UI --> WS --> ASK
  ASK --> CORE --> LLM
  ASK --> SQL
  BIZ --> SQL
  SQL -->|analyst_ro| DEMO
  AUTH --> APP
  BIZ --> APP
  CAT --> DEMO
```

## Flujo NL→SQL asíncrono

`POST /ask` mantiene la respuesta síncrona de la Fase 6. El flujo preferido es `POST /api/v1/queries/ask`, que devuelve `202` con `job_id` y publica eventos en memoria. El cliente usa `/ws/ask?token=...` con `{"job_id":"<uuid>"}` para reproducirlos.

```mermaid
sequenceDiagram
  participant F as Frontend
  participant A as API FastAPI
  participant J as JobStore
  participant L as LLM
  participant G as sql_guard
  participant P as PostgreSQL

  F->>A: POST /api/v1/queries/ask
  A-->>F: 202 {job_id, status:"received"}
  A->>J: received
  F->>A: WS /ws/ask {job_id}
  A->>J: generating_sql
  A->>L: build_prompt + generate
  A->>J: validating
  A->>G: validate_sql
  A->>J: executing
  A->>P: SET LOCAL ROLE analyst_ro + SELECT
  A->>J: done
  J-->>F: status events
  J-->>F: {type:"result", data:AskResponse}
```

## Modelo de datos simplificado

```mermaid
erDiagram
  USER ||--o{ USER_ROLE : asigna
  ROLE ||--o{ USER_ROLE : pertenece
  USER ||--o{ QUERY_HISTORY : genera
  USER ||--o{ SAVED_QUERY : posee
  USER ||--o{ DASHBOARD : posee
  DASHBOARD ||--o{ DASHBOARD_WIDGET : contiene
  USER ||--o{ AUDIT_LOG : registra

  USER {
    uuid id PK
    string email UK
    string hashed_password
    bool is_active
  }
  ROLE {
    int id PK
    string name
  }
  SAVED_QUERY {
    uuid id PK
    uuid owner_id FK
    string name
    string sql
    string question
    json tags
    string visibility
  }
  DASHBOARD {
    uuid id PK
    uuid owner_id FK
    string title
    int grid_columns
    int row_height
  }
  DASHBOARD_WIDGET {
    uuid id PK
    uuid dashboard_id FK
    string sql
    json axes
    int width
    int height
  }
```

## Capas

- `router`: valida DTOs, aplica dependencias de autenticación/RBAC y delega al servicio.
- `service`: reglas de negocio, propiedad, visibilidad, auditoría y orquestación.
- `repository`: acceso SQLModel/SQLAlchemy sin commit.
- `UnitOfWork`: transacción por petición; los repositorios no confirman.
- `sql_guard` y `execution`: front-end único de validación y ejecución segura.
- `prompt_builder` y `jobs`: construcción controlada del prompt y eventos de progreso en memoria.
- `admin`: métricas agregadas solo para `admin` desde `GET /api/v1/admin/metrics`.

## Seguridad

- JWT HS256 con roles vigentes consultados en refresh.
- RBAC: lectura general para cualquier usuario autenticado; SQL manual, escrituras de dashboards y métricas admin restringidas a `analyst`/`admin` o `admin` según el caso.
- Consultas ejecutadas con `analyst_ro`, `search_path=demo,pg_catalog`, timeout y transacción de solo lectura.
- Errores HTTP y WebSocket usan `{"error": {"code", "message", "details"}}`.
- Detalles ampliados en [`threat-model.md`](threat-model.md).

## Contratos y generación de tipos

`backend/scripts/export_openapi.py` escribe `frontend/src/types/openapi.json`. `npm run generate:api` produce `frontend/src/types/api.generated.ts`; `frontend/src/types/api.ts` expone alias estables y normalizaciones. El CI compara ambos artefactos para impedir divergencia entre backend y frontend.

## Datos de demostración

`backend/seeds/demo_seed.py` carga el dataset `demo` con semilla fija y, además, crea o actualiza tres usuarios con `SEED_DEMO_PASSWORD`: `viewer@querylens.test`, `analyst@querylens.test` y `admin@querylens.test`. Cada usuario recibe exactamente uno de los roles `viewer`, `analyst` y `admin`.

## Calidad

- Backend: pytest con cobertura, Ruff check/format y mypy.
- Frontend: Vitest, ESLint, TypeScript, Prettier y Vite build.
- Pre-commit: higiene de archivos, Ruff y Prettier.
- CI: tres jobs (`backend`, `frontend`, `hooks`) con acciones fijadas por SHA.
