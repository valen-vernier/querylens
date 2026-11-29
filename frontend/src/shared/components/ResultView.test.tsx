import { ResultView } from "@/shared/components/ResultView";
import type { ExecutionResult } from "@/types/api";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

const result: ExecutionResult = {
  columns: ["answer"],
  rows: [{ answer: 7 }],
  row_count: 1,
  duration_ms: 3,
  chart: { kind: "table", x: null, y: null },
  explain: ["Seq Scan on orders"],
};

describe("ResultView", () => {
  it("muestra SQL, tabla y plan de ejecución", () => {
    render(
      <ResultView result={result} sql="SELECT 7 AS answer LIMIT 100" explain={result.explain} />,
    );

    expect(screen.getByText("SELECT 7 AS answer LIMIT 100")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "answer" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "7" })).toBeInTheDocument();
    expect(screen.getByText("Seq Scan on orders")).toBeInTheDocument();
  });
});
