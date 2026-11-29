import { HistoryPage } from "@/features/history/HistoryPage";
import type { HistoryList } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const historyList: HistoryList = {
  items: [
    {
      id: "1f0c6b2e-0000-4000-8000-000000000001",
      question: "¿Cuántas ventas hubo?",
      generated_sql: "SELECT count(*) AS total FROM demo.orders LIMIT 100",
      status: "done",
      duration_ms: 12,
      error_message: null,
      created_at: "2026-11-28T10:00:00Z",
      finished_at: "2026-11-28T10:00:01Z",
    },
  ],
  total: 1,
};

describe("HistoryPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("muestra el historial devuelto por la API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(historyList), { status: 200 })),
    );
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <HistoryPage />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("¿Cuántas ventas hubo?")).toBeInTheDocument();
    expect(screen.getByText("1 registros")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Siguiente" })).toBeDisabled();
  });
});
