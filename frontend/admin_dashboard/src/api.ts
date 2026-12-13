import type {
  AdminUser,
  AdminAnalytics,
  AIJobStatus,
  AIResult,
  DashboardSummary,
  Evidence,
  OCRJobStatus,
  OCRResult,
  Report,
  ReportList,
  RuleEvaluation,
  StatusUpdateResponse,
} from "./types";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

let accessToken: string | null = null;
const AUTH_EXPIRED_EVENT = "rto:auth-expired";
const aiStatusRequests = new Map<number, Promise<AIJobStatus>>();
const ocrStatusRequests = new Map<number, Promise<OCRJobStatus>>();

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

async function requestResponse(
  path: string,
  init: RequestInit = {},
  authenticated = true,
): Promise<Response> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 15_000);
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (authenticated && accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers,
      signal: controller.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError("The server request timed out. Please try again.", 0);
    }
    throw new ApiError(
      "Could not connect to the server. Check the API URL and server status.",
      0,
    );
  } finally {
    window.clearTimeout(timeout);
  }

  if (response.status === 401 && authenticated) {
    accessToken = null;
    window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
  }
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const body: unknown = await response.json();
      if (typeof body === "object" && body !== null && "detail" in body) {
        const detail: unknown = body.detail;
        if (typeof detail === "string") {
          message = detail;
        } else if (Array.isArray(detail)) {
          const validationMessages = detail.flatMap((item: unknown) => {
            if (typeof item !== "object" || item === null || !("message" in item)) return [];
            return typeof item.message === "string" ? [item.message] : [];
          });
          if (validationMessages.length > 0) message = validationMessages.join(" ");
          else if (detail.length > 0) message = JSON.stringify(detail);
        }
      }
    } catch {
      // Keep the HTTP status message when the server did not return JSON.
    }
    throw new ApiError(message, response.status);
  }
  return response;
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  authenticated = true,
): Promise<T> {
  const response = await requestResponse(path, init, authenticated);
  return (await response.json()) as T;
}

function requestJobStatus<T>(
  requests: Map<number, Promise<T>>,
  reportId: number,
  path: string,
): Promise<T> {
  const pending = requests.get(reportId);
  if (pending) return pending;
  const requestPromise = request<T>(path).finally(() => {
    requests.delete(reportId);
  });
  requests.set(reportId, requestPromise);
  return requestPromise;
}

export async function signIn(identifier: string, password: string): Promise<AdminUser> {
  const tokenResponse = await request<{ access_token: string; token_type: string }>(
    "/api/auth/login",
    {
      method: "POST",
      body: JSON.stringify({ identifier, password }),
    },
    false,
  );
  if (tokenResponse.token_type.toLowerCase() !== "bearer") {
    throw new ApiError("The server returned an unsupported sign-in token.", 500);
  }
  accessToken = tokenResponse.access_token;
  try {
    const user = await getCurrentUser();
    if (!["ADMIN", "RTO"].includes(user.role) || !user.is_active) {
      accessToken = null;
      throw new ApiError("This account is not authorized for the RTO Admin Portal.", 403);
    }
    return user;
  } catch (error) {
    accessToken = null;
    throw error;
  }
}

export async function getCurrentUser(): Promise<AdminUser> {
  return request<AdminUser>("/api/auth/me");
}

export function getDashboardSummary(): Promise<DashboardSummary> {
  return request<DashboardSummary>("/api/admin/dashboard/summary");
}

export function getAdminAnalytics(): Promise<AdminAnalytics> {
  return request<AdminAnalytics>("/api/admin/analytics");
}

export function getReports(params: {
  status?: string;
  violationType?: string;
  page?: number;
  pageSize?: number;
} = {}): Promise<ReportList> {
  const query = new URLSearchParams();
  if (params.status) query.set("status", params.status);
  if (params.violationType) query.set("violation_type", params.violationType);
  query.set("page", String(params.page ?? 1));
  query.set("page_size", String(params.pageSize ?? 20));
  return request<ReportList>(`/api/admin/reports?${query.toString()}`);
}

export function getReport(reportId: number): Promise<Report> {
  return request<Report>(`/api/violations/${reportId}`);
}

export function getReportEvidence(reportId: number): Promise<Evidence[]> {
  return request<Evidence[]>(`/api/evidence/reports/${reportId}`);
}

export async function getEvidenceFile(evidenceId: number): Promise<Blob> {
  const response = await requestResponse(`/api/evidence/${evidenceId}`);
  return response.blob();
}

export function getAIResults(reportId: number): Promise<AIResult[]> {
  return request<AIResult[]>(`/api/processing/reports/${reportId}/ai-results`);
}

export function getAIJobStatus(reportId: number): Promise<AIJobStatus> {
  return requestJobStatus(
    aiStatusRequests,
    reportId,
    `/api/processing/reports/${reportId}/ai-status`,
  );
}

export function getOCRResults(reportId: number): Promise<OCRResult[]> {
  return request<OCRResult[]>(`/api/processing/reports/${reportId}/ocr-results`);
}

export function getOCRJobStatus(reportId: number): Promise<OCRJobStatus> {
  return requestJobStatus(
    ocrStatusRequests,
    reportId,
    `/api/processing/reports/${reportId}/ocr-status`,
  );
}

export function getRuleResults(reportId: number): Promise<RuleEvaluation[]> {
  return request<RuleEvaluation[]>(`/api/processing/reports/${reportId}/rule-results`);
}

export function updateReportStatus(
  reportId: number,
  status: string,
  remarks: string,
): Promise<StatusUpdateResponse> {
  return request<StatusUpdateResponse>(`/api/admin/reports/${reportId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status, remarks: remarks || null }),
  });
}

export function onAuthenticationExpired(listener: () => void): () => void {
  window.addEventListener(AUTH_EXPIRED_EVENT, listener);
  return () => window.removeEventListener(AUTH_EXPIRED_EVENT, listener);
}
