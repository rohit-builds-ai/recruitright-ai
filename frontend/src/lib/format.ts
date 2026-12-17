import type { EvidenceStatus, RunStatus, Stage } from "./types";

const dateFmt = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
const dateTimeFmt = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

// The API returns naive UTC ISO strings from SQLite; treat a missing offset as UTC.
function parse(iso: string): Date {
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);
}

export const formatDate = (iso: string) => dateFmt.format(parse(iso));
export const formatDateTime = (iso: string) => dateTimeFmt.format(parse(iso));

export function timeAgo(iso: string): string {
  const s = Math.round((Date.now() - parse(iso).getTime()) / 1000);
  if (s < 45) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  const d = Math.round(h / 24);
  if (d < 30) return `${d} d ago`;
  return formatDate(iso);
}

export function durationMs(ms: number): string {
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(1)} s`;
}

export const EVIDENCE_LABEL: Record<EvidenceStatus, string> = {
  supported: "Supported",
  partial: "Partial",
  contradicted: "Contradicted",
  not_found: "Not found",
};

export const EVIDENCE_HELP: Record<EvidenceStatus, string> = {
  supported: "The resume contains direct evidence for this requirement.",
  partial: "Some evidence, but weaker than the requirement (fewer years, listed only, or learning).",
  contradicted: "The resume says something that conflicts with this requirement.",
  not_found: "No evidence found in the resume. This is not proof the candidate lacks it.",
};

export const STAGE_LABEL: Record<Stage, string> = {
  new: "New",
  reviewing: "Reviewing",
  interview: "Interview",
  closed: "Closed",
};

export const RUN_LABEL: Record<RunStatus, string> = {
  queued: "Queued",
  running: "Running",
  completed: "Completed",
  partial: "Partial",
  failed: "Failed",
};

export const NODE_LABEL: Record<string, string> = {
  ensure_criteria: "Check role criteria",
  parse_resume: "Parse resume",
  match_candidate: "Match evidence",
  generate_questions: "Interview questions",
  draft_email: "Draft follow-up email",
  finalize: "Finalize",
};

export const ACTION_LABEL: Record<string, string> = {
  "role.created": "Role created",
  "role.updated": "Role updated",
  "role.deleted": "Role deleted",
  "criteria.extracted": "Criteria extracted",
  "criteria.extraction_failed": "Criteria extraction failed",
  "criterion.added": "Criterion added",
  "criterion.edited": "Criterion edited",
  "criterion.deleted": "Criterion deleted",
  "resume.uploaded": "Resume uploaded",
  "resume.rejected": "Resume rejected",
  "candidate.deleted": "Candidate deleted",
  "candidate.stage_changed": "Stage changed",
  "candidate.email_updated": "Email updated",
  "run.started": "Analysis started",
  "run.batch_started": "Batch analysis started",
  "run.completed": "Analysis completed",
  "run.partial": "Analysis partially completed",
  "run.failed": "Analysis failed",
  "question.added": "Question added",
  "question.edited": "Question edited",
  "question.deleted": "Question deleted",
  "draft.edited": "Draft edited",
  "draft.approved": "Draft approved",
  "draft.approval_revoked": "Approval revoked",
  "draft.discarded": "Draft discarded",
  "email.sent_mock": "Email sent (mock)",
  "demo.seeded": "Demo data loaded",
  "maintenance.purged": "Expired data purged",
};

export const actionLabel = (a: string) => ACTION_LABEL[a] ?? a;

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}
