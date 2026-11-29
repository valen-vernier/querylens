import { apiFetch, deleteVoid, patchJson, postJson } from "@/shared/api/client";
import { ResultView } from "@/shared/ui/ResultView";
import { SqlEditor } from "@/shared/ui/SqlEditor";
import { useAuth } from "@/shared/hooks/useAuth";
import { firstError } from "@/shared/utils/errors";
import { queryKeys } from "@/shared/utils/queryKeys";
import type {
  DashboardDetail,
  SqlExecuteResponse,
  WidgetRead,
  WidgetType,
  WidgetUpdate,
} from "@/types/api";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent, ReactElement } from "react";
import { useMemo, useState } from "react";
import { Responsive, WidthProvider } from "react-grid-layout/legacy";
import type { Layout, LayoutItem, ResponsiveLayouts } from "react-grid-layout/legacy";
import { Link, useParams } from "react-router";

const WIDGET_TYPES: WidgetType[] = ["table", "bar", "line", "pie", "metric"];
const DEFAULT_WIDGET_SQL =
  "SELECT status, count(*) AS total FROM demo.orders GROUP BY status LIMIT 100";
const DEFAULT_COLUMNS = 12;
const DEFAULT_ROW_HEIGHT = 80;
const ResponsiveGridLayout = WidthProvider(Responsive);

