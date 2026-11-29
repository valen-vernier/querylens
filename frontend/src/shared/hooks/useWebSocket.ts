import { parseWsMessage, websocketUrl } from "@/shared/api/ws";
import type { WsMessage } from "@/types/api";
import { useCallback, useEffect, useRef, useState } from "react";

export type WebSocketStatus = "idle" | "connecting" | "open" | "reconnecting" | "closed";

export interface UseWebSocketOptions {
  path: string;
  enabled: boolean;
  key?: string;
  payload?: Record<string, unknown> | null;
  maxRetries?: number;
  retryDelayMs?: number;
  stopOnTerminal?: boolean;
  onMessage: (message: WsMessage) => void;
  onConnectionError?: (message: string) => void;
}

export interface UseWebSocketResult {
  status: WebSocketStatus;
  connect: () => void;
  close: () => void;
}

export function useWebSocket(options: UseWebSocketOptions): UseWebSocketResult {
  const {
    path,
    enabled,
    key = "",
    payload = null,
    maxRetries = 3,
    retryDelayMs = 500,
    stopOnTerminal = true,
    onMessage,
    onConnectionError,
  } = options;
  const [status, setStatus] = useState<WebSocketStatus>("idle");
  const socketRef = useRef<WebSocket | null>(null);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const attemptRef = useRef(0);
  const stoppedRef = useRef(false);
  const payloadRef = useRef(payload);
  const onMessageRef = useRef(onMessage);
  const onConnectionErrorRef = useRef(onConnectionError);

  payloadRef.current = payload;
  onMessageRef.current = onMessage;
  onConnectionErrorRef.current = onConnectionError;

  const close = useCallback((): void => {
    stoppedRef.current = true;
    if (retryTimerRef.current !== null) {
      clearTimeout(retryTimerRef.current);
      retryTimerRef.current = null;
    }
    socketRef.current?.close();
    socketRef.current = null;
    setStatus("closed");
  }, []);

  const connect = useCallback(
    function start(): void {
      const url = websocketUrl(path);
      if (url === null) {
        onConnectionErrorRef.current?.("Iniciá sesión para usar el canal en vivo.");
        setStatus("closed");
        return;
      }

      stoppedRef.current = false;
      setStatus(attemptRef.current === 0 ? "connecting" : "reconnecting");
      const socket = new WebSocket(url);
      socketRef.current = socket;

      socket.onopen = () => {
        attemptRef.current = 0;
        setStatus("open");
        if (payloadRef.current !== null) {
          socket.send(JSON.stringify(payloadRef.current));
        }
      };

      socket.onmessage = (event: MessageEvent) => {
        if (typeof event.data !== "string") {
          return;
        }
        const message = parseWsMessage(event.data);
        if (message === null) {
          return;
        }
        onMessageRef.current(message);
        if (stopOnTerminal && (message.type === "result" || message.type === "error")) {
          stoppedRef.current = true;
          socket.close();
          setStatus("closed");
        }
      };

      socket.onerror = () => {
        onConnectionErrorRef.current?.("No se pudo conectar con el canal WebSocket.");
      };

      socket.onclose = () => {
        if (socketRef.current === socket) {
          socketRef.current = null;
        }
        if (stoppedRef.current || attemptRef.current >= maxRetries) {
          setStatus("closed");
          return;
        }
        const delay = retryDelayMs * 2 ** attemptRef.current;
        attemptRef.current += 1;
        setStatus("reconnecting");
        retryTimerRef.current = setTimeout(() => {
          retryTimerRef.current = null;
          start();
        }, delay);
      };
    },
    [maxRetries, path, retryDelayMs, stopOnTerminal],
  );

  useEffect(() => {
    if (!enabled) {
      return;
    }
    attemptRef.current = 0;
    connect();
    return () => {
      stoppedRef.current = true;
      if (retryTimerRef.current !== null) {
        clearTimeout(retryTimerRef.current);
        retryTimerRef.current = null;
      }
      socketRef.current?.close();
      socketRef.current = null;
    };
  }, [connect, enabled, key]);

  return { status, connect, close };
}
