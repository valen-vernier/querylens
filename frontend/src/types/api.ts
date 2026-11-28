export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: Record<string, unknown> | null;
  };
}

export interface HealthResponse {
  status: string;
}

export interface UserRead {
  id: string;
  email: string;
  is_active: boolean;
  roles: string[];
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface AskRequest {
  question: string;
  limit?: number;
}

export interface AskResponse {
  id: string;
  question: string;
  generated_sql: string;
  limit: number;
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  duration_ms: number;
}
