import { AskJobPage } from "@/features/ask/AskJobPage";
import { saveTokens } from "@/shared/api/client";
import type { AskResponse } from "@/types/api";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];

  readonly url: string;
  readonly sent: string[] = [];
  closed = false;
  onopen: ((event: Event) => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  onclose: ((event: Event) => void) | null = null;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  open(): void {
    this.onopen?.(new Event("open"));
  }

  emit(data: string): void {
    this.onmessage?.(new MessageEvent("message", { data }));
  }

  send(data: string): void {
    this.sent.push(data);
  }

  close(): void {
    this.closed = true;
  }
}

const result: AskResponse = {
  id: "bbbbbbbb-0000-4000-8000-000000000002",
  question: "dame un número",
  generated_sql: "SELECT 1 AS answer LIMIT 100",
  limit: 100,
  columns: ["answer"],
  rows: [{ answer: 1 }],
  row_count: 1,
  duration_ms: 3,
  chart: { kind: "table", x: null, y: null },
  explain: null,
};

describe("AskJobPage", () => {
  beforeEach(() => {
    localStorage.clear();
    FakeWebSocket.instances = [];
    saveTokens({
      access_token: "token-job",
      refresh_token: "refresh-job",
      token_type: "bearer",
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("encola la consulta y reproduce el job por WebSocket", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
      async () =>
        new Response(JSON.stringify({ job_id: "job-123", status: "received" }), { status: 202 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("WebSocket", FakeWebSocket);
    render(<AskJobPage />);

    await user.type(screen.getByLabelText("Pregunta sobre los datos"), "dame un número");
    await user.click(screen.getByRole("button", { name: "Encolar consulta" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledTimes(1);
    });
    const request = fetchMock.mock.calls[0];
    expect(request?.[0]).toContain("/api/v1/queries/ask");
    expect(await screen.findByText(/job-123/)).toBeInTheDocument();

    await waitFor(() => {
      expect(FakeWebSocket.instances).toHaveLength(1);
    });
    const socket = FakeWebSocket.instances[0];
    if (socket === undefined) {
      throw new Error("No se creó el WebSocket");
    }
    act(() => socket.open());
    expect(JSON.parse(socket.sent[0] ?? "{}")).toEqual({ job_id: "job-123" });

    act(() => socket.emit(JSON.stringify({ type: "status", status: "executing" })));
    expect(await screen.findByText("executing")).toBeInTheDocument();

    act(() => socket.emit(JSON.stringify({ type: "result", data: result })));
    expect(await screen.findByRole("columnheader", { name: "answer" })).toBeInTheDocument();
    expect(socket.closed).toBe(true);
  });
});
