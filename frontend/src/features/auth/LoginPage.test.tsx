import { App } from "@/app/App";
import { AuthProvider } from "@/shared/auth";
import type { TokenResponse, UserRead } from "@/types/api";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const tokens: TokenResponse = {
  access_token: "token-de-prueba",
  refresh_token: "refresh-de-prueba",
  token_type: "bearer",
};

const user: UserRead = {
  id: "f4b9e9e6-0000-4000-8000-000000000002",
  email: "user@example.com",
  is_active: true,
  roles: ["viewer"],
};

describe("LoginPage", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("autentica al usuario y lo lleva a la consulta", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(new Response(JSON.stringify(tokens), { status: 200 }))
        .mockResolvedValueOnce(new Response(JSON.stringify(user), { status: 200 })),
    );
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });
    const eventUser = userEvent.setup();
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/login"]}>
          <AuthProvider>
            <App />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    await eventUser.type(screen.getByLabelText(/correo electrónico/i), user.email);
    await eventUser.type(screen.getByLabelText(/contraseña/i), "contraseña-segura");
    await eventUser.click(screen.getByRole("button", { name: "Entrar" }));

    expect(await screen.findByText(user.email)).toBeInTheDocument();
    expect(await screen.findByLabelText(/pregunta sobre los datos/i)).toBeInTheDocument();
    expect(localStorage.getItem("querylens.access_token")).toBe(tokens.access_token);
  });
});
