export type UserRole = "viewer" | "analyst" | "admin";

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: Record<string, unknown> | null;
  };
}

export interface HealthResponse {
  status: string;
}

export interface UserRead {
  id: string;
  email: string;
  is_active: boolean;
  roles: UserRole[];
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export type ChartKind = "table" | "bar" | "line" | "pie" | "metric";

export interface ChartSuggestion {
  kind: ChartKind;
  x: string | null;
  y: string | null;
}

export interface ExecutionResult {
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  duration_ms: number;
  chart: ChartSuggestion;
  explain: string[] | null;
}

export interface AskRequest {
  question: string;
  limit?: number;
}

export interface AskResponse extends ExecutionResult {
  id: string;
  question: string;
  generated_sql: string;
  limit: number;
}

export interface SqlExecuteRequest {
  sql: string;
  limit?: number;
  explain: boolean;
}

export interface SqlExecuteResponse extends ExecutionResult {
  sql: string;
}

export interface HistoryRead {
  id: string;
  question: string;
  generated_sql: string | null;
  status: string;
  duration_ms: number | null;
  error_message: string | null;
  created_at: string;
  finished_at: string | null;
}

export interface HistoryList {
  items: HistoryRead[];
  total: number;
}

export interface SavedQueryCreate {
  name: string;
  sql: string;
  description: string | null;
}

export interface SavedQueryUpdate {
  name?: string;
  sql?: string;
  description?: string | null;
}

export interface SavedQueryRead extends SavedQueryCreate {
  id: string;
  user_id: string;
  created_at: string;
  updated_at: string;
}

export interface SavedQueryList {
  items: SavedQueryRead[];
  total: number;
}

export interface SavedQueryExecuteRequest {
  limit?: number;
  explain: boolean;
}

export type WidgetType = "table" | "bar" | "line" | "pie" | "metric";

export interface DashboardCreate {
  title: string;
  description: string | null;
  layout: Record<string, unknown>;
}

export interface DashboardUpdate {
  title?: string;
  description?: string | null;
  layout?: Record<string, unknown>;
}

export interface DashboardRead extends DashboardCreate {
  id: string;
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface WidgetCreate {
  title: string;
  widget_type: WidgetType;
  sql: string;
  config: Record<string, unknown>;
  position: number;
}

export interface WidgetUpdate {
  title?: string;
  widget_type?: WidgetType;
  sql?: string;
  config?: Record<string, unknown>;
  position?: number;
}

export interface WidgetRead extends WidgetCreate {
  id: string;
  dashboard_id: string;
  created_at: string;
}

export interface DashboardDetail extends DashboardRead {
  widgets: WidgetRead[];
}

export interface WidgetDataRequest {
  limit?: number;
  explain: boolean;
}

export interface WsStatusMessage {
  type: "status";
  status: string;
}

export interface WsResultMessage {
  type: "result";
  data: AskResponse;
}

export interface WsErrorMessage {
  type: "error";
  error: ApiErrorBody["error"];
}

export type WsMessage = WsStatusMessage | WsResultMessage | WsErrorMessage;
