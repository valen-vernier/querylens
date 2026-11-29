# AGENTS.md

QueryLens: plataforma de análisis de datos con NL→SQL sobre PostgreSQL.

## Estado

- Fase 1 (scaffolding, Docker Compose, config, Alembic y modelos): completada y verificada.
- Fase 2 (auth con refresh, users, RBAC, proveedores LLM, validación y ejecución SQL, `/ask` y frontend mínimo): completada y verificada.
- Fase 3 (esquema `demo`, seed reproducible, `schema_catalog` y rol `analyst_ro`): completada y verificada contra PostgreSQL local.
- Fase 4 (`sql_guard`, ejecución segura con EXPLAIN y gráficos, SQL manual): completada y verificada.
- Fase 5 (historial, consultas guardadas, dashboards/widgets y WebSocket `/ws/ask`): completada y verificada.
- Fase 6 (frontend completo: historial, consultas guardadas, SQL manual, gráficos, dashboards y WebSocket): completada y verificada.
- Paso 0 (2026-11-29): contrato NL→SQL auditado y corregido; `prompt_builder`, jobs asíncronos y `POST /api/v1/queries/ask` implementados.
- Fase 7 (metadatos de consultas guardadas, dashboards concurrentes, caché TTL y auditoría): completada y verificada.
- Fase 8 (tipos desde OpenAPI, reorganización frontend, refresh JWT, `useWebSocket`, job por HTTP/WS y grilla de dashboards): completada y verificada.
- Fase 9 (CI por SHA, pre-commit, licencia, docs, seed de usuarios por rol y métricas admin): completada y verificada en local. No hacer `git push` sin autorización explícita del usuario.
- No avanzar a la siguiente fase sin tests y linters en verde.

## Convenciones

