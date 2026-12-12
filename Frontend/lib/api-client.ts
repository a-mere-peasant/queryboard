import type { ApiErrorEnvelope, Page, ReadyResponse } from "@/types/api";

export const API_PREFIX = "/backend";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly requestId: string | null;
  readonly details: { field: string; message: string }[] | null;

  constructor(
    message: string,
    options: {
      code?: string;
      status?: number;
      requestId?: string | null;
      details?: { field: string; message: string }[] | null;
    } = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.code = options.code ?? "request_failed";
    this.status = options.status ?? 0;
    this.requestId = options.requestId ?? null;
    this.details = options.details ?? null;
  }
}

type RequestOptions = RequestInit & { json?: unknown };

async function parseError(response: Response): Promise<ApiError> {
  try {
    const payload = (await response.json()) as ApiErrorEnvelope;
    return new ApiError(payload.error.message, {
      code: payload.error.code,
      status: response.status,
      requestId: payload.request_id,
      details: payload.error.details,
    });
  } catch {
    return new ApiError(`Request failed with status ${response.status}`, {
      status: response.status,
    });
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { json, headers, ...init } = options;
  const requestHeaders = new Headers(headers);

  if (json !== undefined) {
    requestHeaders.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_PREFIX}${path}`, {
    ...init,
    headers: requestHeaders,
    body: json !== undefined ? JSON.stringify(json) : init.body,
  });

  if (!response.ok) {
    throw await parseError(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function apiPage<T>(
  path: string,
  params: Record<string, string | number | undefined> = {},
): Promise<Page<T>> {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  });
  const query = search.size > 0 ? `?${search.toString()}` : "";
  return apiRequest<Page<T>>(`${path}${query}`);
}

export function documentFileUrl(documentId: string): string {
  return `${API_PREFIX}/v1/documents/${documentId}/file`;
}

export async function getReadiness(): Promise<{
  ok: boolean;
  data: ReadyResponse | null;
}> {
  try {
    const response = await fetch(`${API_PREFIX}/ready`, { cache: "no-store" });
    const data = (await response.json()) as ReadyResponse;
    return { ok: response.ok, data };
  } catch {
    return { ok: false, data: null };
  }
}
