import { DashboardDetailPage } from "@/features/dashboards/DashboardDetailPage";
import { saveTokens } from "@/shared/api";
import { AuthProvider } from "@/shared/auth";
import type { DashboardDetail, SqlExecuteResponse, UserRead, WidgetRead } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/shared/ui/SqlEditor", () => ({
  SqlEditor: ({ value, onChange }: { value: string; onChange: (value: string) => void }) => (
    <textarea aria-label="SQL" value={value} onChange={(event) => onChange(event.target.value)} />
  ),
}));

const user: UserRead = {
  id: "9b7c0a1e-0000-4000-8000-000000000001",
  email: "analyst@querylens.test",
  is_active: true,
  roles: ["analyst"],
};

const widget: WidgetRead = {
  id: "5b7c0a1e-0000-4000-8000-000000000001",
  title: "Ventas diarias",
  widget_type: "bar",
  sql: "SELECT status, count(*) AS total FROM demo.orders GROUP BY status LIMIT 100",
  config: {},
  axes: {},
  position: 0,
  width: 6,
  height: 4,
  dashboard_id: "4b7c0a1e-0000-4000-8000-000000000001",
  created_at: "2026-11-28T10:00:00Z",
};

const detail: DashboardDetail = {
  id: widget.dashboard_id,
  title: "Panel de ventas",
  description: null,
  layout: {},
  grid_columns: 12,
  row_height: 80,
  owner_id: user.id,
  created_at: "2026-11-28T10:00:00Z",
  updated_at: "2026-11-28T10:00:00Z",
  widgets: [widget],
};

const execution: SqlExecuteResponse = {
  columns: ["status", "total"],
  rows: [{ status: "pagado", total: 5 }],
  row_count: 1,
  duration_ms: 7,
  chart: { kind: "table", x: null, y: null },
  explain: null,
  sql: widget.sql,
};

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200 });
}

describe("DashboardDetailPage", () => {
  beforeEach(() => {
    saveTokens({
      access_token: "token-analyst",
      refresh_token: "refresh-analyst",
      token_type: "bearer",
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("muestra widgets y ejecuta su SQL", async () => {
    const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
      async (input) => {
        const url = String(input);
        if (url.endsWith("/auth/me")) {
          return jsonResponse(user);
        }
        if (url.endsWith("/data")) {
          return jsonResponse(execution);
        }
        return jsonResponse(detail);
      },
    );
    vi.stubGlobal("fetch", fetchMock);
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });
    const testUser = userEvent.setup();

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[`/dashboards/${detail.id}`]}>
          <AuthProvider>
            <Routes>
              <Route path="/dashboards/:dashboardId" element={<DashboardDetailPage />} />
            </Routes>
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("Ventas diarias")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Agregar widget" })).toBeInTheDocument();
    await testUser.click(screen.getByRole("button", { name: "Ejecutar widget" }));

    expect(await screen.findByRole("columnheader", { name: "total" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "5" })).toBeInTheDocument();
  });
});
