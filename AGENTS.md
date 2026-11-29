# AGENTS.md

QueryLens: plataforma de análisis de datos con NL→SQL sobre PostgreSQL.

## Estado

- Fase 1 (scaffolding, Docker Compose, config, Alembic y modelos): completada y verificada.
- Fase 2 (auth con refresh, users, RBAC, proveedores LLM, validación y ejecución SQL, `/ask` y frontend mínimo): completada y verificada.
- Fase 3 (esquema `demo`, seed reproducible, `schema_catalog` y rol `analyst_ro`): completada y verificada contra PostgreSQL local.
- Fase 4 (`sql_guard`, ejecución segura con EXPLAIN y gráficos, SQL manual): completada y verificada.
- Fase 5 (historial, consultas guardadas, dashboards/widgets y WebSocket `/ws/ask`): completada y verificada.
- Fase 6 (frontend completo: historial, consultas guardadas, SQL manual, gráficos, dashboards y WebSocket): completada y verificada.
- Fases 7-9: pendientes. No hacer `git push` sin autorización explícita del usuario.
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

## Estructura

```text
querylens/
├── backend/
│   ├── app/{core,db,modules,ws}
│   ├── migrations/{env.py,script.py.mako,versions/}
│   ├── seeds/
│   └── tests/{unit,integration,e2e}
├── frontend/src/{app,features,shared,types}
├── docs/
├── docker-compose.yml
└── .github/workflows/ci.yml
```

## Decisiones de arquitectura (Fase 1)

- Un único engine asíncrono `postgresql+psycopg://`; Alembic usa el mismo `DATABASE_URL` desde settings, no desde `alembic.ini`.
- Modelos internos en esquema `app` con UUID v4 generado en Python; nombres de constraints con convención determinista para poder hacer `downgrade`.
- `roles` es tabla con relación N:M a `users` (`user_roles`) para soportar viewer/analyst/admin sin migration al cambiar permisos.
- Estados y tipos enumerados se guardan como `VARCHAR` + `CHECK` para evitar tipos ENUM nativos y simplificar evolución.
- Columnas JSONB tipadas como `dict[str, object]` en límites de persistencia; se validan en esquemas Pydantic antes de entrar al dominio.
- `UnitOfWork` expone `commit()`, `rollback()` y `flush()` sobre `AsyncSession`; inyectar siempre por dependencia de FastAPI.
- Node 20.20.2: se fijan React Router 7.x, Vitest 4.1.x y jsdom 27.x por compatibilidad de `engines` (React Router 8 y Vitest 5 exigen Node 22+). Vite resuelve 8.4.0 desde el rango `^8.3.8`.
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

- `app.modules.sql_guard.validator` es el guardián AST canónico: una sola `SELECT`, esquema `demo`, lista blanca de tablas, CTE permitidas salvo recursivas, sin funciones peligrosas, sin `INTO`/bloqueos/catálogos del sistema y con `LIMIT` literal obligatorio.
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

## Versiones verificadas (2026-11-27)

Python: FastAPI 0.165.0, SQLModel 0.0.50, SQLAlchemy 2.0.58, Alembic 1.20.1, Pydantic 2.14.4,
pydantic-settings 2.16.3, sqlglot 30.35.0, psycopg 3.3.9, PyJWT 2.15.1, passlib 1.9.5,
bcrypt 5.0.0, pytest 9.2.0, pytest-asyncio 1.5.0, httpx 0.29.0, testcontainers 4.15.0,
Ruff 0.17.6, mypy 2.4.1, pre-commit 4.7.0.

Frontend: React 19.3.1, React Router 7.18.7, Vite 8.4.0, TypeScript 5.9.3, Tailwind 4.3.5,
 TanStack Query 5.107.1, Recharts 3.11.2, CodeMirror 6.10.0, Vitest 4.1.12, ESLint 10.16.0,
 Prettier 3.10.1, jsdom 27.4.0.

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
- PostgreSQL 18.3 local temporal: `alembic upgrade head` aplica ambas migraciones; seed de 200 órdenes genera 516 items, 189 productos en `mv_top_products` y 143 días en `v_sales_daily`.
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

## Entorno local verificado

- Docker CLI 29.5.3 instalado, pero el daemon no está disponible (`npipe:////./pipe/dockerDesktopLinuxEngine`). Los tests de integración con testcontainers quedan configurados y se ejecutan cuando el daemon esté activo.
- Git 2.56.1 instalado vía winget; binario en `C:\Facultad\Git\cmd\git.exe`.
- Python del sistema es 3.11.9; el proyecto exige 3.12 y se valida con intérprete 3.12 instalado localmente.
