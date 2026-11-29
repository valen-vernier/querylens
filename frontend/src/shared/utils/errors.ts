import { ApiError } from "@/shared/api/client";

export function describeError(
  error: unknown,
  fallback = "No se pudo completar la operación",
): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return fallback;
}

export function firstError(...errors: unknown[]): string | null {
  for (const error of errors) {
    if (error !== null && error !== undefined) {
      return describeError(error);
    }
  }
  return null;
}