interface LayoutOverride {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface WidgetCardProps {
  dashboardId: string;
  widget: WidgetRead;
  canWrite: boolean;
  onDeleted: (widgetId: string) => void;
}

function WidgetCard({ dashboardId, widget, canWrite, onDeleted }: WidgetCardProps): ReactElement {
  const [result, setResult] = useState<SqlExecuteResponse | null>(null);
  const execute = useMutation<SqlExecuteResponse, unknown, null>({
    mutationFn: async () =>
      await postJson<SqlExecuteResponse>(
        `/api/v1/dashboards/${dashboardId}/widgets/${widget.id}/data`,
        { limit: 100, explain: false },
      ),
    onSuccess: (response: SqlExecuteResponse) => setResult(response),
  });
  const remove = useMutation<void, unknown, null>({
    mutationFn: async () =>
      await deleteVoid(`/api/v1/dashboards/${dashboardId}/widgets/${widget.id}`),
    onSuccess: () => onDeleted(widget.id),
  });

  return (
    <article className="rounded border p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-lg font-medium">{widget.title}</h3>
        <span className="text-sm text-slate-500 dark:text-slate-400">{widget.widget_type}</span>
      </div>
      <pre className="mt-2 overflow-x-auto rounded bg-slate-100 p-3 text-xs dark:bg-slate-900">
        {widget.sql}
      </pre>
      <div className="mt-3 flex gap-2">
        <button
          className="rounded border px-3 py-1"
          type="button"
          disabled={execute.isPending}
          onClick={() => void execute.mutateAsync(null)}
        >
          Ejecutar widget
        </button>
        {canWrite ? (
          <button
            className="rounded border px-3 py-1"
            type="button"
            disabled={remove.isPending}
            onClick={() => void remove.mutateAsync(null)}
          >
            Eliminar widget
          </button>
        ) : null}
      </div>
      {firstError(execute.error, remove.error) === null ? null : (
        <p className="mt-2 text-sm text-red-600 dark:text-red-400" role="alert">
          {firstError(execute.error, remove.error)}
        </p>
      )}
      {result === null ? null : (
        <div className="mt-4">
          <ResultView result={result} sql={result.sql} explain={result.explain} />
        </div>
      )}
    </article>
  );
}

export function DashboardDetailPage(): ReactElement {
  const { dashboardId } = useParams<{ dashboardId: string }>();
  const id = dashboardId ?? "";
  const { hasRole } = useAuth();
  const canWrite = hasRole("analyst") || hasRole("admin");
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const [widgetType, setWidgetType] = useState<WidgetType>("bar");
  const [sql, setSql] = useState(DEFAULT_WIDGET_SQL);
  const [position, setPosition] = useState("0");
  const [layoutOverrides, setLayoutOverrides] = useState<Record<string, LayoutOverride>>({});

  const detail = useQuery<DashboardDetail, unknown>({
    queryKey: queryKeys.dashboard(id),
    queryFn: async () => await apiFetch<DashboardDetail>(`/api/v1/dashboards/${id}`),
    enabled: id.length > 0,
  });

  const create = useMutation<WidgetRead, unknown, null>({
    mutationFn: async () => {
      const parsedPosition = Number(position);
      const safePosition =
        Number.isInteger(parsedPosition) && parsedPosition >= 0 ? parsedPosition : 0;
      return await postJson<WidgetRead>(`/api/v1/dashboards/${id}/widgets`, {
        title,
        widget_type: widgetType,
        sql,
        config: {},
        axes: {},
        position: safePosition,
        width: 6,
        height: 4,
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.dashboard(id) });
      setTitle("");
      setPosition("0");
      setSql(DEFAULT_WIDGET_SQL);
    },
  });

  const gridColumns = detail.data?.grid_columns ?? DEFAULT_COLUMNS;
  const rowHeight = detail.data?.row_height ?? DEFAULT_ROW_HEIGHT;

  const updateLayout = useMutation<WidgetRead, unknown, { widgetId: string; patch: WidgetUpdate }>({
    mutationFn: async ({ widgetId, patch }) =>
      await patchJson<WidgetRead>(`/api/v1/dashboards/${id}/widgets/${widgetId}`, patch),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.dashboard(id) });
    },
  });

  const layouts = useMemo<ResponsiveLayouts>(() => {
    const layout: Layout = (detail.data?.widgets ?? []).map((widget) => {
      const override = layoutOverrides[widget.id];
      return {
        i: widget.id,
        x: override?.x ?? widget.position % gridColumns,
        y: override?.y ?? Math.floor(widget.position / gridColumns),
        w: override?.w ?? widget.width,
        h: override?.h ?? widget.height,
        minW: 2,
        minH: 2,
      };
    });
    return { lg: layout };
  }, [detail.data, gridColumns, layoutOverrides]);

  function persistLayout(item: LayoutItem): void {
    if (!canWrite) {
      return;
    }
    setLayoutOverrides((current) => ({
      ...current,
      [item.i]: { x: item.x, y: item.y, w: item.w, h: item.h },
    }));
    const patch: WidgetUpdate = {
      position: item.y * gridColumns + item.x,
      width: item.w,
      height: item.h,
    };
    void updateLayout.mutateAsync({ widgetId: item.i, patch });
  }

  async function handleDeleted(): Promise<void> {
    await queryClient.invalidateQueries({ queryKey: queryKeys.dashboard(id) });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    await create.mutateAsync(null);
  }

  if (id.length === 0) {
    return <p>No se indicó un dashboard.</p>;
  }

  const error = firstError(detail.error, create.error, updateLayout.error);

  function handleDragStop(
    _layout: Layout,
    _oldItem: LayoutItem | null,
    newItem: LayoutItem | null,
  ): void {
    if (newItem === null) {
      return;
    }
    persistLayout(newItem);
  }

  function handleResizeStop(
    _layout: Layout,
    _oldItem: LayoutItem | null,
    newItem: LayoutItem | null,
  ): void {
    if (newItem === null) {
      return;
    }
    persistLayout(newItem);
  }

  return (
    <section className="mt-8 space-y-6">
      <Link className="underline" to="/dashboards">
        Volver a dashboards
      </Link>
      <h2 className="text-2xl font-semibold">{detail.data?.title ?? "Detalle del dashboard"}</h2>
      {detail.data?.description === null || detail.data === undefined ? null : (
        <p>{detail.data.description}</p>
      )}

      {detail.isPending ? <p>Cargando dashboard…</p> : null}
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
          <label className="block" htmlFor="widget-title">
            Título del widget
            <input
              className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
              id="widget-title"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              maxLength={160}
              required
            />
          </label>
          <label className="block" htmlFor="widget-type">
            Tipo
            <select
              className="mt-1 w-full rounded border p-2 dark:bg-slate-900"
              id="widget-type"
              value={widgetType}
              onChange={(event) => setWidgetType(event.target.value as WidgetType)}
            >
              {WIDGET_TYPES.map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>
          </label>
          <label className="block" htmlFor="widget-position">
            Posición
            <input
              className="mt-1 w-32 rounded border p-2 dark:bg-slate-900"
              id="widget-position"
              type="number"
              min={0}
              value={position}
              onChange={(event) => setPosition(event.target.value)}
            />
          </label>
          <div>
            <span className="block font-medium">SQL del widget</span>
            <div className="mt-1">
              <SqlEditor value={sql} onChange={setSql} />
            </div>
          </div>
          <button
            className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-60"
            type="submit"
            disabled={create.isPending || title.trim().length === 0 || sql.trim().length === 0}
          >
            Agregar widget
          </button>
        </form>
      ) : null}

      {detail.data === undefined ? null : detail.data.widgets.length === 0 ? (
        <p>Este dashboard todavía no tiene widgets.</p>
      ) : (
        <div className="space-y-4" data-testid="dashboard-grid">
          <ResponsiveGridLayout
            breakpoints={{ lg: 1200, md: 996, sm: 768, xs: 480, xxs: 0 }}
            cols={{ lg: gridColumns, md: 8, sm: 6, xs: 4, xxs: 2 }}
            rowHeight={rowHeight}
            layouts={layouts}
            isDraggable={canWrite}
            isResizable={canWrite}
            draggableCancel="button,input,textarea"
            resizeHandles={["se"]}
            onDragStop={handleDragStop}
            onResizeStop={handleResizeStop}
          >
            {detail.data.widgets.map((widget) => (
              <div key={widget.id}>
                <WidgetCard
                  canWrite={canWrite}
                  dashboardId={id}
                  onDeleted={() => void handleDeleted()}
                  widget={widget}
                />
              </div>
            ))}
          </ResponsiveGridLayout>
        </div>
      )}
    </section>
  );
}
