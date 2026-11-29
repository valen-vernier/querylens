import { App } from "@/app/App";
import { saveTokens } from "@/shared/api";
import { AuthProvider } from "@/shared/auth";
import type { UserRead } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/shared/components/SqlEditor", () => ({
  SqlEditor: ({ value, onChange }: { value: string; onChange: (value: string) => void }) => (
    <textarea aria-label="SQL" value={value} onChange={(event) => onChange(event.target.value)} />
  ),
}));

function analystUser(roles: UserRead["roles"]): UserRead {
  return {
    id: "7b7c0a1e-0000-4000-8000-000000000001",
    email: "usuario@querylens.test",
    is_active: true,
    roles,
  };
}

function renderApp(path: string): void {
  const queryClient = new QueryClient({
    defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("App", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("muestra el título y la navegación inicial", () => {
    renderApp("/");

    expect(screen.getByRole("heading", { name: "QueryLens" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Consultar" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Iniciar sesión" })).toBeInTheDocument();
  });

  it("permite SQL manual a un analyst", async () => {
    saveTokens({
      access_token: "token-analyst-app",
      refresh_token: "refresh-analyst-app",
      token_type: "bearer",
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(analystUser(["analyst"])), { status: 200 })),
    );

    renderApp("/sql");

    expect(await screen.findByRole("heading", { name: "SQL manual" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "SQL manual" })).toBeInTheDocument();
  });

  it("redirige a un viewer fuera de SQL manual", async () => {
    saveTokens({
      access_token: "token-viewer-app",
      refresh_token: "refresh-viewer-app",
      token_type: "bearer",
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(analystUser(["viewer"])), { status: 200 })),
    );

    renderApp("/sql");

    expect(await screen.findByText("Pregunta sobre los datos")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "SQL manual" })).not.toBeInTheDocument();
  });
});
