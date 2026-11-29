import { ResultView } from "@/shared/ui/ResultView";
import { useWebSocket } from "@/shared/hooks/useWebSocket";
import type { AskResponse } from "@/types/api";
import type { FormEvent, ReactElement } from "react";
import { useEffect, useState } from "react";

export function AskWebSocketPage(): ReactElement {
  const [question, setQuestion] = useState("");
  const [limit, setLimit] = useState("100");
  const [statuses, setStatuses] = useState<string[]>([]);
  const [result, setResult] = useState<AskResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const parsedLimit = Number(limit);
  const payload: Record<string, unknown> = { question };
  if (limit.trim().length > 0 && Number.isInteger(parsedLimit) && parsedLimit > 0) {
    payload.limit = parsedLimit;
  }

  const { connect, close } = useWebSocket({
    path: "/ws/ask",
    enabled: false,
    payload,
    onMessage: (message) => {
      if (message.type === "status") {
        setStatuses((current) => [...current, message.status]);
        return;
      }
      if (message.type === "result") {
        setResult(message.data);
        setStatuses((current) => [...current, "done"]);
        return;
      }
      setError(message.error.message);
    },
    onConnectionError: setError,
  });

  useEffect(() => close, [close]);

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    close();
    setStatuses([]);
    setResult(null);
    setError(null);
    connect();
  }

  return (
    <section className="mt-8 space-y-6">
      <h2 className="text-2xl font-semibold">Consulta en vivo</h2>
      <p className="text-sm text-slate-500 dark:text-slate-400">
        Progreso transmitido por el WebSocket /ws/ask, con reconexión exponencial.
      </p>

      <form className="space-y-4 rounded border p-4" onSubmit={handleSubmit}>
        <label className="block" htmlFor="ws-question">
          Pregunta sobre los datos
          <input
            className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
            id="ws-question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={1000}
            required
          />
        </label>
        <label className="block" htmlFor="ws-limit">
          Límite
          <input
            className="mt-1 w-32 rounded border p-2 dark:bg-slate-900"
            id="ws-limit"
            type="number"
            min={1}
            max={1000}
            value={limit}
            onChange={(event) => setLimit(event.target.value)}
          />
        </label>
        <button
          className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-60"
          type="submit"
          disabled={question.trim().length === 0}
        >
          Consultar en vivo
        </button>
      </form>

      {error === null ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {error}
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
