import { FALLBACK_RESOURCES } from "../config/constants";
import type { ErrorResponse } from "../types/api";

export class AuraApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly isNetworkError: boolean;

  constructor(
    status: number,
    code: string,
    message: string,
    isNetworkError = false,
  ) {
    super(message);
    this.name = "AuraApiError";
    this.status = status;
    this.code = code;
    this.isNetworkError = isNetworkError;
  }
}

export function isDevMockEnabled(): boolean {
  if (!import.meta.env.DEV) {
    return false;
  }
  const definedMock =
    typeof __AURA_DEV_MOCK_MODE__ !== "undefined" && __AURA_DEV_MOCK_MODE__;
  return definedMock || import.meta.env.VITE_USE_MOCK_API === "true";
}

function resolveUrl(path: string): string {
  const base = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
  if (!base) {
    return path;
  }
  return `${base}${path.startsWith("/") ? path : `/${path}`}`;
}

export interface RequestOptions {
  method?: string;
  token?: string | null;
  body?: BodyInit | null;
  json?: unknown;
  responseType?: "json" | "text" | "blob";
  onUnauthorized?: () => void;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const {
    method = "GET",
    token = null,
    body = null,
    json,
    responseType = "json",
    onUnauthorized,
  } = options;

  const headers = new Headers();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let finalBody: BodyInit | null = body;
  if (json !== undefined) {
    headers.set("Content-Type", "application/json");
    finalBody = JSON.stringify(json);
  }

  if (isDevMockEnabled()) {
    const { handleDevMockRequest } = await import("./devMockTransport");
    const mockResult = await handleDevMockRequest<T>({
      path,
      method,
      token,
      body: finalBody,
      responseType,
    });
    if (mockResult.status === 401 && onUnauthorized) {
      onUnauthorized();
    }
    if (mockResult.status >= 400) {
      const errPayload = mockResult.error || {
        error: { code: "http_error", message: "Mock request failed" },
      };
      throw new AuraApiError(
        mockResult.status,
        errPayload.error.code,
        errPayload.error.message,
      );
    }
    return mockResult.data as T;
  }

  let response: Response;
  try {
    response = await fetch(resolveUrl(path), {
      method,
      headers,
      body: finalBody,
    });
  } catch {
    throw new AuraApiError(
      0,
      "network_unreachable",
      "Cannot reach the AURA backend service. Check that the API server is running.",
      true,
    );
  }

  if (response.status === 401 && onUnauthorized) {
    onUnauthorized();
  }

  if (!response.ok) {
    let code = response.status === 401 ? "unauthorized" : "http_error";
    let message = `Request failed with status ${response.status}`;
    try {
      const parsed = (await response.json()) as Partial<ErrorResponse>;
      if (parsed.error?.code) {
        code = parsed.error.code;
      }
      if (parsed.error?.message) {
        message = parsed.error.message;
      }
    } catch {
      // Non-JSON error body
    }
    throw new AuraApiError(response.status, code, message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  if (responseType === "text") {
    return (await response.text()) as T;
  }
  if (responseType === "blob") {
    return (await response.blob()) as T;
  }
  return (await response.json()) as T;
}

export function getFallbackResourcesForRegion(region: string | null | undefined) {
  const key = (region || "GLOBAL").trim().toUpperCase();
  return FALLBACK_RESOURCES[key] || FALLBACK_RESOURCES.GLOBAL;
}
