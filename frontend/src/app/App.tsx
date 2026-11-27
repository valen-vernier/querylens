import type { ReactElement } from "react";
import { Link, Route, Routes } from "react-router";

export function App(): ReactElement {
  return (
    <main className="min-h-screen bg-slate-50 p-8 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <h1 className="text-3xl font-bold">QueryLens</h1>
      <p className="mt-2">Análisis de datos con lenguaje natural.</p>
      <nav className="mt-6 flex gap-4 underline">
        <Link to="/">Inicio</Link>
        <Link to="/ask">Consultar</Link>
      </nav>
      <Routes>
        <Route path="/" element={<p>Listo para construir.</p>} />
        <Route path="/ask" element={<p>Pregunta lo que quieras saber de tus datos.</p>} />
      </Routes>
    </main>
  );
}
