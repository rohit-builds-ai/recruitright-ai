// Typed mirror of backend/app/schemas.py. Keep in sync when the API contract changes.

export type Stage = "new" | "reviewing" | "interview" | "closed";
export type EvidenceStatus = "supported" | "partial" | "contradicted" | "not_found";
export type Confidence = "high" | "medium" | "low";
export type CriterionKind = "must" | "nice";
export type CriterionCategory = "skill" | "experience" | "education" | "certification" | "other";
export type RunStatus = "queued" | "running" | "completed" | "partial" | "failed";
export type DraftStatus = "draft" | "approved" | "sent" | "discarded";
export type QuestionKind = "technical" | "behavioral" | "gap" | "project";

export interface Criterion {
  id: string;
  text: string;
  kind: CriterionKind;
  category: CriterionCategory;
  keywords: string[];
  match_mode: "all" | "any";
  min_years: number | null;
  ambiguity_note: string | null;
  source: string;
  position: number;
}

export interface CriterionIn {
  text: string;
  kind?: CriterionKind;
  category?: CriterionCategory;
  keywords?: string[];
  match_mode?: "all" | "any";
  min_years?: number | null;
}

export interface CriterionPatch extends Partial<CriterionIn> {
  clear_min_years?: boolean;
}

export interface RoleSummary {
  id: string;
  title: string;
  status: "open" | "closed";
  is_synthetic: boolean;
  created_at: string;
  candidate_count: number;
  must_count: number;
  nice_count: number;
}

export interface RoleDetail extends RoleSummary {
  description: string;
  criteria: Criterion[];
  criteria_extracted_by: string | null;
}

export interface Coverage {
  must_total: number;
  must_supported: number;
  must_partial: number;
  must_missing: number;
  nice_total: number;
  nice_supported: number;
  assessed: boolean;
}

export interface DocumentInfo {
  id: string;
  original_filename: string;
  file_type: string;
  size_bytes: number;
  page_count: number | null;
  parse_status: string;
  parse_error: string | null;
  created_at: string;
}

export interface CandidateSummary {
  id: string;
  role_id: string;
  display_name: string | null;
  stage: Stage;
  is_synthetic: boolean;
  created_at: string;
  parse_status: string | null;
  coverage: Coverage | null;
  last_run_status: RunStatus | null;
}

export interface SourceSpan {
  quote: string;
  start: number;
  end: number;
  section: string | null;
}

export interface Evidence {
  id: string;
  criterion_id: string;
  status: EvidenceStatus;
  confidence: Confidence;
  explanation: string;
  evidence: SourceSpan[];
  dropped_claims: number;
  provider: string;
  run_id: string | null;
  created_at: string;
}

export interface Question {
  id: string;
  criterion_id: string | null;
  kind: QuestionKind;
  text: string;
  rationale: string;
  source: string;
  position: number;
}

export interface Draft {
  id: string;
  candidate_id: string;
  to_address: string | null;
  subject: string;
  body: string;
  status: DraftStatus;
  content_hash: string;
  approved_by: string | null;
  approved_at: string | null;
  sent_at: string | null;
  send_receipt: string | null;
  provider: string;
  created_at: string;
  updated_at: string;
}

export interface RunEvent {
  seq: number;
  node: string;
  tool: string | null;
  status: string;
  attempt: number;
  duration_ms: number;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  error: string | null;
  created_at: string;
}

export interface Run {
  id: string;
  candidate_id: string;
  role_id: string;
  status: RunStatus;
  provider: string;
  steps: number;
  max_steps: number;
  summary: Record<string, unknown> | null;
  error: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface RunDetail extends Run {
  events: RunEvent[];
}

export interface ProfileItemSource {
  source?: SourceSpan | null;
}

export interface CandidateProfile {
  display_name: string | null;
  email: string | null;
  summary: string | null;
  skills: ({ name: string } & ProfileItemSource)[];
  experience: ({
    title: string | null;
    organization: string | null;
    start: string | null;
    end: string | null;
    years: number | null;
  } & ProfileItemSource)[];
  education: ({ degree: string | null; field: string | null; institution: string | null } & ProfileItemSource)[];
  projects: ({ text: string } & ProfileItemSource)[];
  certifications: ({ text: string } & ProfileItemSource)[];
  total_years_experience: number | null;
  warnings: string[];
}

export interface CandidateDetail extends CandidateSummary {
  email: string | null;
  profile: CandidateProfile | null;
  document: DocumentInfo | null;
  evidence: Evidence[];
  questions: Question[];
  drafts: Draft[];
  runs: Run[];
  role_title: string;
}

export interface UploadResult {
  filename: string;
  ok: boolean;
  candidate_id: string | null;
  error_code: string | null;
  message: string | null;
  warnings: string[];
}

export interface AuditEvent {
  id: string;
  actor: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface ProviderStatus {
  provider: "demo" | "anthropic" | "openrouter" | "groq";
  model: string;
  is_demo: boolean;
  credentials: string;
}

export interface Dashboard {
  open_roles: number;
  candidates: number;
  awaiting_review: number;
  pending_approvals: number;
  runs_last_7_days: number;
  failed_runs_last_7_days: number;
  stage_counts: Record<Stage, number>;
  recent_runs: Run[];
  recent_activity: AuditEvent[];
  provider: ProviderStatus;
}

export interface SystemStatus {
  app_env: string;
  provider: ProviderStatus;
  email_provider: string;
  database: string;
  auth_required: boolean;
  limits: {
    max_resume_mb: number;
    max_resume_pages: number;
    agent_max_steps: number;
    tool_timeout_seconds: number;
    tool_max_retries: number;
  };
  retention_days: number;
  prompt_version: string;
  version: string;
}
