"use client";

import { useQuery } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { useEffect, useMemo, useRef } from "react";
import { ErrorState, LoadingBlock } from "@/components/states";
import { api } from "@/lib/api";
import { formatBytes } from "@/lib/format";
import type { DocumentInfo, SourceSpan } from "@/lib/types";

type Segment = { text: string; mark?: { start: number; end: number } };

/** Split text into plain and highlighted segments. Overlapping spans are merged. */
export function segment(text: string, spans: { start: number; end: number }[]): Segment[] {
  const sorted = spans
    .filter((s) => s.end > s.start && s.start >= 0 && s.end <= text.length)
    .sort((a, b) => a.start - b.start);
  const merged: { start: number; end: number }[] = [];
  for (const s of sorted) {
    const last = merged[merged.length - 1];
    if (last && s.start <= last.end) last.end = Math.max(last.end, s.end);
    else merged.push({ ...s });
  }
  const out: Segment[] = [];
  let pos = 0;
  for (const m of merged) {
    if (m.start > pos) out.push({ text: text.slice(pos, m.start) });
    out.push({ text: text.slice(m.start, m.end), mark: m });
    pos = m.end;
  }
  if (pos < text.length) out.push({ text: text.slice(pos) });
  return out;
}

export function ResumeViewer({
  candidateId,
  document,
  spans,
  active,
}: {
  candidateId: string;
  document: DocumentInfo | null;
  spans: SourceSpan[];
  active: SourceSpan | null;
}) {
  const q = useQuery({
    queryKey: ["resume-text", candidateId],
    queryFn: () => api.resumeText(candidateId),
    enabled: !!document,
    staleTime: Infinity,
  });
  const scroller = useRef<HTMLDivElement>(null);
  const segments = useMemo(() => (q.data ? segment(q.data.text, spans) : []), [q.data, spans]);

  useEffect(() => {
    if (!active || !scroller.current) return;
    const marks = scroller.current.querySelectorAll<HTMLElement>("mark[data-start]");
    for (const el of marks) {
      const s = Number(el.dataset.start);
      const e = Number(el.dataset.end);
      if (active.start >= s && active.start < e) {
        el.scrollIntoView({ block: "center", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
        break;
      }
    }
  }, [active, segments]);

  return (
    <section aria-label="Resume text" className="flex max-h-[calc(100dvh-7rem)] flex-col rounded-xl border bg-card">
      <header className="flex items-center gap-2 border-b px-4 py-3">
        <FileText aria-hidden className="size-4 text-muted-foreground" />
        <div className="min-w-0">
          <h2 className="truncate text-sm font-semibold">{document?.original_filename ?? "Resume"}</h2>
          {document && (
            <p className="text-xs text-muted-foreground">
              {document.file_type.toUpperCase()} · {formatBytes(document.size_bytes)}
              {document.page_count ? ` · ${document.page_count} page(s)` : ""} · extracted text, highlights mark cited evidence
            </p>
          )}
        </div>
      </header>
      <div ref={scroller} className="min-h-0 flex-1 overflow-auto px-4 py-3" tabIndex={0} aria-label="Extracted resume text">
        {!document && <p className="text-sm text-muted-foreground">No resume document.</p>}
        {q.isPending && document && <LoadingBlock rows={8} />}
        {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
        {q.data && (
          <pre className="font-sans text-[13px] leading-relaxed whitespace-pre-wrap">
            {segments.map((s, i) =>
              s.mark ? (
                <mark
                  key={i}
                  className="evidence-mark"
                  data-start={s.mark.start}
                  data-end={s.mark.end}
                  data-active={active ? active.start >= s.mark.start && active.start < s.mark.end : false}
                >
                  {s.text}
                </mark>
              ) : (
                <span key={i}>{s.text}</span>
              ),
            )}
          </pre>
        )}
      </div>
    </section>
  );
}
