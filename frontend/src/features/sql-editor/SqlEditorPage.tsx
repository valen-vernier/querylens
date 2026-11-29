import { ResultView } from "@/shared/ui/ResultView";
import { SqlEditor } from "@/shared/ui/SqlEditor";
import { postJson } from "@/shared/api";
import { describeError } from "@/shared/utils/errors";
import type { SqlExecuteResponse } from "@/types/api";
import { useMutation } from "@tanstack/react-query";
import type { FormEvent, ReactElement } from "react";
import { useState } from "react";

const DEFAULT_SQL = "SELECT status, count(*) AS total FROM demo.orders GROUP BY status LIMIT 100";

export function SqlEditorPage(): ReactElement {
  const [sql, setSql] = useState(DEFAULT_SQL);
  const [limit, setLimit] = useState("100");
  const [explain, setExplain] = useState(false);
  const [result, setResult] = useState<SqlExecuteResponse | null>(null);

  const execute = useMutation<SqlExecuteResponse, unknown, null>({
    mutationFn: async () => {
      const body: Record<string, unknown> = { sql, explain };
      const parsedLimit = Number(limit);
      if (limit.trim().length > 0 && Number.isInteger(parsedLimit) && parsedLimit > 0) {
        body.limit = parsedLimit;
      }
      return await postJson<SqlExecuteResponse>("/api/v1/sql/execute", body);
    },
    onSuccess: (response: SqlExecuteResponse) => setResult(response),
  });

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    await execute.mutateAsync(null);
  }

  return (
    <section className="mt-8 space-y-6">
      <h2 className="text-2xl font-semibold">SQL manual</h2>
      <p className="text-sm text-slate-500 dark:text-slate-400">
        Solo lectura sobre el esquema demo; disponible para analyst y admin.
      </p>

      <form className="space-y-4 rounded border p-4" onSubmit={(event) => void handleSubmit(event)}>
        <div>
          <span className="block font-medium">SQL</span>
          <div className="mt-1">
            <SqlEditor value={sql} onChange={setSql} />
          </div>
        </div>
        <div className="flex flex-wrap items-end gap-6">
          <label className="block" htmlFor="sql-limit">
            Límite
            <input
              className="mt-1 w-32 rounded border p-2 dark:bg-slate-900"
              id="sql-limit"
              type="number"
              min={1}
              max={1000}
              value={limit}
              onChange={(event) => setLimit(event.target.value)}
            />
          </label>
          <label className="flex items-center gap-2" htmlFor="sql-explain">
            <input
              id="sql-explain"
              type="checkbox"
              checked={explain}
              onChange={(event) => setExplain(event.target.checked)}
            />
            Incluir EXPLAIN
          </label>
        </div>
        <button
          className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-60"
          type="submit"
          disabled={execute.isPending || sql.trim().length === 0}
        >
          {execute.isPending ? "Ejecutando…" : "Ejecutar SQL"}
        </button>
      </form>

      {execute.error === null ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {describeError(execute.error, "No se pudo ejecutar la SQL")}
        </p>
      )}

      {result === null ? null : (
        <ResultView result={result} sql={result.sql} explain={result.explain} />
      )}
    </section>
  );
}

export { SqlEditorPage as SqlPage };
