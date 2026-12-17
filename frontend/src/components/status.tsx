import {
  CircleCheck,
  CircleDashed,
  CircleHelp,
  CircleSlash,
  CircleX,
  Clock,
  Loader2,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";
import { cn } from "cn";
import { EVIDENCE_HELP, EVIDENCE_LABEL, RUN_LABEL, STAGE_LABEL } from "@/lib/format";
import type { Coverage, EvidenceStatus, RunStatus, Stage } from "@/lib/types";

type Tone = "success" | "warning" | "danger" | "neutral" | "info";

const TONE: Record<Tone, string> = {
  success: "bg-success-soft text-success ring-success/25",
  warning: "bg-warning-soft text-warning ring-warning/25",
  danger: "bg-danger-soft text-danger ring-danger/25",
  info: "bg-info-soft text-info ring-info/25",
  neutral: "bg-muted text-muted-foreground ring-border",
};

export function Pill({
  tone,
  icon: Icon,
  children,
  className,
  title,
  spin,
}: {
  tone: Tone;
  icon?: LucideIcon;
  children: React.ReactNode;
  className?: string;
  title?: string;
  spin?: boolean;
}) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium whitespace-nowrap ring-1 ring-inset",
        TONE[tone],
        className,
      )}
    >
      {Icon && <Icon aria-hidden className={cn("size-3.5", spin && "animate-spin")} />}
      {children}
    </span>
  );
}

const EVIDENCE: Record<EvidenceStatus, { tone: Tone; icon: LucideIcon }> = {
  supported: { tone: "success", icon: CircleCheck },
  partial: { tone: "warning", icon: CircleDashed },
  contradicted: { tone: "danger", icon: CircleX },
  not_found: { tone: "neutral", icon: CircleHelp },
};

export function EvidenceBadge({ status, className }: { status: EvidenceStatus; className?: string }) {
  const { tone, icon } = EVIDENCE[status];
  return (
    <Pill tone={tone} icon={icon} className={className} title={EVIDENCE_HELP[status]}>
      {EVIDENCE_LABEL[status]}
    </Pill>
  );
}

const RUN: Record<RunStatus, { tone: Tone; icon: LucideIcon; spin?: boolean }> = {
  queued: { tone: "info", icon: Clock },
  running: { tone: "info", icon: Loader2, spin: true },
  completed: { tone: "success", icon: CircleCheck },
  partial: { tone: "warning", icon: TriangleAlert },
  failed: { tone: "danger", icon: CircleX },
};

export function RunBadge({ status }: { status: RunStatus }) {
  const r = RUN[status] ?? RUN.failed;
  return (
    <Pill tone={r.tone} icon={r.icon} spin={r.spin}>
      {RUN_LABEL[status] ?? status}
    </Pill>
  );
}

export function StageBadge({ stage }: { stage: Stage }) {
  const tone: Tone = stage === "interview" ? "info" : stage === "closed" ? "neutral" : stage === "reviewing" ? "warning" : "neutral";
  return <Pill tone={tone}>{STAGE_LABEL[stage] ?? stage}</Pill>;
}

export function SyntheticBadge() {
  return (
    <Pill tone="neutral" title="Fictional data created for the demo. Not a real person.">
      Synthetic
    </Pill>
  );
}

/** Evidence coverage for must-have criteria. A count, never a score or rank. */
export function CoverageBar({ coverage }: { coverage: Coverage | null }) {
  if (!coverage || !coverage.assessed) {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
        <CircleSlash aria-hidden className="size-3.5" /> Not analysed
      </span>
    );
  }
  const { must_total: t, must_supported: s, must_partial: p, must_missing: m } = coverage;
  const pct = (n: number) => (t ? `${(n / t) * 100}%` : "0%");
  const label = `${s} supported, ${p} partial, ${m} not found or contradicted, of ${t} must-have criteria`;
  return (
    <div className="flex min-w-36 items-center gap-2" title={label}>
      <div className="flex h-2 w-24 overflow-hidden rounded-full bg-muted" role="img" aria-label={label}>
        <span className="bg-success" style={{ width: pct(s) }} />
        <span className="bg-warning/70" style={{ width: pct(p) }} />
      </div>
      <span className="text-xs tabular-nums text-muted-foreground">
        <span className="font-medium text-foreground">{s}</span>
        {p > 0 && <span> +{p} partial</span>} / {t}
      </span>
    </div>
  );
}
