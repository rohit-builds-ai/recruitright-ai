"use client";

import { useQuery } from "@tanstack/react-query";
import { CircleCheck, CircleX, RotateCw, Workflow } from "lucide-react";
import { useState } from "react";
import { cn } from "cn";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/states";
import { Pill, RunBadge } from "@/components/status";
import { api } from "@/lib/api";
import { durationMs, formatDateTime, NODE_LABEL } from "@/lib/format";
import type { Run, RunEvent } from "@/lib/types";

function KeyValues({ data }: { data: Record<string, unknown> }) {
  const entries = Object.entries(data ?? {});
  if (!entries.length) return null;
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs">
      {entries.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-muted-foreground">{k}</dt>
          <dd className="font-mono break-all">{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd>
        </div>
      ))}
    </dl>
  );
}

function EventRow({ e }: { e: RunEvent }) {
  const ok = e.status === "ok";
  return (
    <li className="relative pb-4 pl-7 last:pb-0">
      <span aria-hidden className="absolute top-5 bottom-0 left-[9px] w-px bg-border" />
      <span className="absolute top-0.5 left-0">
        {ok ? (
          <CircleCheck aria-label="Succeeded" className="size-5 text-success" />
        ) : e.status === "retry" ? (
          <RotateCw aria-label="Failed, retried" className="size-5 text-warning" />
        ) : (
          <CircleX aria-label="Failed" className="size-5 text-danger" />
        )}
      </span>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className="text-sm font-medium">{NODE_LABEL[e.node] ?? e.node}</span>
        {e.tool && <code className="rounded bg-muted px-1.5 py-0.5 text-[11px]">{e.tool}</code>}
        {e.attempt > 1 && <Pill tone="warning">attempt {e.attempt}</Pill>}
        <span className="text-xs text-muted-foreground tabular-nums">{durationMs(e.duration_ms)}</span>
      </div>
      {e.error && <p className="mt-1 text-xs text-danger">{e.error}</p>}
      {(Object.keys(e.input_summary ?? {}).length > 0 || Object.keys(e.output_summary ?? {}).length > 0) && (
        <details className="mt-1">
          <summary className="cursor-pointer text-xs text-muted-foreground hover:text-foreground">Inputs and outputs</summary>
          <div className="mt-2 grid gap-3 rounded-md bg-muted/50 p-2.5 sm:grid-cols-2">
            <div>
              <p className="mb-1 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">Input</p>
              <KeyValues data={e.input_summary} />
            </div>
            <div>
              <p className="mb-1 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">Output</p>
              <KeyValues data={e.output_summary} />
            </div>
          </div>
        </details>
      )}
    </li>
  );
}

function RunDetailView({ runId }: { runId: string }) {
  const q = useQuery({
    queryKey: ["run", runId],
    queryFn: () => api.run(runId),
    refetchInterval: (query) => (["queued", "running"].includes(query.state.data?.status ?? "") ? 1000 : false),
  });
  if (q.isPending) return <LoadingBlock />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const run = q.data;
  const summary = run.summary as {
    warnings?: string[];
    match_counts?: Record<string, number>;
    usage?: { input_tokens: number; output_tokens: number; model_calls: number };
  } | null;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
        <RunBadge status={run.status} />
        <span className="text-muted-foreground">
          {run.steps}/{run.max_steps} steps · {run.provider}
        </span>
        {summary?.usage && (
          <span className="text-muted-foreground tabular-nums">
            {summary.usage.model_calls} model call(s) · {summary.usage.input_tokens} in / {summary.usage.output_tokens} out tokens
          </span>
        )}
      </div>
      {run.error && <p className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">{run.error}</p>}
      {summary?.warnings && summary.warnings.length > 0 && (
        <ul className="space-y-1 rounded-md bg-warning-soft px-3 py-2 text-xs">
          {summary.warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}
      {run.events.length === 0 ? (
        <p className="text-sm text-muted-foreground">No steps recorded yet.</p>
      ) : (
        <ol aria-label="Workflow steps">
          {run.events.map((e) => (
            <EventRow key={e.seq} e={e} />
          ))}
        </ol>
      )}
      <p className="text-xs text-muted-foreground">
        The trace records each tool call with summarised inputs and outputs. It never contains resume text or private model
        reasoning.
      </p>
    </div>
  );
}

export function TracePanel({ runs }: { runs: Run[] }) {
  const [selected, setSelected] = useState<string | null>(null);
  if (runs.length === 0)
    return <EmptyState icon={Workflow} title="No runs yet" description="Each analysis run records every workflow step here." />;
  const current = selected ?? runs[0].id;
  return (
    <div className="grid gap-4 lg:grid-cols-[14rem_1fr]">
      <nav aria-label="Runs">
        <ul className="space-y-1">
          {runs.map((r) => (
            <li key={r.id}>
              <button
                type="button"
                onClick={() => setSelected(r.id)}
                aria-current={r.id === current ? "true" : undefined}
                className={cn(
                  "w-full rounded-md border px-3 py-2 text-left text-sm transition-colors hover:bg-muted",
                  r.id === current && "border-primary bg-info-soft",
                )}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs">{r.id.slice(0, 8)}</span>
                  <RunBadge status={r.status} />
                </span>
                <span className="mt-1 block text-xs text-muted-foreground">{formatDateTime(r.started_at)}</span>
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <div className="rounded-xl border bg-card p-4">
        <RunDetailView runId={current} />
      </div>
    </div>
  );
}
