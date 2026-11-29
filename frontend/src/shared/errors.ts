import { ApiError } from "@/shared/api";

export function describeError(
  error: unknown,
  fallback = "No se pudo completar la operación",
): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return fallback;
}
