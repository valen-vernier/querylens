import { ApiError, apiFetch } from "@/shared/api";
import type { AskResponse } from "@/types/api";
import { useMutation } from "@tanstack/react-query";
import type { FormEvent, ReactElement } from "react";
import { useState } from "react";

function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return "No se pudo ejecutar la consulta";
}

function formatCell(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "object") {
    return JSON.stringify(value) ?? "";
  }
  return String(value);
}

export function AskPage(): ReactElement {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<AskResponse | null>(null);
  const mutation = useMutation<AskResponse, unknown, string>({
    mutationFn: async (value: string) =>
      await apiFetch<AskResponse>("/ask", {
        method: "POST",
        body: JSON.stringify({ question: value }),
      }),
    onSuccess: (response: AskResponse) => setResult(response),
  });

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    await mutation.mutateAsync(question);
  }

  return (
    <section className="mt-8 space-y-6">
      <form className="space-y-4" onSubmit={(event) => void handleSubmit(event)}>
        <label className="block" htmlFor="question">
          Pregunta sobre los datos
          <textarea
            id="question"
            className="mt-1 w-full rounded border p-3 dark:bg-slate-900"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            rows={3}
            required
          />
        </label>
        <button
          className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-60"
          type="submit"
          disabled={mutation.isPending || question.trim().length === 0}
        >
          {mutation.isPending ? "Consultando…" : "Consultar"}
        </button>
      </form>

      {mutation.error === null ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {describeError(mutation.error)}
        </p>
      )}

      {result === null ? null : (
        <div className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold">SQL generada</h2>
            <pre className="mt-2 overflow-x-auto rounded bg-slate-900 p-4 text-sm text-slate-100">
              {result.generated_sql}
            </pre>
          </div>
          <div>
            <h2 className="text-lg font-semibold">
              Resultados ({result.row_count} filas · {result.duration_ms} ms)
            </h2>
            {result.rows.length === 0 ? (
              <p className="mt-2">La consulta no devolvió filas.</p>
            ) : (
              <div className="mt-2 overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr>
                      {result.columns.map((column, index) => (
                        <th className="border p-2" key={`${column}-${index}`}>
                          {column}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {result.rows.map((row, rowIndex) => (
                      <tr key={rowIndex}>
                        {result.columns.map((column, columnIndex) => (
                          <td className="border p-2" key={`${column}-${columnIndex}`}>
                            {formatCell(row[column])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
