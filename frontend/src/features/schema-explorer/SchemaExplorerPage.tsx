import { apiFetch } from "@/shared/api/client";
import { describeError } from "@/shared/utils/errors";
import { queryKeys } from "@/shared/utils/queryKeys";
import type { TableDetail, TableInfo } from "@/types/api";
import { useQuery } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { useState } from "react";

export function SchemaExplorerPage(): ReactElement {
  const [selected, setSelected] = useState("orders");
  const tables = useQuery<TableInfo[], unknown>({
    queryKey: queryKeys.schemaTables(),
    queryFn: async () => await apiFetch<TableInfo[]>("/api/v1/schema/tables"),
  });
  const detail = useQuery<TableDetail, unknown>({
    queryKey: queryKeys.schemaTable(selected),
    queryFn: async () => await apiFetch<TableDetail>(`/api/v1/schema/tables/${selected}`),
    enabled: selected.length > 0,
  });

  const error = describeError(tables.error, "") || describeError(detail.error, "");

  return (
    <section className="mt-8 space-y-6">
      <h2 className="text-2xl font-semibold">Explorador de esquema</h2>
      <p className="text-sm text-slate-500 dark:text-slate-400">
        Relaciones consultables del esquema <code>demo</code>.
      </p>

      {error.length === 0 ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {error}
        </p>
      )}

      {tables.isPending ? <p>Cargando tablas…</p> : null}
      <div className="flex flex-wrap gap-2">
        {(tables.data ?? []).map((table) => (
          <button
            className={`rounded border px-3 py-1 ${
              selected === table.name ? "bg-blue-600 text-white" : ""
            }`}
            key={table.name}
            type="button"
            onClick={() => setSelected(table.name)}
          >
            {table.name}
          </button>
        ))}
      </div>

      {detail.isPending ? <p>Cargando detalle…</p> : null}
      {detail.data === undefined ? null : (
        <div className="space-y-4">
          <h3 className="text-xl font-semibold">{detail.data.name}</h3>
          <p>{detail.data.kind}</p>
          <div>
            <h4 className="font-medium">Columnas</h4>
            <ul className="list-inside list-disc text-sm">
              {detail.data.columns.map((column) => (
                <li key={column.name}>
                  {column.name} — {column.data_type}
                  {column.is_primary_key ? " (PK)" : ""}
                  {column.is_foreign_key ? " (FK)" : ""}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h4 className="font-medium">Claves</h4>
            <p className="text-sm">{detail.data.keys.length} clave(s)</p>
          </div>
          <div>
            <h4 className="font-medium">Índices</h4>
            <p className="text-sm">{detail.data.indexes.length} índice(s)</p>
          </div>
        </div>
      )}
    </section>
  );
}
