import type {
  AuthStartRequest,
  AuthStartResponse,
  CheckinResponse,
  ConsentsPayload,
  HealthResponse,
  HistoryResponse,
  InsightsResponse,
  InterventionCompleteRequest,
  InterventionCompleteResponse,
  InterventionCreateRequest,
  InterventionCreateResponse,
  RecommendationsResponse,
  SettingsUpdateRequest,
  SettingsUpdateResponse,
} from "../types/api";
import { apiRequest } from "./client";

export function fetchHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health");
}

export function startAuth(payload: AuthStartRequest): Promise<AuthStartResponse> {
  return apiRequest<AuthStartResponse>("/v1/auth/start", {
    method: "POST",
    json: payload,
  });
}

export function updateConsents(
  token: string,
  payload: ConsentsPayload,
  onUnauthorized?: () => void,
): Promise<ConsentsPayload> {
  return apiRequest<ConsentsPayload>("/v1/me/consents", {
    method: "PUT",
    token,
    json: payload,
    onUnauthorized,
  });
}

export function updateSettings(
  token: string,
  payload: SettingsUpdateRequest,
  onUnauthorized?: () => void,
): Promise<SettingsUpdateResponse> {
  return apiRequest<SettingsUpdateResponse>("/v1/me/settings", {
    method: "PUT",
    token,
    json: payload,
    onUnauthorized,
  });
}

export function deleteAccount(
  token: string,
  onUnauthorized?: () => void,
): Promise<void> {
  return apiRequest<void>("/v1/me", {
    method: "DELETE",
    token,
    onUnauthorized,
  });
}

export function submitCheckin(
  token: string,
  formData: FormData,
  onUnauthorized?: () => void,
): Promise<CheckinResponse> {
  return apiRequest<CheckinResponse>("/v1/checkin", {
    method: "POST",
    token,
    body: formData,
    onUnauthorized,
  });
}

export function fetchRecommendations(
  token: string,
  eventId: string,
  n = 5,
  onUnauthorized?: () => void,
): Promise<RecommendationsResponse> {
  const params = new URLSearchParams({ event_id: eventId, n: String(n) });
  return apiRequest<RecommendationsResponse>(
    `/v1/recommendations?${params.toString()}`,
    { token, onUnauthorized },
  );
}

export function createIntervention(
  token: string,
  payload: InterventionCreateRequest,
  onUnauthorized?: () => void,
): Promise<InterventionCreateResponse> {
  return apiRequest<InterventionCreateResponse>("/v1/interventions", {
    method: "POST",
    token,
    json: payload,
    onUnauthorized,
  });
}

export function completeIntervention(
  token: string,
  interventionId: string,
  payload: InterventionCompleteRequest,
  onUnauthorized?: () => void,
): Promise<InterventionCompleteResponse> {
  return apiRequest<InterventionCompleteResponse>(
    `/v1/interventions/${encodeURIComponent(interventionId)}/complete`,
    {
      method: "POST",
      token,
      json: payload,
      onUnauthorized,
    },
  );
}

export function fetchAudioBlob(
  audioUrl: string,
  token: string | null,
  onUnauthorized?: () => void,
): Promise<Blob> {
  return apiRequest<Blob>(audioUrl, {
    method: "GET",
    token,
    responseType: "blob",
    onUnauthorized,
  });
}

export function fetchHistory(
  token: string,
  params?: { from?: string; to?: string; limit?: number },
  onUnauthorized?: () => void,
): Promise<HistoryResponse> {
  const query = new URLSearchParams();
  if (params?.from) query.set("from", params.from);
  if (params?.to) query.set("to", params.to);
  if (params?.limit !== undefined) query.set("limit", String(params.limit));
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return apiRequest<HistoryResponse>(`/v1/history${suffix}`, {
    token,
    onUnauthorized,
  });
}

export function fetchInsights(
  token: string,
  onUnauthorized?: () => void,
): Promise<InsightsResponse> {
  return apiRequest<InsightsResponse>("/v1/insights", {
    token,
    onUnauthorized,
  });
}

export function exportResearchCsv(
  token: string,
  onUnauthorized?: () => void,
): Promise<string> {
  return apiRequest<string>("/v1/export", {
    token,
    responseType: "text",
    onUnauthorized,
  });
}
