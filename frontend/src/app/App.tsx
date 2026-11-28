import { AskPage } from "@/features/ask/AskPage";
import { LoginPage } from "@/features/auth/LoginPage";
import { useAuth } from "@/shared/auth";
import type { ReactElement, ReactNode } from "react";
import { Link, Navigate, Route, Routes } from "react-router";

function RequireAuth({ children }: { children: ReactNode }): ReactElement {
  const { isAuthenticated, isLoading } = useAuth();
  if (isLoading) {
    return <p>Cargando sesión…</p>;
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function App(): ReactElement {
  const { user, logout } = useAuth();

  return (
    <main className="min-h-screen bg-slate-50 p-8 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">QueryLens</h1>
        {user === null ? null : (
          <div className="flex items-center gap-4 text-sm">
            <span>{user.email}</span>
            <button className="underline" type="button" onClick={logout}>
              Salir
            </button>
          </div>
        )}
      </div>
      <p className="mt-2">Análisis de datos con lenguaje natural.</p>
      <nav className="mt-6 flex gap-4 underline">
        <Link to="/">Inicio</Link>
        <Link to="/ask">Consultar</Link>
        {user === null ? <Link to="/login">Iniciar sesión</Link> : null}
      </nav>
      <Routes>
        <Route
          path="/"
          element={
            <p>
              {user === null
                ? "Inicia sesión para consultar los datos de demostración."
                : `Sesión activa con roles: ${user.roles.join(", ")}.`}
            </p>
          }
        />
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/ask"
          element={
            <RequireAuth>
              <AskPage />
            </RequireAuth>
          }
        />
      </Routes>
    </main>
  );
}
