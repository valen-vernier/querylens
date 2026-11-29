import { SchemaExplorerPage } from "@/features/schema-explorer/SchemaExplorerPage";
import type { TableDetail, TableInfo } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

const tables: TableInfo[] = [
  { name: "orders", kind: "table" },
  { name: "products", kind: "table" },
];

const details: Record<string, TableDetail> = {
  orders: {
    name: "orders",
    kind: "table",
    columns: [
      {
        name: "id",
        data_type: "integer",
        is_nullable: false,
        is_primary_key: true,
        is_foreign_key: false,
        default: null,
        foreign_table: null,
      },
      {
        name: "status",
        data_type: "character varying",
        is_nullable: false,
        is_primary_key: false,
        is_foreign_key: false,
        default: null,
        foreign_table: null,
      },
    ],
    keys: [
      {
        name: "orders_pkey",
        kind: "primary_key",
        columns: ["id"],
        foreign_table: null,
      },
    ],
    indexes: [
      { name: "ix_orders_date_status", columns: ["order_date", "status"], is_unique: false },
    ],
  },
  products: {
    name: "products",
    kind: "table",
    columns: [
      {
        name: "id",
        data_type: "integer",
        is_nullable: false,
        is_primary_key: true,
        is_foreign_key: false,
        default: null,
        foreign_table: null,
      },
    ],
    keys: [],
    indexes: [{ name: "ix_products_category", columns: ["category"], is_unique: false }],
  },
};

describe("SchemaExplorerPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("lista tablas y muestra columnas, claves e índices de la seleccionada", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn<(input: RequestInfo | URL) => Promise<Response>>(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/schema/tables")) {
        return new Response(JSON.stringify(tables), { status: 200 });
      }
      const name = url.split("/").pop() ?? "";
      return new Response(JSON.stringify(details[name]), { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <SchemaExplorerPage />
      </QueryClientProvider>,
    );

    expect(await screen.findByRole("button", { name: "orders" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "products" })).toBeInTheDocument();
    expect(await screen.findByText("id — integer (PK)")).toBeInTheDocument();
    expect(screen.getByText("1 clave(s)")).toBeInTheDocument();
    expect(screen.getByText("1 índice(s)")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "products" }));

    expect(await screen.findByRole("heading", { name: "products" })).toBeInTheDocument();
    expect(screen.getByText("0 clave(s)")).toBeInTheDocument();
  });
});
