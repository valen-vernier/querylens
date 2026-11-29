import { ResultView } from "@/shared/ui/ResultView";
import { SqlEditor } from "@/shared/ui/SqlEditor";
import { apiFetch, deleteVoid, patchJson, postJson } from "@/shared/api";
import { firstError } from "@/shared/utils/errors";
import { queryKeys } from "@/shared/utils/queryKeys";
import type { SavedQueryList, SavedQueryRead, SqlExecuteResponse } from "@/types/api";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent, ReactElement } from "react";
import { useState } from "react";

const DEFAULT_SQL = "SELECT status, count(*) AS total FROM demo.orders GROUP BY status LIMIT 100";

export function SavedQueriesPage(): ReactElement {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [question, setQuestion] = useState("");
  const [tags, setTags] = useState("");
  const [visibility, setVisibility] = useState<"private" | "shared">("private");
  const [sql, setSql] = useState(DEFAULT_SQL);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [result, setResult] = useState<SqlExecuteResponse | null>(null);

  const list = useQuery<SavedQueryList, unknown>({
    queryKey: queryKeys.savedQueries(50, 0),
    queryFn: async () => await apiFetch<SavedQueryList>("/api/v1/queries?limit=50&offset=0"),
  });

  const save = useMutation<SavedQueryRead, unknown, null>({
    mutationFn: async () => {
      const body = {
        name,
        sql,
        description: description.trim().length === 0 ? null : description,
        question: question.trim().length === 0 ? null : question.trim(),
        tags: tags
          .split(",")
          .map((tag) => tag.trim())
          .filter((tag) => tag.length > 0),
        visibility,
      };
      if (editingId === null) {
        return await postJson<SavedQueryRead>("/api/v1/queries", body);
      }
      return await patchJson<SavedQueryRead>(`/api/v1/queries/${editingId}`, body);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["saved-queries"] });
      setName("");
      setDescription("");
      setQuestion("");
      setTags("");
      setVisibility("private");
      setSql(DEFAULT_SQL);
      setEditingId(null);
    },
  });

  const remove = useMutation<void, unknown, string>({
    mutationFn: async (id: string) => await deleteVoid(`/api/v1/queries/${id}`),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["saved-queries"] });
    },
  });

  const execute = useMutation<SqlExecuteResponse, unknown, SavedQueryRead>({
    mutationFn: async (saved: SavedQueryRead) =>
      await postJson<SqlExecuteResponse>(`/api/v1/queries/${saved.id}/execute`, {
        limit: 100,
        explain: false,
      }),
    onSuccess: (response: SqlExecuteResponse) => setResult(response),
  });

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    await save.mutateAsync(null);
  }

  function startEditing(saved: SavedQueryRead): void {
    setEditingId(saved.id);
    setName(saved.name);
    setDescription(saved.description ?? "");
    setQuestion(saved.question ?? "");
    setTags((saved.tags ?? []).join(", "));
    setVisibility(saved.visibility);
    setSql(saved.sql);
  }

  const error = firstError(list.error, save.error, remove.error, execute.error);

  return (
    <section className="mt-8 space-y-6">
      <h2 className="text-2xl font-semibold">Consultas guardadas</h2>

      {error === null ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {error}
        </p>
      )}

      <form className="space-y-4 rounded border p-4" onSubmit={(event) => void handleSubmit(event)}>
        <label className="block" htmlFor="saved-name">
          Nombre
          <input
            className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
            id="saved-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={120}
            required
          />
        </label>
        <label className="block" htmlFor="saved-description">
          Descripción
          <input
            className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
            id="saved-description"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            maxLength={500}
          />
        </label>
        <label className="block" htmlFor="saved-question">
          Pregunta original
          <input
            className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
            id="saved-question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={1000}
          />
        </label>
        <label className="block" htmlFor="saved-tags">
          Etiquetas (separadas por coma)
          <input
            className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
            id="saved-tags"
            value={tags}
            onChange={(event) => setTags(event.target.value)}
          />
        </label>
        <label className="block" htmlFor="saved-visibility">
          Visibilidad
          <select
            className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
            id="saved-visibility"
            value={visibility}
            onChange={(event) => setVisibility(event.target.value as "private" | "shared")}
          >
            <option value="private">private</option>
            <option value="shared">shared</option>
          </select>
        </label>
        <div>
          <span className="block font-medium">SQL</span>
          <div className="mt-1">
            <SqlEditor value={sql} onChange={setSql} />
          </div>
        </div>
        <div className="flex gap-3">
          <button
            className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-60"
            type="submit"
            disabled={save.isPending || name.trim().length === 0 || sql.trim().length === 0}
          >
            {editingId === null ? "Guardar consulta" : "Actualizar consulta"}
          </button>
          {editingId === null ? null : (
            <button
              className="rounded border px-4 py-2"
              type="button"
              onClick={() => {
                setEditingId(null);
                setName("");
                setDescription("");
                setQuestion("");
                setTags("");
                setVisibility("private");
                setSql(DEFAULT_SQL);
              }}
            >
              Cancelar edición
            </button>
          )}
        </div>
      </form>

      {list.isPending ? <p>Cargando consultas guardadas…</p> : null}
      {list.data === undefined ? null : list.data.items.length === 0 ? (
        <p>Todavía no guardaste consultas.</p>
      ) : (
        <ul className="space-y-3">
          {list.data.items.map((saved) => (
            <li className="rounded border p-4" key={saved.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <strong>{saved.name}</strong>
                  {saved.description === null ? null : (
                    <p className="text-sm text-slate-500 dark:text-slate-400">
                      {saved.description}
                    </p>
                  )}
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {saved.visibility} {(saved.tags ?? []).join(" ")}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    className="rounded border px-3 py-1"
                    type="button"
                    onClick={() => startEditing(saved)}
                  >
                    Editar
                  </button>
                  <button
                    className="rounded border px-3 py-1"
                    type="button"
                    disabled={execute.isPending}
                    onClick={() => void execute.mutateAsync(saved)}
                  >
                    Ejecutar
                  </button>
                  <button
                    className="rounded border px-3 py-1"
                    type="button"
                    disabled={remove.isPending}
                    onClick={() => void remove.mutateAsync(saved.id)}
                  >
                    Eliminar
                  </button>
                </div>
              </div>
              <pre className="mt-2 overflow-x-auto rounded bg-slate-100 p-3 text-xs dark:bg-slate-900">
                {saved.sql}
              </pre>
            </li>
          ))}
        </ul>
      )}

      {result === null ? null : (
        <ResultView result={result} sql={result.sql} explain={result.explain} />
      )}
    </section>
  );
}
