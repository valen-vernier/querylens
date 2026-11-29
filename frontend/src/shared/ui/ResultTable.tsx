import { formatCellValue } from "@/shared/utils/format";
import type { ExecutionResult } from "@/types/api";
import type { ReactElement } from "react";

export function ResultTable({ result }: { result: ExecutionResult }): ReactElement {
  if (result.rows.length === 0) {
    return <p>La consulta no devolvió filas.</p>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <thead>
          <tr>
            {result.columns.map((column, index) => (
              <th className="border p-2" key={`${column}-${index}`}>
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {result.rows.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {result.columns.map((column, columnIndex) => (
                <td className="border p-2" key={`${column}-${columnIndex}`}>
                  {formatCellValue(row[column])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
