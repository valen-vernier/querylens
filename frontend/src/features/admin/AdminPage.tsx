import { apiFetch, patchJson } from "@/shared/api/client";
import { useAuth } from "@/shared/hooks/useAuth";
import { describeError } from "@/shared/utils/errors";
import { queryKeys } from "@/shared/utils/queryKeys";
import type { AdminMetrics, UserRead, UserRole } from "@/types/api";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { useState } from "react";

const ROLES: UserRole[] = ["viewer", "analyst", "admin"];

interface RoleDraft {
  userId: string;
  roles: UserRole[];
}

export function AdminPage(): ReactElement {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [drafts, setDrafts] = useState<Record<string, UserRole[]>>({});
  const users = useQuery<UserRead[], unknown>({
    queryKey: queryKeys.users(),
    queryFn: async () => await apiFetch<UserRead[]>("/users"),
  });
  const metrics = useQuery<AdminMetrics, unknown>({
    queryKey: queryKeys.adminMetrics(),
    queryFn: async () => await apiFetch<AdminMetrics>("/api/v1/admin/metrics"),
  });

  const update = useMutation<UserRead, unknown, RoleDraft>({
    mutationFn: async ({ userId, roles }) =>
      await patchJson<UserRead>(`/users/${userId}/roles`, { roles }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.users() });
    },
  });

  function toggleRole(userId: string, role: UserRole, baseRoles: UserRole[]): void {
    setDrafts((current) => {
      const roles = current[userId] ?? baseRoles;
      const next = roles.includes(role)
        ? roles.filter((value) => value !== role)
        : [...roles, role];
      return { ...current, [userId]: next };
    });
  }

  async function save(userId: string, baseRoles: UserRole[]): Promise<void> {
    const roles = drafts[userId] ?? baseRoles;
    await update.mutateAsync({ userId, roles });
  }

  return (
    <section className="mt-8 space-y-6">
      <h2 className="text-2xl font-semibold">Administración de usuarios</h2>
      <p className="text-sm text-slate-500 dark:text-slate-400">
        Sesión activa: {user?.email ?? "desconocida"}.
      </p>

      {users.isPending ? <p>Cargando usuarios…</p> : null}
      {describeError(users.error, "").length === 0 &&
      describeError(metrics.error, "").length === 0 &&
      describeError(update.error, "").length === 0 ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {describeError(users.error, "") ||
            describeError(metrics.error, "") ||
            describeError(update.error, "")}
        </p>
      )}

      {metrics.data === undefined ? null : (
        <dl className="grid grid-cols-2 gap-3 rounded border p-4 text-sm sm:grid-cols-3">
          <div>
            <dt>Usuarios</dt>
            <dd className="text-lg font-semibold">{metrics.data.users}</dd>
          </div>
          <div>
            <dt>Consultas</dt>
            <dd className="text-lg font-semibold">{metrics.data.query_history}</dd>
          </div>
          <div>
            <dt>Consultas fallidas</dt>
            <dd className="text-lg font-semibold">{metrics.data.failed_queries}</dd>
          </div>
          <div>
            <dt>Guardadas</dt>
            <dd className="text-lg font-semibold">{metrics.data.saved_queries}</dd>
          </div>
          <div>
            <dt>Dashboards</dt>
            <dd className="text-lg font-semibold">{metrics.data.dashboards}</dd>
          </div>
          <div>
            <dt>Eventos de auditoría</dt>
            <dd className="text-lg font-semibold">{metrics.data.audit_events}</dd>
          </div>
        </dl>
      )}

      <ul className="space-y-4">
        {(users.data ?? []).map((item) => {
          const roles = drafts[item.id] ?? item.roles;
          return (
            <li className="rounded border p-4" key={item.id}>
              <p className="font-medium">{item.email}</p>
              <div className="mt-2 flex flex-wrap gap-4">
                {ROLES.map((role) => (
                  <label className="flex items-center gap-2 text-sm" key={role}>
                    <input
                      checked={roles.includes(role)}
                      type="checkbox"
                      onChange={() => toggleRole(item.id, role, item.roles)}
                    />
                    {role}
                  </label>
                ))}
              </div>
              <button
                className="mt-3 rounded border px-3 py-1"
                type="button"
                disabled={update.isPending}
                onClick={() => void save(item.id, item.roles)}
              >
                Guardar roles
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
