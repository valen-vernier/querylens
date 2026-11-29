import { ResultChart } from "@/shared/components/ResultChart";
import { ResultTable } from "@/shared/components/ResultTable";
import type { ExecutionResult } from "@/types/api";
import type { ReactElement } from "react";

interface ResultViewProps {
  result: ExecutionResult;
  sql: string | null;
  explain: string[] | null;
}

export function ResultView({ result, sql, explain }: ResultViewProps): ReactElement {
  return (
    <div className="space-y-4">
      {sql === null ? null : (
        <div>
          <h2 className="text-lg font-semibold">SQL ejecutada</h2>
          <pre className="mt-2 overflow-x-auto rounded bg-slate-900 p-4 text-sm text-slate-100">
            {sql}
          </pre>
        </div>
      )}
      <ResultChart result={result} />
      <div>
        <h2 className="text-lg font-semibold">
          Resultados ({result.row_count} filas · {result.duration_ms} ms)
        </h2>
        <div className="mt-2">
          <ResultTable result={result} />
        </div>
      </div>
      {explain === null ? null : (
        <div>
          <h2 className="text-lg font-semibold">Plan de ejecución</h2>
          <ol className="mt-2 space-y-1 rounded bg-slate-100 p-4 text-sm dark:bg-slate-900">
            {explain.map((line, index) => (
              <li key={index}>
                <code>{line}</code>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
