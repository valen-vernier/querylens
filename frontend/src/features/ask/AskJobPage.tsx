import { ResultView } from "@/shared/ui/ResultView";
import { useQueryJob } from "@/features/ask/useQueryJob";
import type { FormEvent, ReactElement } from "react";
import { useState } from "react";

export function AskJobPage(): ReactElement {
  const [question, setQuestion] = useState("");
  const [limit, setLimit] = useState("100");
  const { jobId, statuses, result, error, start, reset } = useQueryJob();

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const parsedLimit = Number(limit);
    const safeLimit =
      limit.trim().length > 0 && Number.isInteger(parsedLimit) && parsedLimit > 0
        ? parsedLimit
        : undefined;
    await start(question, safeLimit);
  }

  return (
    <section className="mt-8 space-y-6">
      <h2 className="text-2xl font-semibold">Consulta por job</h2>
      <p className="text-sm text-slate-500 dark:text-slate-400">
        La consulta se encola con POST /api/v1/queries/ask y se sigue por WebSocket.
      </p>

      <form className="space-y-4 rounded border p-4" onSubmit={(event) => void handleSubmit(event)}>
        <label className="block" htmlFor="job-question">
          Pregunta sobre los datos
          <input
            className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
            id="job-question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={1000}
            required
          />
        </label>
        <label className="block" htmlFor="job-limit">
          Límite
          <input
            className="mt-1 w-32 rounded border p-2 dark:bg-slate-900"
            id="job-limit"
            type="number"
            min={1}
            max={1000}
            value={limit}
            onChange={(event) => setLimit(event.target.value)}
          />
        </label>
        <div className="flex gap-2">
          <button
            className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-60"
            type="submit"
            disabled={question.trim().length === 0}
          >
            Encolar consulta
          </button>
          <button className="rounded border px-3 py-2" type="button" onClick={reset}>
            Limpiar
          </button>
        </div>
      </form>

      {error === null ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {error}
        </p>
      )}

      {jobId === null ? null : (
        <p className="text-sm">
          Job <code>{jobId}</code>
        </p>
      )}

      {statuses.length === 0 ? null : (
        <ol className="space-y-1 rounded border p-4 text-sm">
          {statuses.map((status, index) => (
            <li key={`${status}-${index}`}>{status}</li>
          ))}
        </ol>
      )}

      {result === null ? null : (
        <ResultView result={result} sql={result.generated_sql} explain={result.explain} />
      )}
    </section>
  );
}
