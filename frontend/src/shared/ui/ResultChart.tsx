import { toChartLabel, toChartNumber } from "@/shared/utils/format";
import type { ExecutionResult } from "@/types/api";
import type { ReactElement } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface ChartDatum {
  label: string;
  value: number;
}

const COLORS = ["#2563eb", "#16a34a", "#f97316", "#9333ea", "#e11d48", "#0ea5e9"] as const;
const CHART_WIDTH = 640;
const CHART_HEIGHT = 300;

function buildSeries(result: ExecutionResult): ChartDatum[] {
  const { x, y } = result.chart;
  if (x === null || y === null) {
    return [];
  }
  return result.rows.flatMap((row) => {
    const value = toChartNumber(row[y]);
    return value === null ? [] : [{ label: toChartLabel(row[x]), value }];
  });
}

function buildDistribution(result: ExecutionResult): ChartDatum[] {
  const key = result.chart.x;
  if (key === null) {
    return [];
  }
  const counts = new Map<string, number>();
  for (const row of result.rows) {
    const label = toChartLabel(row[key]);
    counts.set(label, (counts.get(label) ?? 0) + 1);
  }
  return Array.from(counts, ([label, value]) => ({ label, value }));
}

export function ResultChart({ result }: { result: ExecutionResult }): ReactElement | null {
  const { kind } = result.chart;

  if (kind === "metric") {
    const column = result.chart.y;
    const firstRow = result.rows[0];
    const value =
      column === null || firstRow === undefined ? null : toChartNumber(firstRow[column]);
    if (value === null) {
      return null;
    }
    return (
      <div data-testid="result-chart" className="rounded bg-blue-50 p-6 dark:bg-blue-950">
        <p className="text-sm text-blue-700 dark:text-blue-300">{column ?? "Métrica"}</p>
        <p className="text-4xl font-bold text-blue-900 dark:text-blue-100">{value}</p>
      </div>
    );
  }

  if (kind === "table") {
    return null;
  }

  const data = kind === "pie" ? buildDistribution(result) : buildSeries(result);
  if (data.length === 0) {
    return null;
  }

  if (kind === "pie") {
    return (
      <div data-testid="result-chart" className="overflow-x-auto">
        <PieChart width={CHART_WIDTH} height={CHART_HEIGHT}>
          <Pie data={data} dataKey="value" nameKey="label" outerRadius={100}>
            {data.map((datum, index) => (
              <Cell
                key={`${datum.label}-${index}`}
                fill={COLORS[index % COLORS.length] ?? "#2563eb"}
              />
            ))}
          </Pie>
          <Tooltip />
          <Legend />
        </PieChart>
      </div>
    );
  }

  const seriesName = result.chart.y ?? "valor";
  return (
    <div data-testid="result-chart" className="overflow-x-auto">
      {kind === "line" ? (
        <LineChart
          width={CHART_WIDTH}
          height={CHART_HEIGHT}
          data={data}
          margin={{ top: 8, right: 24, bottom: 8, left: 8 }}
        >
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="label" />
          <YAxis />
          <Tooltip />
          <Legend />
          <Line type="monotone" dataKey="value" name={seriesName} stroke="#2563eb" />
        </LineChart>
      ) : (
        <BarChart
          width={CHART_WIDTH}
          height={CHART_HEIGHT}
          data={data}
          margin={{ top: 8, right: 24, bottom: 8, left: 8 }}
        >
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="label" />
          <YAxis />
          <Tooltip />
          <Legend />
          <Bar dataKey="value" name={seriesName} fill="#2563eb" />
        </BarChart>
      )}
    </div>
  );
}
