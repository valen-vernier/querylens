import { AskWebSocketPage } from "@/features/ask/AskWebSocketPage";
import { saveTokens } from "@/shared/api";
import type { AskResponse } from "@/types/api";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

class FakeWebSocket {
  static last: FakeWebSocket | null = null;

  readonly url: string;
  readonly sent: string[] = [];
  closed = false;
  onopen: ((event: Event) => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  onclose: ((event: Event) => void) | null = null;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.last = this;
    setTimeout(() => this.onopen?.(new Event("open")), 0);
  }

  send(data: string): void {
    this.sent.push(data);
  }

  close(): void {
    this.closed = true;
  }

  emit(data: string): void {
    this.onmessage?.(new MessageEvent("message", { data }));
  }
}

const response: AskResponse = {
  id: "f4b9e9e6-0000-4000-8000-000000000002",
  question: "dame un número",
  generated_sql: "SELECT 1 AS answer LIMIT 100",
  limit: 100,
  columns: ["answer"],
  rows: [{ answer: 1 }],
  row_count: 1,
  duration_ms: 4,
  chart: { kind: "table", x: null, y: null },
  explain: null,
};

describe("AskWebSocketPage", () => {
  beforeEach(() => {
    localStorage.clear();
    FakeWebSocket.last = null;
    saveTokens({
      access_token: "token-ws-page",
      refresh_token: "refresh-ws-page",
      token_type: "bearer",
    });
    vi.stubGlobal("WebSocket", FakeWebSocket);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("envía la pregunta y muestra estados y resultado del WebSocket", async () => {
    const user = userEvent.setup();
    render(<AskWebSocketPage />);

    await user.type(screen.getByLabelText("Pregunta sobre los datos"), "dame un número");
    await user.click(screen.getByRole("button", { name: "Consultar en vivo" }));

    await waitFor(() => {
      expect(FakeWebSocket.last?.sent).toHaveLength(1);
    });
    const socket = FakeWebSocket.last;
    expect(socket).not.toBeNull();
    if (socket === null) {
      throw new Error("No se creó el WebSocket");
    }
    expect(socket.url).toContain("token=token-ws-page");
    expect(socket.sent[0]).toContain("dame un número");

    await act(async () => {
      socket.emit('{"type":"status","status":"validating"}');
    });
    expect(await screen.findByText("validating")).toBeInTheDocument();

    await act(async () => {
      socket.emit(JSON.stringify({ type: "result", data: response }));
    });
    expect(await screen.findByRole("columnheader", { name: "answer" })).toBeInTheDocument();
    expect(socket.closed).toBe(true);
  });
});
