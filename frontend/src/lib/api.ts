// Typed API client. Requests go to same-origin /api/*, which Next.js rewrites to the FastAPI backend.
import type {
  AuditEvent,
  CandidateDetail,
  CandidateSummary,
  Criterion,
  CriterionIn,
  CriterionPatch,
  Dashboard,
  Draft,
  DraftStatus,
  EvidenceStatus,
  Question,
  QuestionKind,
  RoleDetail,
  RoleSummary,
  Run,
  RunDetail,
  Stage,
  SystemStatus,
  UploadResult,
} from "./types";

const TOKEN_KEY = "recruitright.apiToken";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public fields?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null) {
  if (token) window.sessionStorage.setItem(TOKEN_KEY, token);
  else window.sessionStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init: RequestInit = {}, timeoutMs = 30_000): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { ...init, headers, signal: controller.signal });
  } catch (err) {
    const aborted = err instanceof DOMException && err.name === "AbortError";
    throw new ApiError(0, aborted ? "timeout" : "network", aborted
      ? "The server took too long to respond."
      : "Cannot reach the RecruitRight API. Is the backend running on port 8000?");
  } finally {
    clearTimeout(timer);
  }
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const err = body?.error;
    throw new ApiError(
      res.status,
      err?.code ?? `http_${res.status}`,
      err?.message ?? `Request failed (${res.status})`,
      err?.fields,
    );
  }
  return body as T;
}

const json = (method: string, data?: unknown): RequestInit => ({
  method,
  body: data === undefined ? undefined : JSON.stringify(data),
});

function qs(params: Record<string, string | undefined | null>) {
  const entries = Object.entries(params).filter(([, v]) => v) as [string, string][];
  return entries.length ? `?${new URLSearchParams(entries)}` : "";
}

export const api = {
  // system
  status: () => request<SystemStatus>("/system/status"),
  dashboard: () => request<Dashboard>("/dashboard"),
  activity: (action?: string) => request<AuditEvent[]>(`/activity${qs({ action, limit: "200" })}`),
  seedDemo: () => request<Record<string, unknown>>("/demo/seed", json("POST"), 120_000),
  purgeExpired: () => request<{ deleted_candidates: number }>("/maintenance/purge-expired", json("POST")),

  // roles & criteria
  roles: () => request<RoleSummary[]>("/roles"),
  role: (id: string) => request<RoleDetail>(`/roles/${id}`),
  createRole: (data: { title: string; description: string; extract_criteria?: boolean }) =>
    request<RoleDetail>("/roles", json("POST", data), 120_000),
  updateRole: (id: string, data: { title?: string; description?: string; status?: "open" | "closed" }) =>
    request<RoleDetail>(`/roles/${id}`, json("PATCH", data)),
  deleteRole: (id: string) => request<void>(`/roles/${id}`, json("DELETE")),
  extractCriteria: (id: string, replace = false) =>
    request<RoleDetail>(`/roles/${id}/extract-criteria${qs({ replace: replace ? "true" : undefined })}`, json("POST"), 120_000),
  addCriterion: (roleId: string, data: CriterionIn) => request<Criterion>(`/roles/${roleId}/criteria`, json("POST", data)),
  updateCriterion: (id: string, data: CriterionPatch) => request<Criterion>(`/criteria/${id}`, json("PATCH", data)),
  deleteCriterion: (id: string) => request<void>(`/criteria/${id}`, json("DELETE")),

  // candidates
  candidates: (roleId: string, f: { stage?: Stage; criterion_id?: string; evidence_status?: EvidenceStatus } = {}) =>
    request<CandidateSummary[]>(`/roles/${roleId}/candidates${qs(f)}`),
  upload: (roleId: string, files: File[]) => {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    return request<{ results: UploadResult[] }>(`/roles/${roleId}/candidates`, { method: "POST", body: form }, 120_000);
  },
  candidate: (id: string) => request<CandidateDetail>(`/candidates/${id}`),
  resumeText: (id: string) => request<{ text: string }>(`/candidates/${id}/resume-text`),
  updateCandidate: (id: string, data: { stage?: Stage; email?: string }) =>
    request<CandidateSummary>(`/candidates/${id}`, json("PATCH", data)),
  deleteCandidate: (id: string) => request<void>(`/candidates/${id}`, json("DELETE")),

  // runs
  analyzeCandidate: (id: string) => request<Run>(`/candidates/${id}/runs`, json("POST")),
  analyzeRole: (roleId: string) => request<Run[]>(`/roles/${roleId}/runs`, json("POST")),
  run: (id: string) => request<RunDetail>(`/runs/${id}`),
  runs: () => request<Run[]>("/runs"),

  // questions
  addQuestion: (candidateId: string, data: { text: string; kind: QuestionKind; criterion_id?: string | null }) =>
    request<Question>(`/candidates/${candidateId}/questions`, json("POST", data)),
  updateQuestion: (id: string, data: { text?: string; kind?: QuestionKind }) =>
    request<Question>(`/questions/${id}`, json("PATCH", data)),
  deleteQuestion: (id: string) => request<void>(`/questions/${id}`, json("DELETE")),

  // drafts & approvals
  drafts: (status?: DraftStatus) => request<Draft[]>(`/drafts${qs({ status })}`),
  updateDraft: (id: string, data: { subject: string; body: string }) =>
    request<Draft>(`/drafts/${id}`, json("PATCH", data)),
  approveDraft: (id: string, expected_hash: string) =>
    request<Draft>(`/drafts/${id}/approve`, json("POST", { expected_hash })),
  revokeDraft: (id: string) => request<Draft>(`/drafts/${id}/revoke`, json("POST")),
  discardDraft: (id: string) => request<Draft>(`/drafts/${id}/discard`, json("POST")),
  sendDraft: (id: string) => request<Draft>(`/drafts/${id}/send`, json("POST")),
};

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return "Something went wrong.";
}
