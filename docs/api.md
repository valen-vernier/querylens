# API y contrato WebSocket

## Convenciones

- Base local: `http://localhost:8000`.
- Autenticación: `Authorization: Bearer <access_token>` salvo `/auth/register`, `/auth/login`, `/health` y la query string del WebSocket.
- Errores HTTP: `{"error": {"code": "...", "message": "...", "details": {...}}}`.
- Roles: `viewer`, `analyst`, `admin`.

## Endpoints HTTP

| Método | Ruta | Roles | Descripción |
| --- | --- | --- | --- |
| `GET` | `/health` | público | Estado del servicio. |
| `POST` | `/auth/register` | público | Registro con rol `viewer`. |
| `POST` | `/auth/login` | público | Access y refresh tokens. |
| `POST` | `/auth/refresh` | refresh token | Reemite tokens leyendo roles vigentes. |
| `GET` | `/auth/me` | autenticado | Usuario actual. |
| `GET` | `/users` | `admin` | Listado de usuarios. |
| `GET` | `/users/me` | autenticado | Usuario actual por módulo `users`. |
| `PATCH` | `/users/{user_id}/roles` | `admin` | Reemplaza la lista completa de roles. |
| `GET` | `/api/v1/admin/metrics` | `admin` | Métricas agregadas de la plataforma. |
| `POST` | `/ask` | autenticado | Flujo síncrono NL→SQL de la Fase 6. |
| `POST` | `/api/v1/queries/ask` | autenticado | Encola el flujo NL→SQL y devuelve `job_id`. |
| `POST` | `/api/v1/sql/execute` | `analyst`, `admin` | Ejecuta SQL manual validada con `EXPLAIN` opcional. |
| `GET` | `/api/v1/history` | autenticado | Historial paginado del usuario. |
| `GET` | `/api/v1/history/{history_id}` | autenticado | Detalle de un evento de historial propio. |
| `GET` | `/api/v1/queries` | autenticado | Consultas guardadas propias y `shared`. |
| `POST` | `/api/v1/queries` | autenticado | Crea una consulta guardada validada. |
| `GET` | `/api/v1/queries/{saved_id}` | autenticado | Detalle de una consulta visible. |
| `PATCH` | `/api/v1/queries/{saved_id}` | propietario | Actualiza nombre, SQL, pregunta, etiquetas o visibilidad. |
| `DELETE` | `/api/v1/queries/{saved_id}` | propietario | Borra una consulta guardada. |
| `POST` | `/api/v1/queries/{saved_id}/execute` | autenticado | Revalida y ejecuta una consulta visible. |
| `GET` | `/api/v1/dashboards` | autenticado | Dashboards propios. |
| `POST` | `/api/v1/dashboards` | `analyst`, `admin` | Crea un dashboard. |
| `GET` | `/api/v1/dashboards/{dashboard_id}` | autenticado | Detalle con widgets. |
| `PATCH` | `/api/v1/dashboards/{dashboard_id}` | `analyst`, `admin` | Actualiza dashboard, incluida grilla. |
| `DELETE` | `/api/v1/dashboards/{dashboard_id}` | `analyst`, `admin` | Borra un dashboard. |
| `GET` | `/api/v1/dashboards/{dashboard_id}/widgets` | autenticado | Widgets del dashboard. |
| `POST` | `/api/v1/dashboards/{dashboard_id}/widgets` | `analyst`, `admin` | Crea un widget validado. |
| `PATCH` | `/api/v1/dashboards/{dashboard_id}/widgets/{widget_id}` | `analyst`, `admin` | Actualiza un widget. |
| `DELETE` | `/api/v1/dashboards/{dashboard_id}/widgets/{widget_id}` | `analyst`, `admin` | Borra un widget. |
| `POST` | `/api/v1/dashboards/{dashboard_id}/widgets/{widget_id}/data` | autenticado | Ejecuta un widget. |
| `POST` | `/api/v1/dashboards/{dashboard_id}/data` | autenticado | Ejecuta todos los widgets con timeout por widget. |
| `GET` | `/api/v1/schema/tables` | autenticado | Tablas del esquema `demo`. |
| `GET` | `/api/v1/schema/tables/{table}` | autenticado | Detalle de una tabla. |
| `GET` | `/api/v1/schema/tables/{table}/columns` | autenticado | Columnas. |
| `GET` | `/api/v1/schema/tables/{table}/keys` | autenticado | Claves. |
| `GET` | `/api/v1/schema/tables/{table}/indexes` | autenticado | Índices. |

## Métricas administrativas

`GET /api/v1/admin/metrics` devuelve un objeto con contadores no negativos:

```json
{
  "users": 3,
  "active_users": 2,
  "query_history": 10,
  "failed_queries": 1,
  "saved_queries": 4,
  "shared_queries": 2,
  "dashboards": 2,
  "widgets": 5,
  "audit_events": 8
}
```

`viewer` y `analyst` reciben `403` con la envoltura de error unificada.

## Flujo asíncrono

```bash
curl -X POST http://localhost:8000/api/v1/queries/ask \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"question": "ventas por estado", "limit": 100}'
```

Respuesta exacta:

```json
{"job_id": "<uuid>", "status": "received"}
```

## WebSocket

Conexión: `ws://localhost:8000/ws/ask?token=<access_token>`. El token también acepta `Authorization: Bearer`.

Mensajes que acepta el cliente:

```json
{"question": "ventas por estado", "limit": 100}
```

```json
{"job_id": "<uuid>"}
```

Mensajes que emite el servidor:

```json
{"type": "status", "status": "generating_sql"}
```

```json
{"type": "result", "data": {"sql": "...", "rows": [], "chart": {"kind": "table"}}}
```

```json
{"type": "error", "error": {"code": "...", "message": "...", "details": {}}}
```

Secuencia con éxito: `received → generating_sql → validating → executing → done`, seguida de `result`. Con error, se publica `error` y después el mensaje `error`. Un job terminado se reproduce completo a nuevos suscriptores; el socket se cierra al recibir `result` o `error`.

## Ejemplo de error

```json
{
  "error": {
    "code": "forbidden",
    "message": "Esta operación requiere rol admin",
    "details": {}
  }
}
```
