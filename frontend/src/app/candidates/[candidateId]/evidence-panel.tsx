"use client";

import { ListChecks, Quote } from "lucide-react";
import { EmptyState } from "@/components/states";
import { EvidenceBadge, Pill } from "@/components/status";
import { EVIDENCE_HELP } from "@/lib/format";
import type { Criterion, Evidence, SourceSpan } from "@/lib/types";

function QuoteButton({ span, onSelect, active }: { span: SourceSpan; onSelect: (s: SourceSpan) => void; active: boolean }) {
  return (
    <button
      type="button"
      onClick={() => onSelect(span)}
      aria-pressed={active}
      className="group flex w-full items-start gap-2 rounded-md border bg-background px-2.5 py-1.5 text-left text-[13px] transition-colors hover:border-primary/40 hover:bg-info-soft aria-pressed:border-primary aria-pressed:bg-info-soft"
    >
      <Quote aria-hidden className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" />
      <span className="min-w-0 flex-1">
        <span className="line-clamp-3">“{span.quote}”</span>
        <span className="mt-0.5 block text-xs text-muted-foreground">
          {span.section ? `${span.section} · ` : ""}Show in resume
        </span>
      </span>
    </button>
  );
}

function CriterionCard({
  criterion,
  evidence,
  activeSpan,
  onSelect,
}: {
  criterion: Criterion;
  evidence: Evidence | undefined;
  activeSpan: SourceSpan | null;
  onSelect: (s: SourceSpan) => void;
}) {
  return (
    <li className="rounded-xl border bg-card p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-sm font-medium">{criterion.text}</p>
          <p className="mt-0.5 text-xs text-muted-foreground">
            {criterion.kind === "must" ? "Must-have" : "Nice-to-have"} · {criterion.category}
            {criterion.min_years != null ? ` · ${criterion.min_years}+ years` : ""}
          </p>
        </div>
        {evidence ? (
          <div className="flex items-center gap-1.5">
            <EvidenceBadge status={evidence.status} />
            <Pill tone="neutral" title="How strongly the cited text supports the status">
              {evidence.confidence} confidence
            </Pill>
          </div>
        ) : (
          <Pill tone="neutral">Not assessed</Pill>
        )}
      </div>
      {evidence && (
        <div className="mt-3 space-y-2">
          <p className="text-sm text-foreground/90">{evidence.explanation}</p>
          {evidence.status === "not_found" && (
            <p className="text-xs text-muted-foreground">{EVIDENCE_HELP.not_found}</p>
          )}
          {evidence.evidence.length > 0 && (
            <ul className="space-y-1.5">
              {evidence.evidence.map((s) => (
                <li key={`${s.start}-${s.end}`}>
                  <QuoteButton span={s} onSelect={onSelect} active={activeSpan?.start === s.start && activeSpan?.end === s.end} />
                </li>
              ))}
            </ul>
          )}
          {evidence.dropped_claims > 0 && (
            <p className="text-xs text-warning">
              {evidence.dropped_claims} quote(s) proposed by the model were discarded because they do not appear verbatim in the
              resume.
            </p>
          )}
        </div>
      )}
    </li>
  );
}

export function EvidencePanel({
  criteria,
  evidence,
  activeSpan,
  onSelect,
}: {
  criteria: Criterion[];
  evidence: Evidence[];
  activeSpan: SourceSpan | null;
  onSelect: (s: SourceSpan) => void;
}) {
  if (criteria.length === 0)
    return <EmptyState icon={ListChecks} title="This role has no criteria" description="Add criteria on the role page, then analyse." />;
  if (evidence.length === 0)
    return (
      <EmptyState
        icon={ListChecks}
        title="Not analysed yet"
        description="Run the analysis to check each requirement against this resume. Every finding cites the resume text it is based on."
      />
    );
  const byCrit = new Map(evidence.map((e) => [e.criterion_id, e]));
  const groups = [
    { kind: "must", title: "Must-have criteria" },
    { kind: "nice", title: "Nice-to-have criteria" },
  ] as const;
  return (
    <div className="space-y-6">
      {groups.map((g) => {
        const items = criteria.filter((c) => c.kind === g.kind);
        if (!items.length) return null;
        return (
          <section key={g.kind} aria-labelledby={`grp-${g.kind}`}>
            <h2 id={`grp-${g.kind}`} className="mb-2 text-sm font-semibold">
              {g.title}
            </h2>
            <ul className="space-y-3">
              {items.map((c) => (
                <CriterionCard key={c.id} criterion={c} evidence={byCrit.get(c.id)} activeSpan={activeSpan} onSelect={onSelect} />
              ))}
            </ul>
          </section>
        );
      })}
      {evidence[0] && <p className="text-xs text-muted-foreground">Assessed by {evidence[0].provider}.</p>}
    </div>
  );
}
