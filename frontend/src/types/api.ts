import type { components } from "./api.generated";

type Schemas = components["schemas"];

export type UserRole = "viewer" | "analyst" | "admin";
export type ApiErrorBody = Schemas["ErrorBody"];
export type HealthResponse = Record<string, string>;
export type UserRead = Omit<Schemas["UserRead"], "roles"> & { roles: UserRole[] };
export type TokenResponse = Schemas["TokenResponse"];
export type RoleAssignment = Schemas["RoleAssignment"];
export type ChartKind = NonNullable<Schemas["ChartSuggestion"]["kind"]>;
export type ChartSuggestion = Omit<Schemas["ChartSuggestion"], "kind" | "x" | "y"> & {
  kind: ChartKind;
  x: string | null;
  y: string | null;
};
type GeneratedSqlExecuteResponse = Schemas["SqlExecuteResponse"];
export type SqlExecuteResponse = Omit<GeneratedSqlExecuteResponse, "explain" | "chart"> & {
  chart: ChartSuggestion;
  explain: string[] | null;
};
export type ExecutionResult = Omit<SqlExecuteResponse, "sql">;
export type AskRequest = Schemas["AskRequest"];
export type AskJobAccepted = Schemas["AskJobAccepted"];
export type AskResponse = Omit<Schemas["AskResponse"], "chart" | "explain"> & {
  chart: ChartSuggestion;
  explain: string[] | null;
};
export type SqlExecuteRequest = Schemas["SqlExecuteRequest"];
export type HistoryRead = Schemas["HistoryRead"];
export type HistoryList = Schemas["HistoryList"];
export type SavedQueryCreate = Schemas["SavedQueryCreate"];
export type SavedQueryUpdate = Schemas["SavedQueryUpdate"];
export type SavedQueryRead = Schemas["SavedQueryRead"];
export type SavedQueryList = Schemas["SavedQueryList"];
export type SavedQueryExecuteRequest = Schemas["SavedQueryExecuteRequest"];
export type WidgetType = NonNullable<Schemas["WidgetCreate"]["widget_type"]>;
export type DashboardCreate = Schemas["DashboardCreate"];
export type DashboardUpdate = Schemas["DashboardUpdate"];
export type DashboardRead = Schemas["DashboardRead"];
export type DashboardDetail = Schemas["DashboardDetail"];
export type WidgetCreate = Schemas["WidgetCreate"];
export type WidgetUpdate = Schemas["WidgetUpdate"];
export type WidgetRead = Schemas["WidgetRead"];
export type WidgetDataRequest = Schemas["WidgetDataRequest"];
export type WidgetBatchRequest = Schemas["WidgetBatchRequest"];
export type WidgetExecutionItem = Schemas["WidgetExecutionItem"];
export type DashboardDataResponse = Schemas["DashboardDataResponse"];
export type AdminMetrics = Schemas["AdminMetrics"];
export type TableInfo = Schemas["TableInfo"];
export type TableDetail = Schemas["TableDetail"];
export type ColumnInfo = Schemas["ColumnInfo"];
export type KeyInfo = Schemas["KeyInfo"];
export type IndexInfo = Schemas["IndexInfo"];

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
  error: ApiErrorBody;
}

export type WsMessage = WsStatusMessage | WsResultMessage | WsErrorMessage;
