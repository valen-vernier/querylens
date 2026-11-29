export const queryKeys = {
  history: (limit: number, offset: number) => ["history", limit, offset] as const,
  savedQueries: (limit: number, offset: number) => ["saved-queries", limit, offset] as const,
  dashboards: (limit: number, offset: number) => ["dashboards", limit, offset] as const,
  dashboard: (dashboardId: string) => ["dashboard", dashboardId] as const,
} as const;
