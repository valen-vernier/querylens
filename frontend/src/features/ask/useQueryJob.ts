import { postJson } from "@/shared/api/client";
import { useWebSocket } from "@/shared/hooks/useWebSocket";
import { firstError } from "@/shared/utils/errors";
import type { AskJobAccepted, AskResponse } from "@/types/api";
import { useCallback, useState } from "react";

export interface QueryJobState {
  jobId: string | null;
  statuses: string[];
  result: AskResponse | null;
  error: string | null;
}

export function useQueryJob(): QueryJobState & {
  start: (question: string, limit?: number) => Promise<void>;
  reset: () => void;
} {
  const [jobId, setJobId] = useState<string | null>(null);
  const [statuses, setStatuses] = useState<string[]>([]);
  const [result, setResult] = useState<AskResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { close } = useWebSocket({
    path: "/ws/ask",
    enabled: jobId !== null,
    key: jobId ?? "",
    payload: jobId === null ? null : { job_id: jobId },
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

  const reset = useCallback((): void => {
    close();
    setJobId(null);
    setStatuses([]);
    setResult(null);
    setError(null);
  }, [close]);

  const start = useCallback(
    async (question: string, limit?: number): Promise<void> => {
      close();
      setJobId(null);
      setStatuses([]);
      setResult(null);
      setError(null);
      try {
        const body: Record<string, unknown> = { question };
        if (limit !== undefined) {
          body.limit = limit;
        }
        const accepted = await postJson<AskJobAccepted>("/api/v1/queries/ask", body);
        setJobId(accepted.job_id);
      } catch (cause: unknown) {
        setError(firstError(cause, null));
      }
    },
    [close],
  );

  return { jobId, statuses, result, error, start, reset };
}
