import { ResultChart } from "@/shared/components/ResultChart";
import type { ExecutionResult } from "@/types/api";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

const baseResult: ExecutionResult = {
  columns: ["total"],
  rows: [{ total: 42 }],
  row_count: 1,
  duration_ms: 5,
  chart: { kind: "table", x: null, y: null },
  explain: null,
};

describe("ResultChart", () => {
  it("muestra el valor de una métrica", () => {
    const result: ExecutionResult = {
      ...baseResult,
      chart: { kind: "metric", x: null, y: "total" },
    };

    render(<ResultChart result={result} />);

    expect(screen.getByTestId("result-chart")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
  });

  it("dibuja un gráfico de barras a partir de la sugerencia", () => {
    const result: ExecutionResult = {
      ...baseResult,
      columns: ["estado", "total"],
      rows: [{ estado: "pagado", total: 3 }],
      chart: { kind: "bar", x: "estado", y: "total" },
    };

    render(<ResultChart result={result} />);

    expect(screen.getByTestId("result-chart")).toBeInTheDocument();
  });
});
