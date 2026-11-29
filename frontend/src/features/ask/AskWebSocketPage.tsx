import { ResultView } from "@/shared/components/ResultView";
import { parseWsMessage, websocketUrl } from "@/shared/ws";
import type { AskResponse } from "@/types/api";
import type { FormEvent, ReactElement } from "react";
import { useEffect, useRef, useState } from "react";

export function AskWebSocketPage(): ReactElement {
  const [question, setQuestion] = useState("");
  const [limit, setLimit] = useState("100");
  const [statuses, setStatuses] = useState<string[]>([]);
  const [result, setResult] = useState<AskResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const socketRef = useRef<WebSocket | null>(null);

  useEffect(
    () => () => {
      socketRef.current?.close();
    },
    [],
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    const url = websocketUrl("/ws/ask");
    if (url === null) {
      setError("Iniciá sesión para usar el canal en vivo.");
      return;
    }

    socketRef.current?.close();
    setStatuses([]);
    setResult(null);
    setError(null);

    const socket = new WebSocket(url);
    socketRef.current = socket;

    socket.onopen = () => {
      const payload: Record<string, unknown> = { question };
      const parsedLimit = Number(limit);
      if (limit.trim().length > 0 && Number.isInteger(parsedLimit) && parsedLimit > 0) {
        payload.limit = parsedLimit;
      }
      socket.send(JSON.stringify(payload));
    };

    socket.onmessage = (event: MessageEvent) => {
      if (typeof event.data !== "string") {
        return;
      }
      const message = parseWsMessage(event.data);
      if (message === null) {
        return;
      }
      if (message.type === "status") {
        setStatuses((current) => [...current, message.status]);
        return;
      }
      if (message.type === "result") {
        setResult(message.data);
        setStatuses((current) => [...current, "done"]);
        socket.close();
        return;
      }
      setError(message.error.message);
      socket.close();
    };

    socket.onerror = () => {
      setError("No se pudo conectar con el canal WebSocket.");
    };

    socket.onclose = () => {
      if (socketRef.current === socket) {
        socketRef.current = null;
      }
    };
  }

  return (
    <section className="mt-8 space-y-6">
      <h2 className="text-2xl font-semibold">Consulta en vivo</h2>
      <p className="text-sm text-slate-500 dark:text-slate-400">
        Progreso transmitido por el WebSocket /ws/ask.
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
