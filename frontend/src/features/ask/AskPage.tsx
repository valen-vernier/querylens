import { ResultView } from "@/shared/components/ResultView";
import { describeError } from "@/shared/errors";
import { apiFetch } from "@/shared/api";
import type { AskResponse } from "@/types/api";
import { useMutation } from "@tanstack/react-query";
import type { FormEvent, ReactElement } from "react";
import { useState } from "react";

export function AskPage(): ReactElement {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<AskResponse | null>(null);
  const mutation = useMutation<AskResponse, unknown, string>({
    mutationFn: async (value: string) =>
      await apiFetch<AskResponse>("/ask", {
        method: "POST",
        body: JSON.stringify({ question: value }),
      }),
    onSuccess: (response: AskResponse) => setResult(response),
  });

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    await mutation.mutateAsync(question);
  }

  return (
    <section className="mt-8 space-y-6">
      <form className="space-y-4" onSubmit={(event) => void handleSubmit(event)}>
        <label className="block" htmlFor="question">
          Pregunta sobre los datos
          <textarea
            id="question"
            className="mt-1 w-full rounded border p-3 dark:bg-slate-900"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            rows={3}
            required
          />
        </label>
        <button
          className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-60"
          type="submit"
          disabled={mutation.isPending || question.trim().length === 0}
        >
          {mutation.isPending ? "Consultando…" : "Consultar"}
        </button>
      </form>

      {mutation.error === null ? null : (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {describeError(mutation.error, "No se pudo ejecutar la consulta")}
        </p>
      )}

      {result === null ? null : (
        <ResultView result={result} sql={result.generated_sql} explain={result.explain} />
      )}
    </section>
  );
}
