export const queryKeys = {
  history: (limit: number, offset: number) => ["history", limit, offset] as const,
  savedQueries: (limit: number, offset: number) => ["saved-queries", limit, offset] as const,
  dashboards: (limit: number, offset: number) => ["dashboards", limit, offset] as const,
  dashboard: (dashboardId: string) => ["dashboard", dashboardId] as const,
  schemaTables: () => ["schema", "tables"] as const,
  schemaTable: (table: string) => ["schema", "table", table] as const,
  users: () => ["users"] as const,
  adminMetrics: () => ["admin", "metrics"] as const,
} as const;
