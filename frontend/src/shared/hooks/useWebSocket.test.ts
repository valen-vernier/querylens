import { saveTokens } from "@/shared/api/client";
import { useWebSocket } from "@/shared/hooks/useWebSocket";
import type { AskResponse } from "@/types/api";
import { act, renderHook } from "@testing-library/react";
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

  drop(): void {
    this.onerror?.(new Event("error"));
    this.onclose?.(new Event("close"));
  }

  close(): void {
    this.closed = true;
  }
}

const result: AskResponse = {
  id: "aaaaaaaa-0000-4000-8000-000000000001",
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

describe("useWebSocket", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
    FakeWebSocket.instances = [];
    saveTokens({
      access_token: "token-hook",
      refresh_token: "refresh-hook",
      token_type: "bearer",
    });
    vi.stubGlobal("WebSocket", FakeWebSocket);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("envía el payload al abrir y cierra al recibir un resultado", () => {
    const onMessage = vi.fn();
    renderHook(() =>
      useWebSocket({
        path: "/ws/ask",
        enabled: true,
        payload: { question: "dame un número" },
        onMessage,
      }),
    );

    const socket = FakeWebSocket.instances[0];
    expect(socket).toBeDefined();
    if (socket === undefined) {
      throw new Error("No se creó el WebSocket");
    }
    act(() => socket.open());

    expect(socket.sent).toEqual([JSON.stringify({ question: "dame un número" })]);
    act(() => socket.emit(JSON.stringify({ type: "status", status: "validating" })));
    expect(onMessage).toHaveBeenCalledWith({ type: "status", status: "validating" });

    act(() => socket.emit(JSON.stringify({ type: "result", data: result })));
    expect(onMessage).toHaveBeenCalledWith({ type: "result", data: result });
    expect(socket.closed).toBe(true);
  });

  it("reconecta con backoff exponencial mientras no haya resultado", () => {
    renderHook(() =>
      useWebSocket({
        path: "/ws/ask",
        enabled: true,
        maxRetries: 2,
        retryDelayMs: 100,
        onMessage: vi.fn(),
      }),
    );

    const first = FakeWebSocket.instances[0];
    if (first === undefined) {
      throw new Error("No se creó el WebSocket");
    }
    act(() => first.drop());

    act(() => {
      vi.advanceTimersByTime(100);
    });
    expect(FakeWebSocket.instances).toHaveLength(2);

    const second = FakeWebSocket.instances[1];
    if (second === undefined) {
      throw new Error("No se reconectó el WebSocket");
    }
    act(() => second.drop());

    act(() => {
      vi.advanceTimersByTime(200);
    });
    expect(FakeWebSocket.instances).toHaveLength(3);
  });
});
