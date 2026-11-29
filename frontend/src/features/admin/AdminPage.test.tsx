import { AdminPage } from "@/features/admin/AdminPage";
import { saveTokens } from "@/shared/api";
import { AuthProvider } from "@/shared/auth";
import type { UserRead } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const admin: UserRead = {
  id: "a1b7c0a1e-0000-4000-8000-000000000001",
  email: "admin@querylens.test",
  is_active: true,
  roles: ["admin"],
};

const target: UserRead = {
  id: "b1b7c0a1e-0000-4000-8000-000000000002",
  email: "analyst@querylens.test",
  is_active: true,
  roles: ["analyst"],
};

describe("AdminPage", () => {
  beforeEach(() => {
    saveTokens({
      access_token: "token-admin",
      refresh_token: "refresh-admin",
      token_type: "bearer",
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("cambia roles respetando los existentes y envía la lista completa", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
      async (input, init) => {
        const url = String(input);
        if (url.endsWith("/auth/me")) {
          return new Response(JSON.stringify(admin), { status: 200 });
        }
        if (url.endsWith("/api/v1/admin/metrics")) {
          return new Response(
            JSON.stringify({
              users: 3,
              active_users: 2,
              query_history: 10,
              failed_queries: 1,
              saved_queries: 4,
              shared_queries: 2,
              dashboards: 2,
              widgets: 5,
              audit_events: 8,
            }),
            { status: 200 },
          );
        }
        if (init?.method === "PATCH") {
          return new Response(JSON.stringify(target), { status: 200 });
        }

        return new Response(JSON.stringify([target]), { status: 200 });
      },
    );
    vi.stubGlobal("fetch", fetchMock);
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <AdminPage />
        </AuthProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("analyst@querylens.test")).toBeInTheDocument();
    expect(screen.getByText("Eventos de auditoría")).toBeInTheDocument();
    expect(screen.getByText("8")).toBeInTheDocument();
    const analystCheckbox = screen.getByRole("checkbox", { name: "analyst" });
    expect(analystCheckbox).toBeChecked();
    await user.click(analystCheckbox);
    const viewerCheckbox = screen.getByRole("checkbox", { name: "viewer" });
    await user.click(viewerCheckbox);
    await user.click(screen.getByRole("button", { name: "Guardar roles" }));

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          (call) =>
            call[1]?.method === "PATCH" && String(call[0]).endsWith(`/users/${target.id}/roles`),
        ),
      ).toBe(true);
    });
    const patchCall = fetchMock.mock.calls.find((call) => call[1]?.method === "PATCH");
    expect(JSON.parse(String(patchCall?.[1]?.body ?? "{}"))).toEqual({ roles: ["viewer"] });
  });
});
