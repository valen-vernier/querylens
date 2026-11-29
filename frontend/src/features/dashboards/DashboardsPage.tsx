import { apiFetch, deleteVoid, postJson } from "@/shared/api";
import { firstError } from "@/shared/utils/errors";
import { queryKeys } from "@/shared/utils/queryKeys";
import { useAuth } from "@/shared/hooks/useAuth";
import type { DashboardRead } from "@/types/api";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent, ReactElement } from "react";
import { useState } from "react";
import { Link } from "react-router";

export function DashboardsPage(): ReactElement {
  const { hasRole } = useAuth();
  const canWrite = hasRole("analyst") || hasRole("admin");
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");

  const list = useQuery<DashboardRead[], unknown>({
    queryKey: queryKeys.dashboards(50, 0),
    queryFn: async () => await apiFetch<DashboardRead[]>("/api/v1/dashboards?limit=50&offset=0"),
  });

  const create = useMutation<DashboardRead, unknown, null>({
    mutationFn: async () =>
      await postJson<DashboardRead>("/api/v1/dashboards", {
        title,
        description: description.trim().length === 0 ? null : description,
        layout: {},
        grid_columns: 12,
        row_height: 80,
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["dashboards"] });
      setTitle("");
      setDescription("");
    },
  });

  const remove = useMutation<void, unknown, string>({
    mutationFn: async (id: string) => await deleteVoid(`/api/v1/dashboards/${id}`),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["dashboards"] });
    },
  });

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    await create.mutateAsync(null);
  }

  const error = firstError(list.error, create.error, remove.error);

  return (
    <section className="mt-8 space-y-6">
      <h2 className="text-2xl font-semibold">Dashboards</h2>

      {error === null ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {error}
        </p>
      )}

      {canWrite ? (
        <form
          className="space-y-4 rounded border p-4"
          onSubmit={(event) => void handleSubmit(event)}
        >
          <label className="block" htmlFor="dashboard-title">
            Título
            <input
              className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
              id="dashboard-title"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              maxLength={160}
              required
            />
          </label>
          <label className="block" htmlFor="dashboard-description">
            Descripción
            <input
              className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
              id="dashboard-description"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              maxLength={500}
            />
          </label>
          <button
            className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-60"
            type="submit"
            disabled={create.isPending || title.trim().length === 0}
          >
            Crear dashboard
          </button>
        </form>
      ) : null}

      {list.isPending ? <p>Cargando dashboards…</p> : null}
      {list.data === undefined ? null : list.data.length === 0 ? (
        <p>Todavía no tenés dashboards.</p>
      ) : (
        <ul className="space-y-3">
          {list.data.map((dashboard) => (
            <li
              className="flex flex-wrap items-center justify-between gap-3 rounded border p-4"
              key={dashboard.id}
            >
              <div>
                <Link className="text-lg font-medium underline" to={`/dashboards/${dashboard.id}`}>
                  {dashboard.title}
                </Link>
                {dashboard.description === null ? null : (
                  <p className="text-sm text-slate-500 dark:text-slate-400">
                    {dashboard.description}
                  </p>
                )}
              </div>
              {canWrite ? (
                <button
                  className="rounded border px-3 py-1"
                  type="button"
                  disabled={remove.isPending}
                  onClick={() => void remove.mutateAsync(dashboard.id)}
                >
                  Eliminar
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
