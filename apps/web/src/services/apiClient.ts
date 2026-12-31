const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "";

type ApiErrorBody = {
  detail?: string;
};

async function fetchJson(path: string): Promise<unknown> {
  const response = await fetch(`${API_BASE_URL}${path}`);
  const body = (await response.json().catch(() => ({}))) as ApiErrorBody;

  if (!response.ok) {
    throw new Error(body.detail ?? "Something went wrong. Please try again.");
  }

  return body;
}

// Share overlapping GETs in this browser session (including React remounts).
// Completed responses and failures are never retained; Refresh remains a new GET.
const pending = new Map<string, Promise<unknown>>();

export function getJson<T>(path: string): Promise<T> {
  const existing = pending.get(path);
  if (existing) return existing as Promise<T>;
  const request = fetchJson(path).finally(() => pending.delete(path));
  pending.set(path, request);
  return request as Promise<T>;
}
