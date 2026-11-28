import { ApiError, apiFetch, saveTokens } from "@/shared/api";
import { afterEach, describe, expect, it, vi } from "vitest";

describe("apiFetch", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("devuelve el cuerpo parseado cuando la respuesta es correcta", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ status: "ok" }), { status: 200 })),
    );

    await expect(apiFetch<{ status: string }>("/health")).resolves.toEqual({ status: "ok" });
  });

  it("transforma el error unificado en ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({
              error: {
                code: "authentication_error",
                message: "Credenciales inválidas",
                details: null,
              },
            }),
            { status: 401 },
          ),
      ),
    );

    try {
      await apiFetch("/auth/me");
      throw new Error("La solicitud debía fallar");
    } catch (error: unknown) {
      expect(error).toBeInstanceOf(ApiError);
      if (!(error instanceof ApiError)) {
        throw error;
      }
      expect(error.status).toBe(401);
      expect(error.code).toBe("authentication_error");
      expect(error.message).toBe("Credenciales inválidas");
    }
  });

  it("envía el token de acceso como cabecera", async () => {
    saveTokens({
      access_token: "token-de-prueba",
      refresh_token: "refresh-de-prueba",
      token_type: "bearer",
    });
    const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
      async () => new Response(JSON.stringify({ id: "1" }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await apiFetch("/auth/me");

    const call = fetchMock.mock.calls[0];
    expect(call).toBeDefined();
    if (call === undefined) {
      throw new Error("No se registró la petición");
    }
    const headers = call[1]?.headers;
    expect(headers).toBeInstanceOf(Headers);
    if (headers instanceof Headers) {
      expect(headers.get("Authorization")).toBe("Bearer token-de-prueba");
    }
  });
});
