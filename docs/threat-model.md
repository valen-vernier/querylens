# Modelo de amenazas

## Alcance

QueryLens acepta preguntas en lenguaje natural, genera SQL, la valida y la ejecuta sobre PostgreSQL. El modelo cubre la API FastAPI, el frontend React, la base de datos, el proceso de seeds y el pipeline CI. Los jobs en memoria y la caché TTL quedan dentro del proceso de la API.

## Activos

- Credenciales JWT y contraseñas hash de `app.users`.
- Datos de negocio del esquema `demo` y metadatos del esquema `app`.
- SQL generada, historial, consultas guardadas, dashboards y eventos de auditoría.
- Claves de configuración (`JWT_SECRET_KEY`, proveedores LLM) y passwords de seed.

## Fronteras de confianza

```mermaid
flowchart LR
  U[Usuario autenticado] -->|HTTPS| FE[Frontend React]
  FE -->|Bearer JWT| API[FastAPI]
  API -->|analyst_ro / solo lectura| PG[(PostgreSQL)]
  API -->|prompt controlado| LLM[Proveedor LLM]
  CI[GitHub Actions] -->|build y tests| REPO[(Repositorio)]
```

## Amenazas y mitigaciones

| Amenaza | Mitigación |
| --- | --- |
| Inyección SQL desde NL→SQL o SQL manual | Guardián AST canónico: una sola `SELECT`, tablas permitidas de `demo`, sin `INTO`/bloqueos/catálogos, `LIMIT` obligatorio y revalidación de consultas guardadas al ejecutarlas. |
| Escalada de privilegios en base de datos | Ejecución con `SET LOCAL ROLE analyst_ro`, `search_path=demo,pg_catalog`, transacción de solo lectura y `statement_timeout`. El esquema `app` no es accesible para ese rol. |
| Acceso no autorizado a endpoints | JWT HS256, roles `viewer`/`analyst`/`admin`, `RoleChecker` para escritura de dashboards/SQL y métricas administrativas. Dueño y visibilidad se comprueban en el servicio. |
| Robo o reutilización de tokens | Access y refresh tokens con `exp`; el refresh vuelve a leer roles vigentes. El frontend renueva una sola vez ante `401` y cierra sesión si falla. |
| Fuga de secretos | Configuración solo por variables de entorno; `.env` ignorado; hooks de `detect-private-key` y CI con permisos `contents: read`. Nunca se registran claves en logs. |
| Abuso por consultas costosas | `DEFAULT_QUERY_LIMIT`, `MAX_QUERY_LIMIT`, `STATEMENT_TIMEOUT_SECONDS`, timeout por widget y caché TTL con clave por usuario, roles, SQL y `explain`. |
| Carreras o pérdida de consistencia en jobs | `JobStore` documentado como memoria por proceso; no se promete durabilidad distribuida. Los eventos se retransmiten por `job_id` a nuevos suscriptores. |
| Manipulación del pipeline de entrega | Acciones GitHub fijadas por SHA, verificación de OpenAPI y tipos generados, hooks pre-commit, Ruff, mypy, pytest y build en CI. |
| Answers engañosas del modelo | `LLM_PROVIDER=mock` por defecto en desarrollo; el prompt incluye esquema controlado y la salida siempre pasa por validación y ejecución acotada. |

## Riesgos residuales

- Los jobs y la caché no sobreviven a un reinicio ni se comparten entre réplicas; requieren Redis o una cola real para producción distribuida.
- WebSocket expone progreso por `job_id` a cualquier suscriptor autenticado del proceso; para multiusuario estricto debe asociarse `job_id` con `user_id`.
- El proveedor LLM puede alucinar columnas: la validación evita ejecución insegura, pero no garantiza que la respuesta responda a la pregunta.
- No hay límite de frecuencia distribuido; la implementación actual es en memoria por usuario.
