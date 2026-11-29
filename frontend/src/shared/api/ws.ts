import { API_BASE_URL, getAccessToken } from "@/shared/api/client";
import type { ApiErrorBody, WsMessage } from "@/types/api";

type ResultData = Extract<WsMessage, { type: "result" }>["data"];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function websocketUrl(path: string): string | null {
  const token = getAccessToken();
  if (token === null) {
    return null;
  }
  const url = new URL(API_BASE_URL);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  url.pathname = `${url.pathname.replace(/\/$/, "")}${normalizedPath}`;
  url.searchParams.set("token", token);
  return url.toString();
}

export function parseWsMessage(raw: string): WsMessage | null {
  let payload: unknown;
  try {
    payload = JSON.parse(raw) as unknown;
  } catch {
    return null;
  }
  if (!isRecord(payload)) {
    return null;
  }
  if (payload.type === "status" && typeof payload.status === "string") {
    return { type: "status", status: payload.status };
  }
  if (payload.type === "result" && isRecord(payload.data)) {
    return { type: "result", data: payload.data as unknown as ResultData };
  }
  if (payload.type === "error" && isRecord(payload.error)) {
    const { code, message, details } = payload.error;
    if (typeof code === "string" && typeof message === "string") {
      const error: ApiErrorBody = { code: code as ApiErrorBody["code"], message };
      if (isRecord(details)) {
        error.details = details;
      }
      return { type: "error", error };
    }
  }
  return null;
}
