export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

let accessToken: string | null = null;
let refreshInFlight: Promise<boolean> | null = null;

export class ApiError extends Error {
  status: number;
  code: string;
  errors?: unknown;

  constructor(message: string, status: number, code = "error", errors?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.errors = errors;
  }
}

export function getAccessToken() {
  return accessToken;
}

export function setAccessToken(token: string | null) {
  accessToken = token;
}

function notifyUnauthorized() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("s360:unauthorized"));
  }
}

async function parseError(response: Response): Promise<ApiError> {
  const fallback = `Request failed with status ${response.status}`;
  try {
    const data = await response.json();
    const detail =
      typeof data?.detail === "string" ? data.detail : data?.message ?? fallback;
    return new ApiError(detail, response.status, data?.code ?? "error", data?.errors);
  } catch {
    return new ApiError(fallback, response.status);
  }
}

async function rawFetch(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }
  return fetch(`${API_BASE}${path.startsWith("/") ? path : `/${path}`}`, {
    ...init,
    headers,
    credentials: "include",
    cache: "no-store",
  });
}

export async function refreshSession(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const response = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        cache: "no-store",
      });
      if (!response.ok) {
        accessToken = null;
        return false;
      }
      const data = (await response.json()) as { access_token: string };
      accessToken = data.access_token;
      return true;
    } catch {
      accessToken = null;
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
  allowRefresh = true,
): Promise<T> {
  let response = await rawFetch(path, init);
  const isAuthRoute = path.startsWith("/auth/");
  if (response.status === 401 && allowRefresh && !isAuthRoute) {
    const refreshed = await refreshSession();
    if (refreshed) {
      response = await rawFetch(path, init);
    }
  }
  if (response.status === 401 && !isAuthRoute) {
    accessToken = null;
    notifyUnauthorized();
  }
  if (!response.ok) {
    throw await parseError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    return (await response.json()) as T;
  }
  return (await response.text()) as T;
}

export async function apiDownload(
  path: string,
): Promise<{ blob: Blob; filename: string }> {
  let response = await rawFetch(path);
  if (response.status === 401) {
    const refreshed = await refreshSession();
    if (refreshed) response = await rawFetch(path);
  }
  if (!response.ok) {
    throw await parseError(response);
  }
  const disposition = response.headers.get("content-disposition") ?? "";
  const match = /filename=\"?([^\";]+)\"?/i.exec(disposition);
  return {
    blob: await response.blob(),
    filename: match?.[1] ?? "download",
  };
}

export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
