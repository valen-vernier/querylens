import { saveTokens } from "@/shared/api";
import { parseWsMessage, websocketUrl } from "@/shared/ws";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

describe("shared/ws", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    localStorage.clear();
  });

  it("construye la URL del WebSocket con el token de acceso", () => {
    saveTokens({
      access_token: "token-ws",
      refresh_token: "refresh-ws",
      token_type: "bearer",
    });

    expect(websocketUrl("/ws/ask")).toBe("ws://localhost:8000/ws/ask?token=token-ws");
  });

  it("interpreta los mensajes de estado, resultado y error", () => {
    expect(parseWsMessage('{"type":"status","status":"validating"}')).toEqual({
      type: "status",
      status: "validating",
    });

    const error = parseWsMessage(
      '{"type":"error","error":{"code":"invalid_sql","message":"SQL no segura","details":{}}}',
    );
    expect(error).toEqual({
      type: "error",
      error: { code: "invalid_sql", message: "SQL no segura", details: {} },
    });

    const result = parseWsMessage('{"type":"result","data":{"id":"1"}}');
    expect(result?.type).toBe("result");
    expect(parseWsMessage("no es json")).toBeNull();
  });
});
