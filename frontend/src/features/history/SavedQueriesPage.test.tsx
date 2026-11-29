import { SavedQueriesPage } from "@/features/history/SavedQueriesPage";
import type { SavedQueryList, SavedQueryRead, SqlExecuteResponse } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/shared/ui/SqlEditor", () => ({
  SqlEditor: ({ value, onChange }: { value: string; onChange: (value: string) => void }) => (
    <textarea aria-label="SQL" value={value} onChange={(event) => onChange(event.target.value)} />
  ),
}));

const saved: SavedQueryRead = {
  id: "3b7c0a1e-0000-4000-8000-000000000001",
  name: "Ventas por estado",
  description: "Agrupa pedidos por estado",
  sql: "SELECT status, count(*) AS total FROM demo.orders GROUP BY status LIMIT 100",
  question: "¿Cuántos pedidos hay por estado?",
  tags: ["ventas"],
  visibility: "private",
  user_id: "8b7c0a1e-0000-4000-8000-000000000001",
  created_at: "2026-11-28T10:00:00Z",
  updated_at: "2026-11-28T10:00:00Z",
};

const list: SavedQueryList = { items: [saved], total: 1 };

const execution: SqlExecuteResponse = {
  columns: ["status", "total"],
  rows: [{ status: "pagado", total: 3 }],
  row_count: 1,
  duration_ms: 4,
  chart: { kind: "table", x: null, y: null },
  explain: null,
  sql: saved.sql,
};

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200 });
}

describe("SavedQueriesPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("lista, ejecuta y guarda consultas", async () => {
    const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
      async (input, init) => {
        const url = String(input);
        if (init?.method === "POST" && url.endsWith("/execute")) {
          return jsonResponse(execution);
        }
        if (init?.method === "POST") {
          return jsonResponse(saved);
        }
        return jsonResponse(list);
      },
    );
    vi.stubGlobal("fetch", fetchMock);
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });
    const user = userEvent.setup();

    render(
      <QueryClientProvider client={queryClient}>
        <SavedQueriesPage />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("Ventas por estado")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Ejecutar" }));
    expect(await screen.findByRole("columnheader", { name: "total" })).toBeInTheDocument();

    await user.type(screen.getByLabelText("Nombre"), "Nueva consulta");
    await user.click(screen.getByRole("button", { name: "Guardar consulta" }));

    await waitFor(() => {
      const created = fetchMock.mock.calls.some(
        (call) => call[1]?.method === "POST" && String(call[0]).endsWith("/api/v1/queries"),
      );
      expect(created).toBe(true);
    });
  });
});
