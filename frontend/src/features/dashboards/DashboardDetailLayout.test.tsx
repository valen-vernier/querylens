import { DashboardDetailPage } from "@/features/dashboards/DashboardDetailPage";
import { saveTokens } from "@/shared/api";
import { AuthProvider } from "@/shared/auth";
import type { DashboardDetail, UserRead, WidgetRead } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement, ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

interface StopCallback {
  (layout: unknown, oldItem: unknown, newItem: unknown): void;
}

interface MockGridProps {
  children?: ReactNode;
  onDragStop?: StopCallback;
  onResizeStop?: StopCallback;
}

vi.mock("react-grid-layout/legacy", () => ({
  Responsive: ({ children, onDragStop, onResizeStop }: MockGridProps): ReactElement => (
    <div data-testid="mock-grid">
      {children}
      <button
        type="button"
        onClick={() =>
          onDragStop?.([], null, { i: "widget-1", x: 3, y: 1, w: 4, h: 5, minW: 2, minH: 2 })
        }
      >
        Mover widget
      </button>
      <button
        type="button"
        onClick={() =>
          onResizeStop?.([], null, { i: "widget-1", x: 0, y: 0, w: 8, h: 6, minW: 2, minH: 2 })
        }
      >
        Redimensionar widget
      </button>
    </div>
  ),
  WidthProvider: (Component: unknown): unknown => Component,
}));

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
  id: "widget-1",
  title: "Ventas diarias",
  widget_type: "bar",
  sql: "SELECT status, count(*) AS total FROM demo.orders GROUP BY status LIMIT 100",
  config: {},
  axes: {},
  position: 0,
  width: 6,
  height: 4,
  dashboard_id: "dashboard-1",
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

describe("DashboardDetailPage (layout)", () => {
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

  it("persiste posición y tamaño al mover y redimensionar widgets", async () => {
    const testUser = userEvent.setup();
    const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
      async (input) => {
        const url = String(input);
        if (url.endsWith("/auth/me")) {
          return new Response(JSON.stringify(user), { status: 200 });
        }
        if (url.includes(`/widgets/${widget.id}`)) {
          return new Response(JSON.stringify(widget), { status: 200 });
        }
        return new Response(JSON.stringify(detail), { status: 200 });
      },
    );
    vi.stubGlobal("fetch", fetchMock);
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });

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
    await testUser.click(screen.getByRole("button", { name: "Mover widget" }));
    await testUser.click(screen.getByRole("button", { name: "Redimensionar widget" }));

    await waitFor(() => {
      expect(fetchMock.mock.calls.filter((call) => call[1]?.method === "PATCH")).toHaveLength(2);
    });
    const patches = fetchMock.mock.calls
      .filter((call) => call[1]?.method === "PATCH")
      .map((call) => JSON.parse(String(call[1]?.body ?? "{}")));
    expect(patches).toContainEqual({ position: 15, width: 4, height: 5 });
    expect(patches).toContainEqual({ position: 0, width: 8, height: 6 });
  });
});
