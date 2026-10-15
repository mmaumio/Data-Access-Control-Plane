import type {
  AccessRequest,
  AuditEvent,
  Dataset,
  NewAccessRequest,
  User,
} from "./types";

const TOKEN_KEY = "acp.token";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

let onUnauthorized: () => void = () => {};

export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler;
}

export function getToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

function setToken(token: string | null): void {
  try {
    if (token) sessionStorage.setItem(TOKEN_KEY, token);
    else sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    // Storage can be unavailable (private mode); the session then lasts until reload.
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await fetch(path, { ...init, headers });
  if (res.status === 401 && token) {
    setToken(null);
    onUnauthorized();
  }
  if (!res.ok) {
    let message = res.statusText;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail)) message = body.detail[0]?.msg ?? message;
    } catch {
      // Non-JSON error body: keep the status text.
    }
    throw new ApiError(res.status, message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  async login(email: string, password: string): Promise<User> {
    const res = await request<{ access_token: string; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setToken(res.access_token);
    return res.user;
  },
  logout(): void {
    setToken(null);
  },
  me: () => request<User>("/api/auth/me"),
  datasets: () => request<Dataset[]>("/api/datasets"),
  requests: (scope: "mine" | "review" | "all") =>
    request<AccessRequest[]>(`/api/requests?scope=${scope}`),
  createRequest: (body: NewAccessRequest) =>
    request<AccessRequest>("/api/requests", { method: "POST", body: JSON.stringify(body) }),
  decide: (id: number, decision: "approve" | "deny", note: string) =>
    request<AccessRequest>(`/api/requests/${id}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision, note }),
    }),
  audit: (limit = 200) => request<AuditEvent[]>(`/api/audit?limit=${limit}`),
};
