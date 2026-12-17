"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Briefcase, FlaskConical, Inbox } from "lucide-react";
import Link from "next/link";
import { cn } from "cn";
import { SeedDemoButton } from "@/components/seed-button";
import { EmptyState, ErrorState, LoadingBlock, PageHeader, Section } from "@/components/states";
import { RunBadge } from "@/components/status";
import { buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api";
import { actionLabel, STAGE_LABEL, timeAgo } from "@/lib/format";
import type { Stage } from "@/lib/types";

function Stat({ label, value, hint, href }: { label: string; value: number; hint?: string; href?: string }) {
  return (
    <div className={cn("relative rounded-xl border bg-card p-4", href && "transition-colors hover:border-primary/40")}>
      <dt className="text-sm text-muted-foreground">
        {href ? (
          <Link href={href} className="after:absolute after:inset-0 after:rounded-xl">
            {label}
          </Link>
        ) : (
          label
        )}
      </dt>
      <dd className="mt-1 text-3xl font-semibold tabular-nums tracking-tight">{value}</dd>
      {hint && <dd className="mt-1 text-xs text-muted-foreground">{hint}</dd>}
    </div>
  );
}

export function DashboardView() {
  const q = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard, refetchInterval: 15_000 });

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Where your hiring pipeline stands. Coverage counts describe evidence found in resumes. They are not scores and never rank candidates."
        actions={
          <Link href="/roles/new" className={buttonVariants()}>
            <Briefcase aria-hidden /> New role
          </Link>
        }
      />
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isPending && <LoadingBlock rows={6} />}
      {q.data && q.data.open_roles === 0 && q.data.candidates === 0 && (
        <EmptyState
          icon={FlaskConical}
          title="No roles yet"
          description="Create a role from a job description, or load the synthetic demo: two roles and nine fictional resumes, including edge cases."
          action={
            <div className="flex flex-wrap justify-center gap-2">
              <SeedDemoButton />
              <Link href="/roles/new" className={buttonVariants({ variant: "outline" })}>
                Create a role
              </Link>
            </div>
          }
        />
      )}
      {q.data && (q.data.open_roles > 0 || q.data.candidates > 0) && (
        <div className="space-y-6">
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Open roles" value={q.data.open_roles} href="/roles" />
            <Stat label="Candidates" value={q.data.candidates} hint={`${q.data.awaiting_review} awaiting review`} />
            <Stat label="Drafts awaiting action" value={q.data.pending_approvals} href="/approvals" hint="Nothing is sent without approval" />
            <Stat
              label="Analysis runs (7 days)"
              value={q.data.runs_last_7_days}
              hint={q.data.failed_runs_last_7_days ? `${q.data.failed_runs_last_7_days} failed` : "No failures"}
            />
          </dl>

          <div className="grid gap-6 xl:grid-cols-[2fr_3fr]">
            <Section title="Pipeline by stage" description="Stages only change when a recruiter changes them.">
              <ul className="space-y-3">
                {(Object.keys(STAGE_LABEL) as Stage[]).map((s) => {
                  const n = q.data.stage_counts[s] ?? 0;
                  const pct = q.data.candidates ? (n / q.data.candidates) * 100 : 0;
                  return (
                    <li key={s} className="grid grid-cols-[6rem_1fr_2.5rem] items-center gap-3 text-sm">
                      <span>{STAGE_LABEL[s]}</span>
                      <span className="h-2 overflow-hidden rounded-full bg-muted" aria-hidden>
                        <span className="block h-full rounded-full bg-primary/70" style={{ width: `${pct}%` }} />
                      </span>
                      <span className="text-right tabular-nums">{n}</span>
                    </li>
                  );
                })}
              </ul>
            </Section>

            <Section
              title="Recent analysis runs"
              actions={
                <Link href="/activity" className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
                  Activity log <ArrowRight aria-hidden className="size-3" />
                </Link>
              }
            >
              {q.data.recent_runs.length === 0 ? (
                <EmptyState icon={Inbox} title="No runs yet" description="Open a role and choose “Analyse all” to run the workflow." className="py-8" />
              ) : (
                <ul className="divide-y">
                  {q.data.recent_runs.map((r) => (
                    <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                      <Link href={`/candidates/${r.candidate_id}?tab=trace`} className="font-medium hover:underline">
                        Run {r.id.slice(0, 8)}
                      </Link>
                      <span className="flex items-center gap-3 text-xs text-muted-foreground">
                        <span className="tabular-nums">
                          {r.steps}/{r.max_steps} steps
                        </span>
                        <span>{timeAgo(r.started_at)}</span>
                        <RunBadge status={r.status} />
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Section>
          </div>

          <Section title="Recent activity" description="Every recruiter and system action is recorded in the audit log.">
            {q.data.recent_activity.length === 0 ? (
              <p className="text-sm text-muted-foreground">No activity yet.</p>
            ) : (
              <ul className="divide-y text-sm">
                {q.data.recent_activity.map((a) => (
                  <li key={a.id} className="flex items-center justify-between gap-3 py-2">
                    <span>
                      {actionLabel(a.action)} <span className="text-muted-foreground">· {a.actor}</span>
                    </span>
                    <time className="shrink-0 text-xs text-muted-foreground" dateTime={a.created_at}>
                      {timeAgo(a.created_at)}
                    </time>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </div>
      )}
    </>
  );
}
