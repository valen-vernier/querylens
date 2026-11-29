import { SqlPage } from "@/features/sql/SqlPage";
import type { SqlExecuteResponse } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/shared/components/SqlEditor", () => ({
  SqlEditor: ({
    value,
    onChange,
  }: {
    value: string;
    onChange: (value: string) => void;
  }) => (
    <textarea
      aria-label="SQL"
      value={value}
      onChange={(event) => onChange(event.target.value)}
    />
  ),
}));

const response: SqlExecuteResponse = {
  columns: ["total"],
  rows: [{ total: 9 }],
  row_count: 1,
  duration_ms: 6,
  chart: { kind: "table", x: null, y: null },
  explain: null,
  sql: "SELECT count(*) AS total FROM demo.orders LIMIT 100",
};

describe("SqlPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("ejecuta SQL manual y muestra el resultado", async () => {
    const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
      async () => new Response(JSON.stringify(response), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });
    const user = userEvent.setup();

    render(
      <QueryClientProvider client={queryClient}>
        <SqlPage />
      </QueryClientProvider>,
    );

    await user.click(screen.getByRole("button", { name: "Ejecutar SQL" }));

    expect(await screen.findByText(response.sql)).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "9" })).toBeInTheDocument();
    const call = fetchMock.mock.calls[0];
    expect(call).toBeDefined();
    if (call !== undefined) {
      expect(String(call[0])).toContain("/api/v1/sql/execute");
      expect(call[1]?.body).toContain('"explain":false');
    }
  });
});
