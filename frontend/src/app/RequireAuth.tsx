import { useAuth } from "@/shared/hooks/useAuth";
import type { UserRole } from "@/types/api";
import type { ReactElement, ReactNode } from "react";
import { Navigate } from "react-router";

interface RequireAuthProps {
  children: ReactNode;
  roles?: readonly UserRole[];
}

export function RequireAuth({ children, roles }: RequireAuthProps): ReactElement {
  const { isAuthenticated, isLoading, hasRole } = useAuth();

  if (isLoading) {
    return <p>Cargando sesión…</p>;
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  if (roles !== undefined && !roles.some((role) => hasRole(role))) {
    return <Navigate to="/ask" replace />;
  }
  return <>{children}</>;
}
