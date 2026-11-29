import type { TokenResponse } from "@/types/api";

const ACCESS_TOKEN_KEY = "querylens.access_token";
const REFRESH_TOKEN_KEY = "querylens.refresh_token";
const configuredBaseUrl = import.meta.env.VITE_API_URL;
export const API_BASE_URL =
  typeof configuredBaseUrl === "string" && configuredBaseUrl.trim().length > 0
    ? configuredBaseUrl.replace(/\/$/, "")
    : "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> | null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toApiError(status: number, payload: unknown): ApiError {
  if (isRecord(payload) && isRecord(payload.error)) {
    const { code, message, details } = payload.error;
    if (typeof code === "string" && typeof message === "string") {
      return new ApiError(status, code, message, isRecord(details) ? details : null);
    }
  }
  return new ApiError(status, "unknown_error", `La solicitud falló con estado ${status}`, null);
}

async function readJson(response: Response): Promise<unknown> {
  return await response.json().catch(() => null);
}

export function saveTokens(tokens: TokenResponse): void {
  localStorage.setItem(ACCESS_TOKEN_KEY, tokens.access_token);
  localStorage.setItem(REFRESH_TOKEN_KEY, tokens.refresh_token);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
}

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  const token = getAccessToken();
  if (token !== null) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  const payload = await readJson(response);
  if (!response.ok) {
    throw toApiError(response.status, payload);
  }
  return payload as T;
}

export async function postJson<T>(path: string, body: Record<string, unknown>): Promise<T> {
  return await apiFetch<T>(path, { method: "POST", body: JSON.stringify(body) });
}

export async function patchJson<T>(path: string, body: Record<string, unknown>): Promise<T> {
  return await apiFetch<T>(path, { method: "PATCH", body: JSON.stringify(body) });
}

export async function deleteVoid(path: string): Promise<void> {
  await apiFetch<void>(path, { method: "DELETE" });
}
