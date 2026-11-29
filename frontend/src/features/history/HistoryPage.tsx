import { describeError } from "@/shared/utils/errors";
import { apiFetch } from "@/shared/api";
import { queryKeys } from "@/shared/utils/queryKeys";
import type { HistoryList } from "@/types/api";
import { useQuery } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { useState } from "react";

const PAGE_SIZE = 20;

export function HistoryPage(): ReactElement {
  const [offset, setOffset] = useState(0);
  const history = useQuery<HistoryList, unknown>({
    queryKey: queryKeys.history(PAGE_SIZE, offset),
    queryFn: async () =>
      await apiFetch<HistoryList>(`/api/v1/history?limit=${PAGE_SIZE}&offset=${offset}`),
  });

  const total = history.data?.total ?? 0;

  return (
    <section className="mt-8 space-y-4">
      <h2 className="text-2xl font-semibold">Historial de consultas</h2>

      {history.isPending ? <p>Cargando historial…</p> : null}
      {history.error === null ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {describeError(history.error, "No se pudo cargar el historial")}
        </p>
      )}

      {history.data === undefined ? null : history.data.items.length === 0 ? (
        <p>Todavía no hay consultas registradas.</p>
      ) : (
        <ul className="space-y-3">
          {history.data.items.map((item) => (
            <li className="rounded border p-4" key={item.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong>{item.question}</strong>
                <span className="text-sm text-slate-500 dark:text-slate-400">
                  {item.status} · {new Date(item.created_at).toLocaleString()}
                </span>
              </div>
              {item.generated_sql === null ? null : (
                <details className="mt-2 text-sm">
                  <summary className="cursor-pointer">SQL generada</summary>
                  <pre className="mt-2 overflow-x-auto rounded bg-slate-100 p-3 dark:bg-slate-900">
                    {item.generated_sql}
                  </pre>
                </details>
              )}
              {item.error_message === null ? null : (
                <p className="mt-2 text-sm text-red-600 dark:text-red-400" role="alert">
                  {item.error_message}
                </p>
              )}
              {item.duration_ms === null ? null : (
                <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
                  Duración: {item.duration_ms} ms
                </p>
              )}
            </li>
          ))}
        </ul>
      )}

      <div className="flex items-center gap-4">
        <button
          className="rounded border px-3 py-1 disabled:opacity-50"
          type="button"
          disabled={offset === 0}
          onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
        >
          Anterior
        </button>
        <span className="text-sm">{total} registros</span>
        <button
          className="rounded border px-3 py-1 disabled:opacity-50"
          type="button"
          disabled={offset + PAGE_SIZE >= total}
          onClick={() => setOffset(offset + PAGE_SIZE)}
        >
          Siguiente
        </button>
      </div>
    </section>
  );
}
