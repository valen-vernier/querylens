import { DashboardsPage } from "@/features/dashboards/DashboardsPage";
import { saveTokens } from "@/shared/api";
import { AuthProvider } from "@/shared/auth";
import type { DashboardRead, UserRead } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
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

const dashboard: DashboardRead = {
  id: "4b7c0a1e-0000-4000-8000-000000000001",
  title: "Panel de ventas",
  description: "Métricas comerciales",
  layout: {},
  grid_columns: 12,
  row_height: 80,
  owner_id: user.id,
  created_at: "2026-11-28T10:00:00Z",
  updated_at: "2026-11-28T10:00:00Z",
};

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200 });
}

describe("DashboardsPage", () => {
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

  it("lista dashboards y permite crearlos con rol analyst", async () => {
    const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
      async (input, init) => {
        const url = String(input);
        if (url.endsWith("/auth/me")) {
          return jsonResponse(user);
        }
        if (init?.method === "POST") {
          return jsonResponse(dashboard);
        }
        return jsonResponse([dashboard]);
      },
    );
    vi.stubGlobal("fetch", fetchMock);
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });
    const testUser = userEvent.setup();

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <AuthProvider>
            <DashboardsPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("Panel de ventas")).toBeInTheDocument();
    const createButton = await screen.findByRole("button", { name: "Crear dashboard" });
    await testUser.type(screen.getByLabelText("Título"), "Panel nuevo");
    await testUser.click(createButton);

    const created = fetchMock.mock.calls.some(
      (call) => call[1]?.method === "POST" && String(call[0]).endsWith("/api/v1/dashboards"),
    );
    expect(created).toBe(true);
  });
});
