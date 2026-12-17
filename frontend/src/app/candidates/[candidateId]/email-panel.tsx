"use client";

import { Mail } from "lucide-react";
import { DraftEditor, DraftStatusBadge } from "@/components/draft-editor";
import { EmptyState } from "@/components/states";
import { formatDateTime } from "@/lib/format";
import type { Draft } from "@/lib/types";

export function EmailPanel({ drafts, onChanged }: { drafts: Draft[]; onChanged: () => void }) {
  if (drafts.length === 0)
    return (
      <EmptyState
        icon={Mail}
        title="No follow-up draft yet"
        description="The analysis drafts a follow-up email for you to review. Nothing is ever sent without your explicit approval."
      />
    );
  const [current, ...older] = drafts;
  return (
    <div className="space-y-4">
      <p className="rounded-xl border bg-info-soft px-4 py-3 text-sm text-foreground/90">
        <strong className="font-medium">How sending works:</strong> review the draft, save any edits, then approve. Approval
        is tied to the exact recipient, subject and body. Sending uses a mock provider, so no real email is delivered.
      </p>
      <DraftEditor key={`${current.id}-${current.content_hash}-${current.status}`} draft={current} onChanged={onChanged} />
      {older.length > 0 && (
        <details className="rounded-xl border bg-card">
          <summary className="cursor-pointer px-4 py-3 text-sm font-medium">Earlier drafts ({older.length})</summary>
          <ul className="divide-y border-t">
            {older.map((d) => (
              <li key={d.id} className="flex items-center justify-between gap-2 px-4 py-2 text-sm">
                <span className="truncate">{d.subject}</span>
                <span className="flex shrink-0 items-center gap-2 text-xs text-muted-foreground">
                  {formatDateTime(d.created_at)} <DraftStatusBadge status={d.status} />
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
