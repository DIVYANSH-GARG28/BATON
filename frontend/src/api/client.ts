const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getStoredAuth(): {
  accessToken: string | null;
  refreshToken: string | null;
  organizationId: string | null;
} {
  return {
    accessToken: localStorage.getItem("baton_access_token"),
    refreshToken: localStorage.getItem("baton_refresh_token"),
    organizationId: localStorage.getItem("baton_org_id"),
  };
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  includeOrg = true
): Promise<T> {
  const { accessToken, organizationId } = getStoredAuth();
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }
  if (includeOrg && organizationId) {
    headers.set("X-Organization-Id", organizationId);
  }

  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    credentials: "include",
    headers,
  });

  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const data = await resp.json();
      if (data?.detail) detail = String(data.detail);
    } catch {
      // ignore non-JSON error
    }
    throw new ApiError(resp.status, detail);
  }

  if (resp.status === 204) {
    return undefined as T;
  }
  return (await resp.json()) as T;
}
