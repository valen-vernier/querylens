import { RequireAuth } from "@/app/RequireAuth";
import { AskJobPage } from "@/features/ask/AskJobPage";
import { AskPage } from "@/features/ask/AskPage";
import { AskWebSocketPage } from "@/features/ask/AskWebSocketPage";
import { AdminPage } from "@/features/admin/AdminPage";
import { LoginPage } from "@/features/auth/LoginPage";
import { DashboardDetailPage } from "@/features/dashboards/DashboardDetailPage";
import { DashboardsPage } from "@/features/dashboards/DashboardsPage";
import { HistoryPage } from "@/features/history/HistoryPage";
import { SavedQueriesPage } from "@/features/history/SavedQueriesPage";
import { SchemaExplorerPage } from "@/features/schema-explorer/SchemaExplorerPage";
import { SqlEditorPage } from "@/features/sql-editor/SqlEditorPage";
import { useAuth } from "@/shared/hooks/useAuth";
import type { ReactElement } from "react";
import { Link, Route, Routes } from "react-router";

export function App(): ReactElement {
  const { user, logout, hasRole } = useAuth();
  const canWrite = hasRole("analyst") || hasRole("admin");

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
      <nav className="mt-6 flex flex-wrap gap-4 underline">
        <Link to="/">Inicio</Link>
        <Link to="/ask">Consultar</Link>
        {user === null ? null : (
          <>
            <Link to="/ask/ws">Consultar en vivo</Link>
            <Link to="/ask/job">Consultar por job</Link>
            <Link to="/history">Historial</Link>
            <Link to="/queries">Consultas guardadas</Link>
            <Link to="/dashboards">Dashboards</Link>
            <Link to="/schema">Explorar esquema</Link>
            {canWrite ? <Link to="/sql">SQL manual</Link> : null}
            {hasRole("admin") ? <Link to="/admin">Administrar</Link> : null}
          </>
        )}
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
        <Route
          path="/ask/ws"
          element={
            <RequireAuth>
              <AskWebSocketPage />
            </RequireAuth>
          }
        />
        <Route
          path="/ask/job"
          element={
            <RequireAuth>
              <AskJobPage />
            </RequireAuth>
          }
        />
        <Route
          path="/history"
          element={
            <RequireAuth>
              <HistoryPage />
            </RequireAuth>
          }
        />
        <Route
          path="/queries"
          element={
            <RequireAuth>
              <SavedQueriesPage />
            </RequireAuth>
          }
        />
        <Route
          path="/dashboards"
          element={
            <RequireAuth>
              <DashboardsPage />
            </RequireAuth>
          }
        />
        <Route
          path="/dashboards/:dashboardId"
          element={
            <RequireAuth>
              <DashboardDetailPage />
            </RequireAuth>
          }
        />
        <Route
          path="/schema"
          element={
            <RequireAuth>
              <SchemaExplorerPage />
            </RequireAuth>
          }
        />
        <Route
          path="/sql"
          element={
            <RequireAuth roles={["analyst", "admin"]}>
              <SqlEditorPage />
            </RequireAuth>
          }
        />
        <Route
          path="/admin"
          element={
            <RequireAuth roles={["admin"]}>
              <AdminPage />
            </RequireAuth>
          }
        />
      </Routes>
    </main>
  );
}