- Idioma de documentación y mensajes de commit: español para docs; `Conventional Commits` en inglés (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
- Python 3.12, type hints completos en código público, docstrings en funciones y clases públicas. Sin `Any` salvo límites inevitables de librerías; justificarlo si aparece.
- mypy strict en `app/core`, `app/db` y `app/modules/*/service.py|repository.py`.
- Pydantic v2 + pydantic-settings. Configuración solo desde variables de entorno / `.env`; nunca secretos en el repo.
- SQLModel/SQLAlchemy 2.0 async. Esquemas: `app` (interno) y `demo` (consultable). Nunca `create_all`; Alembic es la única fuente de DDL.
- Capas por módulo: `router → service → repository`; transacciones mediante `UnitOfWork`. Los repositorios no hacen commit.
- Proveedores LLM: `Protocol` `LLMProvider`, implementaciones `AnthropicProvider` y `MockProvider`; selección por `LLM_PROVIDER` (default `mock`).
- errores HTTP unificados: `{"error": {"code": "...", "message": "...", "details": {...}}}`.
- TypeScript estricto (`strict: true`), sin `any`; usar `unknown` y estrechar tipos. Componentes funcionales y hooks.
- Tailwind CSS v4 con plugin de Vite; dark mode por clase.
- No inventar APIs: verificar versiones/documentación antes de incorporar dependencias.

## Contrato exacto de API y WebSocket (Paso 0, 2026-11-29)

### Rutas HTTP reales

- Sin prefijo: `/health`, `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/me`, `/users`, `/users/me`, `PATCH /users/{user_id}/roles`, `POST /ask`.
- Bajo `/api/v1`: `/history`, `/queries`, `/queries/ask`, `/dashboards`, `/schema`, `/sql/execute`, `/admin/metrics`.
- Bajo `/api/v1/queries`: `GET`/`POST` en `""`, `GET`/`PATCH`/`DELETE` en `/{saved_id}`, `POST /{saved_id}/execute` y `POST /ask`.
- Bajo `/api/v1/dashboards`: CRUD de dashboards y widgets anidados, `POST /{dashboard_id}/widgets/{widget_id}/data` y `POST /{dashboard_id}/data` para ejecución batch.
- Bajo `/api/v1/schema`: `/tables`, `/tables/{table}`, `/tables/{table}/columns`, `/tables/{table}/keys`, `/tables/{table}/indexes`.
- WebSocket: `/ws/ask?token=<access_token>`; el token también puede venir en `Authorization: Bearer`.

### Flujo NL→SQL

- Sync: `POST /ask` conserva la respuesta directa `AskResponse` para compatibilidad con la Fase 6.
- Async: `POST /api/v1/queries/ask` devuelve `202` con `{"job_id": "<uuid>", "status": "received"}` y ejecuta el pipeline en `BackgroundTasks`.
- `app.core.prompt_builder.build_prompt(question, schema_hint)` compone el system prompt usado por `AnthropicProvider`; `MockProvider` devuelve `SELECT 1 AS answer` sin red.
- `app.modules.jobs.manager.JobStore` guarda los eventos en memoria por proceso; no es distribuido y se documenta así para no prometer persistencia.
- Secuencia de estados con éxito: `received → generating_sql → validating → executing → done`, seguida de `{"type":"result","data":AskResponse}`.
- Secuencia con error: estados ya publicados, `error`, y `{"type":"error","error":{"code","message","details"}}` con la envoltura unificada.
- Mensajes WS reales: `{"type":"status","status":"..."}`, `{"type":"result","data":{...}}` y `{"type":"error","error":{...}}`.
- `/ws/ask` acepta `{"question":"...","limit":100}` para ejecutar en vivo o `{"job_id":"<uuid>"}` para reproducir y suscribirse a un job existente.
- Un job terminado se reproduce completo a nuevos suscriptores; el socket se cierra al recibir `result` o `error`.

## Estructura

```text
querylens/
├── backend/
│   ├── app/core/prompt_builder.py
│   ├── app/core/cache.py
│   ├── app/{core,db,modules,ws}
│   │   └── modules/jobs/{manager.py,router.py,schemas.py}
│   ├── migrations/{env.py,script.py.mako,versions/}
│   │   └── 20261129a003_phase7_metadata.py
│   ├── scripts/export_openapi.py
│   ├── seeds/
│   └── tests/{unit,integration,e2e}
├── frontend/src/{app,features,shared,types,test}
│   └── types/{openapi.json,api.generated.ts}
├── docs/{threat-model.md,architecture.md,api.md}
├── .github/workflows/ci.yml
├── .pre-commit-config.yaml
├── LICENSE
├── docker-compose.yml
└── AGENTS.md
```

## Decisiones de arquitectura (Fase 1)

- Un único engine asíncrono `postgresql+psycopg://`; Alembic usa el mismo `DATABASE_URL` desde settings, no desde `alembic.ini`.
- Modelos internos en esquema `app` con UUID v4 generado en Python; nombres de constraints con convención determinista para poder hacer `downgrade`.
- `roles` es tabla con relación N:M a `users` (`user_roles`) para soportar viewer/analyst/admin sin migration al cambiar permisos.
- Estados y tipos enumerados se guardan como `VARCHAR` + `CHECK` para evitar tipos ENUM nativos y simplificar evolución.
- Columnas JSONB tipadas como `dict[str, object]` en límites de persistencia; se validan en esquemas Pydantic antes de entrar al dominio.
- `UnitOfWork` expone `commit()`, `rollback()` y `flush()` sobre `AsyncSession`; inyectar siempre por dependencia de FastAPI.
- Node 20.20.2 verificado localmente (mínimo declarado `>=20.19.0`): se fijan React Router 7.x, Vitest 4.1.x y jsdom 27.x por compatibilidad de `engines` (React Router 8 y Vitest 5 exigen Node 22+). Vite resuelve 8.4.0 desde el rango `^8.3.8`.
- Las relaciones N:M de SQLModel se declaran con `list["User"]` y sin `from __future__ import annotations`; `Mapped[...]` no es parte de la API pública de SQLModel y rompe la resolución de `Relationship`.

## Decisiones de arquitectura (Fase 2)

- `auth` usa JWT HS256 con `sub`, `roles`, `type` y `exp`; contraseñas con passlib/bcrypt; registro crea los roles internos `viewer`, `analyst` y `admin`.
- Las dependencias FastAPI usan `Annotated` para evitar valores por defecto `Depends(...)` y mantener Ruff B008 en verde.
- Los repositorios consultan con `sqlmodel.col` para que mypy entienda las comparaciones de atributos tipados como valores Python.
- `validate_sql` usa sqlglot: una sola sentencia `SELECT`, solo esquema `demo`, sin `INTO`, sin bloqueos, sin funciones peligrosas y con `LIMIT` obligatorio.
- El executor fija `search_path=demo`, `statement_timeout`, `transaction_read_only` y devuelve columnas desde `result.keys()`.
- Historial y auditoría se registran en el esquema `app`; la transacción se confirma solo al terminar el flujo, incluso cuando la validación falla.
- La limitación de frecuencia es en memoria por usuario para la Fase 2; sustituir por una implementación distribuida si se escala el backend.
- Anthropic usa `POST /v1/messages` con `anthropic-version: 2023-06-01`; modelo por defecto `claude-sonnet-5-5`.
- El frontend usa alias `@` en TypeScript y Vite, guarda tokens en `localStorage` y envía `Authorization: Bearer ...` en las peticiones.
- `POST /auth/refresh` valida el token de refresco y reemit tokens leyendo los roles vigentes de la base; `RoleAssignment` restringe los roles a `viewer`/`analyst`/`admin` sin duplicados.
- El módulo `users` expone listado y cambio de roles solo para `admin` (`RoleChecker`); `/users/me` sirve a cualquier rol autenticado.
- Las relaciones `list[Role]` de SQLModel no son compatibles con `selectinload` bajo mypy; se cargan con `session.refresh(obj, attribute_names=["roles"])`.

## Decisiones de arquitectura (Fase 3)

- La migración `20261128a002` crea el esquema `demo` con siete tablas, `v_sales_daily`, `mv_top_products` (índice único para `REFRESH CONCURRENTLY`) y los índices `ix_orders_customer_date`, `ix_orders_date_status`, `ix_order_items_product`, `ix_products_category`, entre otros.
- `analyst_ro` es un rol `NOLOGIN` con `USAGE` en `demo` y `SELECT` en tablas/vistas; el usuario migrador recibe memberships para poder hacer `SET ROLE`. No tiene acceso al esquema `app`.
- El seed usa Faker con semilla fija y fechas límite fijas (`2023-01-01` a `2026-11-28`), lotes de 2000 filas y `TRUNCATE ... RESTART IDENTITY` en `--reset`; sin fechas fijas el hash de los datos variaba entre ejecuciones.
- En Windows, psycopg 3 asíncrono exige `SelectorEventLoop`; `app.core.event_loop.use_selector_event_loop()` se invoca en Alembic, seed y `tests/conftest.py`. Uvicorn ya configura este loop por sí mismo.
- `schema_catalog` consulta `pg_catalog`/`information_schema` con parámetros ligados; los nombres de tabla se validan con `^[A-Za-z_][A-Za-z0-9_]*$` antes de construir filtros dinámicos.
- Los endpoints del catálogo viven bajo `/api/v1/schema` y son accesibles para `viewer`, `analyst` y `admin`.

## Decisiones de arquitectura (Fase 4)

- `app.modules.sql_guard.validator` es el guardián AST canónico: una sola `SELECT`, esquema `demo`, lista blanca de tablas, CTE permitidas salvo recursivas, sin funciones peligrosas, sin `INTO`/bloqueos/catálogos del sistema, con `LIMIT` literal cuando se envía y `LIMIT` por defecto cuando no se envía.
- La batería del guardián cubre 57 payloads maliciosos y 23 consultas válidas; `app.modules.ask.validator` quedó como re-export de compatibilidad.
- `app.modules.execution.executor` fija `SET LOCAL ROLE analyst_ro`, `search_path=demo,pg_catalog`, `statement_timeout` y `transaction_read_only` antes de ejecutar; el plan opcional se obtiene con `EXPLAIN (ANALYZE, BUFFERS)`.
- La heurística de gráfico usa el tipo de la primera fila: temporal+número → `line`, categoría+número → `bar`, un número → `metric`, categoría → `pie`, resto → `table`; se expone en `/ask` y en `SqlExecuteResponse`.
- `POST /api/v1/sql/execute` permite SQL manual solo a `analyst`/`admin` y pasa por el mismo guardián que el flujo NL→SQL.
- `app.modules.ask.executor` quedó como re-export de compatibilidad; `AskResponse` incorpora `chart` y `explain` sin romper clientes anteriores.

## Decisiones de arquitectura (Fase 5)

- `app.modules.history` expone `/api/v1/history` y `/api/v1/queries`; todas las consultas se filtran por `user_id` y una consulta guardada solo puede ejecutarse pasando de nuevo por el guardián AST.
- Los nombres de consultas guardadas son únicos por usuario; crear, borrar y ejecutar registra eventos en `app.audit_log`.
- `app.modules.dashboards` expone `/api/v1/dashboards` con widgets anidados; lectura para `viewer`/`analyst`/`admin` y escritura solo para `analyst`/`admin`.
- La SQL de un widget se valida al crear, actualizar y ejecutar; la propiedad del dashboard se comprueba antes de cualquier operación sobre sus widgets.
- `AskService.ask(..., progress=...)` acepta un `ProgressCallback` opcional sin romper el endpoint HTTP; emite `generating_sql`, `validating`, `executing`, `done` y `error`.
- `/ws/ask` acepta el token por query string (`?token=`) o por `Authorization: Bearer`, envía mensajes `status`, `result` y `error` con la envoltura de error unificada, y usa su propia sesión de base de datos.

## Decisiones de arquitectura (Fase 6)

- `types/api.ts` refleja los esquemas Pydantic reales: `chart`/`explain` en `AskResponse`, DTOs de historial, consultas guardadas, dashboards/widgets, ejecución SQL y mensajes del WebSocket. No se agregaron dependencias: se usan las versiones ya verificadas de TanStack Query, Recharts, CodeMirror y React Router.
- El cliente mantiene las rutas exactas del backend: `/auth`, `/users`, `/ask` y `/ws/ask` sin `/api/v1`; `/api/v1/history`, `/api/v1/queries`, `/api/v1/dashboards`, `/api/v1/schema` y `/api/v1/sql` con ese prefijo. Se añadieron `postJson`, `patchJson` y `deleteVoid` sobre `apiFetch`, conservando la envoltura `ApiError`.
- `RequireAuth` acepta roles opcionales; `/sql` exige `analyst`/`admin` y el resto de pantallas exige sesión. La navegación oculta SQL manual a `viewer`, reflejando el RBAC del backend sin duplicar reglas de negocio.
- Las claves de TanStack Query están centralizadas en `queryKeys.ts`; las mutaciones invalidan historial, consultas guardadas y dashboards tras crear, actualizar o borrar. El resumen de errores usa `describeError`/`firstError` para mostrar mensajes de la envoltura unificada.
- `ResultView`, `ResultTable` y `ResultChart` son compartidos por `/ask`, consultas guardadas, SQL manual, widgets y WebSocket. `ResultChart` interpreta `chart.kind` (`metric` como número grande y `bar`/`line`/`pie` con Recharts de ancho fijo); la tabla siempre queda disponible como respaldo.
- El editor SQL usa `EditorView` re-exportado por `codemirror` y `sql({ dialect: PostgreSQL })` de `@codemirror/lang-sql`, sin imports de paquetes transitivos no declarados. En tests se reemplaza por un `<textarea>` para evitar depender del DOM de CodeMirror.
- `shared/ws.ts` construye `ws(s)://.../ws/ask?token=` desde `VITE_API_URL` y valida los mensajes `status`, `result` y `error`. `AskWebSocketPage` muestra la secuencia de estados, el resultado final y errores con el mismo formato que HTTP; cierra el socket al recibir resultado/error y al desmontarse.
- Los dashboards se consumen con lista y detalle por ruta (`/dashboards/:dashboardId`); la creación y borrado de widgets respeta que el backend limita dashboards y widgets a su `owner_id`, incluso para `admin`.

## Decisiones de arquitectura (Fase 7)

- `SavedQuery` incorpora `question` (texto NL opcional), `tags` (JSONB normalizado como lista de strings sin vacíos) y `visibility` con `CHECK IN ('private','shared')`; `Dashboard` añade `grid_columns`/`row_height` y `DashboardWidget` añade `axes`/`width`/`height`, todos con `CHECK` de rangos.
- `HistoryService` filtra lecturas y ejecuciones por `(owner_id OR visibility='shared')`, pero update/delete siguen exigiendo propiedad; `execute_saved` vuelve a pasar por `validate_sql`, por lo que una SQL maliciosa persistida se rechaza antes de ejecutarse.
- `POST /api/v1/dashboards/{dashboard_id}/data` usa `asyncio.gather(..., return_exceptions=True)`: cada widget valida su SQL, aplica `wait_for` con `widget_timeout_seconds` (o `timeout_seconds` de la request) y devuelve un `WidgetExecutionItem` con `status=ok|error` y su `ErrorBody`.
- `app.core.cache.TTLCache[T]` es una caché en memoria con reloj inyectable; la instancia `dashboard_cache` es compartida por el proceso y su clave es SHA-256 de usuario + roles efectivos + SQL validada + `explain`.
- `execute_widget` usa la misma caché solo cuando el router pasa los roles del usuario (`viewer`, `analyst`, `admin`); los clientes internos que no pasan roles mantienen el comportamiento directo de la Fase 5.
- Toda ejecución de dashboard escribe un evento `execute_dashboard_widget` por widget con `tables`, `cached` y, en error, `code`/`reason`; se confirma una sola vez al finalizar el batch.
- La migración `20261129a003` depende de `20261128a002`, añade las columnas y constraints anteriores en esquema `app`, y los elimina en orden inverso en `downgrade`.
- `.env.example` documenta `WIDGET_TIMEOUT_SECONDS=5` y `DASHBOARD_CACHE_TTL_SECONDS=60`; no se añadieron dependencias nuevas.

## Decisiones de arquitectura (Fase 8)

- `backend/scripts/export_openapi.py` escribe `frontend/src/types/openapi.json`; `npm run generate:api` produce `frontend/src/types/api.generated.ts` con `openapi-typescript`. El archivo generado no se edita a mano y `types/api.ts` expone alias estables y normaliza `chart`/`explain` a campos requeridos para el frontend.
- La estructura `features/{auth,ask,sql-editor,schema-explorer,history,dashboards,admin}` y `shared/{ui,hooks,api,utils}` es la fuente de verdad; los archivos antiguos quedan como re-exports delgados para no romper imports.
- `shared/api/client.ts` centraliza `apiFetch`, `postJson`, `patchJson` y `deleteVoid`. Ante un `401` con access y refresh tokens disponibles, refresca una sola vez, reintenta la petición original y emite `UNAUTHORIZED_EVENT` si el refresh falla; `useAuth` limpia la sesión al recibirlo.
- `shared/hooks/useWebSocket.ts` encapsula `connect`/`close`, backoff exponencial, `stopOnTerminal` y la clave `key` para forzar reconexiones. `AskWebSocketPage` y `useQueryJob` lo reutilizan; `/ask/job` encola con `POST /api/v1/queries/ask` y reproduce por `job_id`.
- `SchemaExplorerPage` consume `/api/v1/schema/tables` y `/tables/{table}`; `AdminPage` lista `/users` y envía `PATCH /users/{user_id}/roles` con la lista completa de roles, respetando los ya asignados.
- Los dashboards usan `react-grid-layout` 2.3.0 vía imports `legacy` (`Responsive`/`WidthProvider`), con 12 columnas por defecto y `row_height` del backend. `onDragStop`/`onResizeStop` persisten `position`, `width` y `height` con `PATCH` y solo están habilitados para `analyst`/`admin`.
- Se agregaron `openapi-typescript@7.13.0` y `react-grid-layout@2.3.0` con `--save-exact`; no se añadieron otras dependencias.

## Decisiones de arquitectura (Fase 9)

- `.github/workflows/ci.yml` separa `backend`, `frontend` y `hooks`; usa `actions/checkout` y `actions/setup-node` fijados por SHA, `astral-sh/setup-uv` fijado por SHA, Python 3.12 y Node 20.20.2.
- No existe `backend/uv.lock` y `uv` no está en el `PATH` local, por lo que CI usa `uv sync --extra dev` sin `--frozen`; el pipeline local usa `.venv\Scripts\python -m ...`.
- CI comprueba que `scripts/export_openapi.py` no cambia `frontend/src/types/openapi.json` y que `npm run generate:api` no cambia `api.generated.ts`; cualquier divergencia falla el build.
- `.pre-commit-config.yaml` usa `pre-commit-hooks` v6.0.0, `ruff-pre-commit` v0.17.6 y un hook local de Prettier; no incluye mypy porque la verificación estricta vive en CI y en el pipeline backend.
- `LICENSE` es MIT y la documentación profesional vive en `docs/{threat-model,architecture,api}.md`; `README.md` incluye diagramas Mermaid y enlaces a esos documentos.
- `app.modules.admin` calcula `AdminMetrics` con `func.count` sobre modelos SQLModel; `GET /api/v1/admin/metrics` exige rol `admin` mediante `RoleChecker`.
- `SEED_DEMO_PASSWORD` tiene valor por defecto solo para demostración; `seeds.demo_seed.py` crea o actualiza `viewer@querylens.test`, `analyst@querylens.test` y `admin@querylens.test` con exactamente un rol cada uno y lo invoca desde `run_seed()`.

## Versiones verificadas (2026-11-27)

Python: FastAPI 0.165.0, SQLModel 0.0.50, SQLAlchemy 2.0.58, Alembic 1.20.1, Pydantic 2.14.4,
pydantic-settings 2.16.3, sqlglot 30.35.0, psycopg 3.3.9, PyJWT 2.15.1, passlib 1.9.5,
bcrypt 5.0.0, pytest 9.2.0, pytest-asyncio 1.5.0, httpx 0.29.0, testcontainers 4.15.0,
Ruff 0.17.6, mypy 2.4.1, pre-commit 4.7.0.

Frontend: React 19.3.1, React Router 7.18.7, Vite 8.4.0, TypeScript 5.9.3, Tailwind 4.3.5,
 TanStack Query 5.107.1, Recharts 3.11.2, CodeMirror 6.10.0, Vitest 4.1.12, ESLint 10.16.0,
 Prettier 3.10.1, jsdom 27.4.0.
 Añadidas el 2026-11-29: openapi-typescript 7.13.0, react-grid-layout 2.3.0.
 Acciones fijadas en CI: checkout v7.0.1 (`3d3c42e5aac5ba805825da76410c181273ba90b1`), setup-uv v10.4.0 (`1db35dd8eee11c5894872e0b383ae6c406cf738d`) y setup-node v7.1.0 (`949feb2413d6458794dcd2491c4babbbce0c15c1`).

## Comandos

Raiz:

```bash
docker compose up --build
docker compose down -v
```

Backend (desde `backend/`):

```bash
python -m uv venv --python 3.12 .venv
python -m uv pip install --python .venv\Scripts\python.exe -e ".[dev]"   # Windows; el venv no incluye pip
.venv\Scripts\alembic upgrade head
.venv\Scripts\python -m seeds.demo_seed --orders 100000 --reset
.venv\Scripts\uvicorn app.main:app --reload
.venv\Scripts\python -m pytest
.venv\Scripts\python -m pytest --cov=app --cov-report=term-missing
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format --check .
.venv\Scripts\python -m mypy app
```

Frontend (desde `frontend/`):

```bash
npm install
npm run generate:api  # Solo tras cambiar el OpenAPI del backend
npm run dev
npm run test
npm run lint
npm run typecheck
npm run build
npm run format:check
```

## Verificación Fase 1

- Backend: `23 passed, 1 skipped`; `ruff check`, `ruff format --check` y `mypy app` en verde.
- Alembic: `upgrade head --sql` genera el DDL de `app` sin conexión a base de datos.
- Frontend: `lint`, `typecheck`, `test`, `build` y `format:check` en verde.

## Verificación Fase 2 (auditoría 2026-11-28)

- Backend: `71 passed, 1 skipped`; cobertura `89%`; `ruff check`, `ruff format --check` y `mypy app` en verde.
- Frontend: `6 tests passed`; `lint`, `typecheck`, `test`, `build` y `format:check` en verde.
- Endpoints cubiertos por tests HTTP: `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/me`, `/users`, `/ask`; RBAC 403 verificado para viewer.

## Verificación Fase 3 (2026-11-28)

- Backend: `89 passed, 3 skipped` (integración sin Docker); cobertura `89%`; `ruff`, `format` y `mypy` en verde.
- `docker-compose.yml` fija PostgreSQL 16; la verificación local se hizo además contra una instancia temporal PostgreSQL 18.3: `alembic upgrade head` aplica ambas migraciones; seed de 200 órdenes genera 516 items, 189 productos en `mv_top_products` y 143 días en `v_sales_daily`.
- Seed con `--seed 42 --reset` produce el mismo MD5 de `demo.orders` en dos ejecuciones.
- `SET ROLE analyst_ro` permite `SELECT` en `demo` y deniega `INSERT` y el acceso a `app`.
- `schema_catalog` listó 9 relaciones, 5 columnas de `orders`, 2 claves y 3 índices contra la base real.

## Verificación Fase 4 (2026-11-28)

- Backend: `183 passed, 3 skipped` (integración sin Docker); cobertura `92%`; `ruff check`, `ruff format --check` y `mypy app` en verde.
- Frontend sin cambios: `6 tests passed`; `lint`, `typecheck`, `format:check` y `build` en verde.
- Cubierto `POST /api/v1/sql/execute` con RBAC (analyst 200, viewer 403), validación previa del servicio y heurística de gráfico.

## Verificación Fase 5 (2026-11-28)

- Backend: `209 passed, 3 skipped` (integración sin Docker); cobertura `87%`; `ruff check`, `ruff format --check` y `mypy app` en verde.
- Frontend sin cambios: `6 tests passed`; `lint`, `typecheck`, `format:check` y `build` en verde.
- Cubiertos historial y consultas guardadas (RBAC viewer, 404 unificado), dashboards (viewer lee/ejecuta, analyst escribe) y WebSocket (estados, resultado y errores).

## Verificación Fase 6 (2026-11-29)

- Backend sin cambios: `209 passed, 3 skipped` (integración sin Docker); cobertura `87%`; `ruff check`, `ruff format --check` y `mypy app` en verde.
- Frontend: `19 tests passed` en 13 archivos; `lint`, `typecheck`, `format:check` y `build` en verde.
- El build emite una advertencia no bloqueante de chunk mayor a 500 kB por incluir Recharts y CodeMirror en el bundle principal; no afecta la compilación ni los tests.
- Cubiertos navegación y guardia por roles, historial paginado, CRUD y ejecución de consultas guardadas, ejecución SQL manual con EXPLAIN, rendimiento de gráficos y tabla, dashboards con widgets ejecutables y flujo WebSocket con estados y resultado.

## Verificación Paso 0 (2026-11-29)

- Backend: `217 passed, 3 skipped`; cobertura `87%`; `ruff check`, `ruff format --check` y `mypy app` en verde.
- Sin dependencias nuevas: `prompt_builder` y `jobs` usan solo la librería estándar y los contratos Pydantic/FastAPI ya presentes.
- Comprobado por tests: secuencia completa `received → generating_sql → validating → executing → done` vía `POST /api/v1/queries/ask`, reproducción por `job_id` en `/ws/ask`, envoltura de error y prompt construido con esquema y pregunta.
- `POST /ask`, `/api/v1/*` y `/ws/ask` siguen con sus rutas y contratos anteriores; la UI Fase 6 no requiere cambios.
- `docker compose config --quiet` pasa, pero `docker info` confirma que el daemon sigue sin estar disponible; no se levantó el stack ni se hizo smoke real con PostgreSQL.
- Pendiente para Fase 9: `docs/`, `.github/workflows/ci.yml`, `.pre-commit-config.yaml`, `LICENSE`, seed de usuarios por rol y endpoints de métricas/admin; no existen hoy y no se inventaron.

## Verificación Fase 7 (2026-11-29)

- Backend: `234 passed, 3 skipped` (integración sin Docker); cobertura `86%`; `ruff check`, `ruff format --check` y `mypy app` en verde.
- Frontend sin cambios de código: `19 tests passed` en 13 archivos; `lint`, `typecheck`, `format:check` y `build` en verde.
- Cubiertos caché TTL, migración `20261129a003`, visibilidad `shared` con RBAC, auditoría de update, SQL maliciosa persistida rechazada al ejecutar, ejecución batch con errores aislados, timeout por widget, clave de caché por usuario/roles/SQL y endpoint HTTP batch.
- El warning `StarletteDeprecationWarning` sobre `HTTP_422_UNPROCESSABLE_ENTITY` sigue siendo no bloqueante y no se cambió en esta fase.

## Verificación Fase 8 (2026-11-29)

- Backend sin cambios: `234 passed, 3 skipped`; cobertura `86%`; `ruff check`, `ruff format --check` y `mypy app` en verde.
- Frontend: `27 tests passed` en 18 archivos; `lint`, `typecheck`, `format:check` y `build` en verde.
- Generados `openapi.json`/`api.generated.ts` desde el backend sin editar el archivo generado; el build emite únicamente el warning no bloqueante de chunk mayor a 500 kB.
- Cubiertos refresh JWT con reintento 401 y limpieza de sesión, backoff de `useWebSocket`, flujo `/ask/job` HTTP + WS, explorador de esquema, administración de roles con lista completa y persistencia de layout de dashboards.
- Requiere `ResizeObserver` simulado en `src/test/setup.ts` para el grid de `react-grid-layout` bajo jsdom.

## Verificación Fase 9 (2026-11-29)

- Backend: `236 passed, 3 skipped` (integración sin Docker); cobertura `86%`; `ruff check`, `ruff format --check`, `mypy app` y `alembic upgrade head --sql` en verde.
- Frontend: `27 tests passed` en 18 archivos; `lint`, `typecheck`, `format:check` y `build` en verde; warning no bloqueante de chunk mayor a 500 kB.
- Pre-commit: todos los hooks pasan con `backend\.venv\Scripts\pre-commit.exe run --all-files`, incluidos Ruff, Prettier, YAML/JSON/TOML y detección de claves privadas.
- Cubiertos `GET /api/v1/admin/metrics` para admin (200) y viewer (403); la UI `/admin` muestra contadores de métricas.
- OpenAPI y tipos frontend regenerados después de añadir el endpoint admin; `git diff --check` sin errores.
- CI no ejecutada en GitHub: el repo local no tiene `uv.lock`, por eso el workflow resuelve dependencias con `uv sync --extra dev`.

## Entorno local verificado

- Docker CLI 29.5.3 instalado, pero el daemon no está disponible (`npipe:////./pipe/dockerDesktopLinuxEngine`). Los tests de integración con testcontainers quedan configurados y se ejecutan cuando el daemon esté activo.
- Git 2.56.1 instalado vía winget; binario en `C:\Facultad\Git\cmd\git.exe`.
- Python del sistema es 3.11.9; el proyecto exige 3.12 y se valida con intérprete 3.12 instalado localmente.
