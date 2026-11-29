import { ApiError } from "@/shared/api";
import { useAuth } from "@/shared/hooks/useAuth";
import type { FormEvent, ReactElement } from "react";
import { useState } from "react";
import { useNavigate } from "react-router";

function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return "No se pudo iniciar sesión";
}

export function LoginPage(): ReactElement {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await login(email, password);
      navigate("/ask");
    } catch (loginError: unknown) {
      setError(describeError(loginError));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="mx-auto mt-10 max-w-md rounded-lg border border-slate-200 p-6 dark:border-slate-800">
      <h2 className="text-2xl font-semibold">Iniciar sesión</h2>
      <form className="mt-6 space-y-4" onSubmit={(event) => void handleSubmit(event)}>
        <label className="block" htmlFor="email">
          Correo electrónico
          <input
            id="email"
            className="mt-1 w-full rounded border px-3 py-2 dark:bg-slate-900"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
        </label>
        <label className="block" htmlFor="password">
          Contraseña
          <input
            id="password"
            className="mt-1 w-full rounded border px-3 py-2 dark:bg-slate-900"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </label>
        {error === null ? null : (
          <p className="text-sm text-red-600 dark:text-red-400" role="alert">
            {error}
          </p>
        )}
        <button
          className="w-full rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-60"
          type="submit"
          disabled={isSubmitting}
        >
          {isSubmitting ? "Entrando…" : "Entrar"}
        </button>
      </form>
    </section>
  );
}
