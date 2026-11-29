import { AskPage } from "@/features/ask/AskPage";
import type { AskResponse } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

const response: AskResponse = {
  id: "f4b9e9e6-0000-4000-8000-000000000001",
  question: "dame un número",
  generated_sql: "SELECT 1 AS answer LIMIT 100",
  limit: 100,
  columns: ["answer"],
  rows: [{ answer: 1 }],
  row_count: 1,
  duration_ms: 4,
  chart: { kind: "table", x: null, y: null },
  explain: null,
};

describe("AskPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("muestra la SQL y los resultados devueltos por la API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(response), { status: 200 })),
    );
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });
    const user = userEvent.setup();
    render(
      <QueryClientProvider client={queryClient}>
        <AskPage />
      </QueryClientProvider>,
    );

    await user.type(screen.getByLabelText(/pregunta sobre los datos/i), "dame un número");
    await user.click(screen.getByRole("button", { name: "Consultar" }));

    expect(await screen.findByText(response.generated_sql)).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "answer" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "1" })).toBeInTheDocument();
  });
});
