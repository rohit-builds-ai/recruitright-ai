"use client";

import { TriangleAlert, UserRound } from "lucide-react";
import { EmptyState, Section } from "@/components/states";
import type { CandidateProfile, SourceSpan } from "@/lib/types";

function SourceLink({ source, onSelect }: { source?: SourceSpan | null; onSelect: (s: SourceSpan) => void }) {
  if (!source) return null;
  return (
    <button type="button" onClick={() => onSelect(source)} className="text-xs font-medium text-primary hover:underline">
      Source
    </button>
  );
}

export function ProfilePanel({ profile, onSelect }: { profile: CandidateProfile | null; onSelect: (s: SourceSpan) => void }) {
  if (!profile)
    return (
      <EmptyState
        icon={UserRound}
        title="No structured profile yet"
        description="The profile is extracted from the resume when the analysis runs."
      />
    );
  return (
    <div className="space-y-4">
      {profile.warnings.length > 0 && (
        <div role="note" className="space-y-1 rounded-xl border border-warning/30 bg-warning-soft p-3 text-sm">
          {profile.warnings.map((w) => (
            <p key={w} className="flex items-start gap-2 text-warning">
              <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
              <span className="text-foreground/90">{w}</span>
            </p>
          ))}
        </div>
      )}
      <Section
        title="Experience"
        description={
          profile.total_years_experience != null
            ? `About ${profile.total_years_experience} years in total, overlapping roles counted once.`
            : "Total years could not be determined from the dates."
        }
      >
        {profile.experience.length === 0 ? (
          <p className="text-sm text-muted-foreground">No dated experience entries were found.</p>
        ) : (
          <ul className="divide-y">
            {profile.experience.map((x, i) => (
              <li key={i} className="flex items-start justify-between gap-3 py-2.5 text-sm">
                <div>
                  <p className="font-medium">{x.title ?? "Role"}</p>
                  <p className="text-muted-foreground">
                    {[x.organization, [x.start, x.end].filter(Boolean).join(" – ")].filter(Boolean).join(" · ")}
                    {x.years != null && ` · ${x.years} yr`}
                  </p>
                </div>
                <SourceLink source={x.source} onSelect={onSelect} />
              </li>
            ))}
          </ul>
        )}
      </Section>
      <Section title="Skills" description="Recognised skills, normalised to canonical names. Select one to see where it appears.">
        {profile.skills.length === 0 ? (
          <p className="text-sm text-muted-foreground">No recognised skills.</p>
        ) : (
          <ul className="flex flex-wrap gap-1.5">
            {profile.skills.map((s) => (
              <li key={s.name}>
                <button
                  type="button"
                  disabled={!s.source}
                  onClick={() => s.source && onSelect(s.source)}
                  className="rounded-md border bg-background px-2 py-0.5 text-xs transition-colors enabled:hover:border-primary/40 enabled:hover:bg-info-soft"
                >
                  {s.name}
                </button>
              </li>
            ))}
          </ul>
        )}
      </Section>
      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Education">
          {profile.education.length === 0 ? (
            <p className="text-sm text-muted-foreground">None found.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {profile.education.map((e, i) => (
                <li key={i} className="flex items-start justify-between gap-2">
                  <span>{[e.degree, e.field, e.institution].filter(Boolean).join(", ")}</span>
                  <SourceLink source={e.source} onSelect={onSelect} />
                </li>
              ))}
            </ul>
          )}
        </Section>
        <Section title="Certifications">
          {profile.certifications.length === 0 ? (
            <p className="text-sm text-muted-foreground">None found.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {profile.certifications.map((c, i) => (
                <li key={i} className="flex items-start justify-between gap-2">
                  <span>{c.text}</span>
                  <SourceLink source={c.source} onSelect={onSelect} />
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>
      {profile.projects.length > 0 && (
        <Section title="Projects">
          <ul className="space-y-2 text-sm">
            {profile.projects.map((p, i) => (
              <li key={i} className="flex items-start justify-between gap-2">
                <span>{p.text}</span>
                <SourceLink source={p.source} onSelect={onSelect} />
              </li>
            ))}
          </ul>
        </Section>
      )}
      <p className="text-xs text-muted-foreground">
        The profile deliberately has no fields for age, gender, nationality, photo or other protected characteristics.
      </p>
    </div>
  );
}
