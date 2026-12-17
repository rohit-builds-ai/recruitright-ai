"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2, Lock, Send, ShieldCheck, Undo2, XCircle } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { Pill } from "@/components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { Draft, DraftStatus } from "@/lib/types";

const STATUS: Record<DraftStatus, { label: string; tone: "neutral" | "info" | "success" | "danger" }> = {
  draft: { label: "Draft · needs approval", tone: "neutral" },
  approved: { label: "Approved · not sent", tone: "info" },
  sent: { label: "Sent (mock)", tone: "success" },
  discarded: { label: "Discarded", tone: "danger" },
};

export function DraftStatusBadge({ status }: { status: DraftStatus }) {
  return <Pill tone={STATUS[status].tone}>{STATUS[status].label}</Pill>;
}

/**
 * Human-in-the-loop email gate. Approval is bound to a hash of the exact recipient, subject and body.
 * Any edit after approval revokes it; sending is mock-only and requires an approved, unchanged draft.
 */
export function DraftEditor({ draft, onChanged }: { draft: Draft; onChanged: () => void }) {
  const qc = useQueryClient();
  const [subject, setSubject] = useState(draft.subject);
  const [body, setBody] = useState(draft.body);
  const dirty = subject !== draft.subject || body !== draft.body;
  const locked = draft.status === "sent" || draft.status === "discarded";

  const done = (msg: string) => () => {
    toast.success(msg);
    qc.invalidateQueries({ queryKey: ["drafts"] });
    qc.invalidateQueries({ queryKey: ["dashboard"] });
    onChanged();
  };
  const fail = (e: unknown) => {
    toast.error(errorMessage(e));
    onChanged();
  };

  const save = useMutation({
    mutationFn: () => api.updateDraft(draft.id, { subject: subject.trim(), body: body.trim() }),
    onSuccess: (d) =>
      done(draft.status === "approved" && d.status === "draft" ? "Saved. The approval was revoked because the content changed." : "Draft saved.")(),
    onError: fail,
  });
  const approve = useMutation({
    mutationFn: () => api.approveDraft(draft.id, draft.content_hash),
    onSuccess: done("Approved. You can now send it."),
    onError: fail,
  });
  const revoke = useMutation({ mutationFn: () => api.revokeDraft(draft.id), onSuccess: done("Approval revoked."), onError: fail });

  return (
    <article className="rounded-xl border bg-card">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
        <div className="flex items-center gap-2">
          <DraftStatusBadge status={draft.status} />
          <span className="text-xs text-muted-foreground">Updated {formatDateTime(draft.updated_at)}</span>
        </div>
        <span className="font-mono text-[11px] text-muted-foreground" title={`SHA-256 of recipient, subject and body: ${draft.content_hash}`}>
          content {draft.content_hash.slice(0, 12)}
        </span>
      </header>
      <div className="space-y-4 p-4">
        <div className="grid gap-1.5">
          <Label htmlFor={`to-${draft.id}`}>To</Label>
          <Input id={`to-${draft.id}`} value={draft.to_address ?? ""} placeholder="No recipient. Add the candidate's email above." readOnly disabled />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor={`subj-${draft.id}`}>Subject</Label>
          <Input id={`subj-${draft.id}`} value={subject} maxLength={200} disabled={locked} onChange={(e) => setSubject(e.target.value)} />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor={`body-${draft.id}`}>Message</Label>
          <Textarea id={`body-${draft.id}`} value={body} rows={12} maxLength={4000} disabled={locked} onChange={(e) => setBody(e.target.value)} />
        </div>

        {draft.status === "approved" && (
          <p className="flex items-center gap-2 text-xs text-info">
            <ShieldCheck aria-hidden className="size-4" /> Approved by {draft.approved_by}
            {draft.approved_at ? ` at ${formatDateTime(draft.approved_at)}` : ""}. Editing will revoke the approval.
          </p>
        )}
        {draft.status === "sent" && (
          <p className="flex items-center gap-2 text-xs text-success">
            <CheckCircle2 aria-hidden className="size-4" /> Recorded as sent {draft.sent_at ? formatDateTime(draft.sent_at) : ""} · receipt{" "}
            <span className="font-mono">{draft.send_receipt}</span>. Mock provider: no real email left this system.
          </p>
        )}
        {draft.status === "discarded" && (
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <Lock aria-hidden className="size-4" /> This draft was discarded and can no longer be edited or sent.
          </p>
        )}

        {!locked && (
          <div className="flex flex-wrap items-center gap-2 border-t pt-4">
            {dirty && (
              <Button onClick={() => save.mutate()} disabled={save.isPending || !subject.trim() || !body.trim()}>
                {save.isPending && <Loader2 aria-hidden className="animate-spin" />} Save changes
              </Button>
            )}
            {draft.status === "draft" && (
              <Button
                variant={dirty ? "outline" : "default"}
                onClick={() => approve.mutate()}
                disabled={dirty || approve.isPending || !draft.to_address}
                title={dirty ? "Save your changes first, then approve what you saved." : !draft.to_address ? "Add a recipient first." : undefined}
              >
                {approve.isPending ? <Loader2 aria-hidden className="animate-spin" /> : <ShieldCheck aria-hidden />} Approve
              </Button>
            )}
            {draft.status === "approved" && (
              <>
                <ConfirmDialog
                  trigger={
                    <Button disabled={dirty}>
                      <Send aria-hidden /> Send (mock)
                    </Button>
                  }
                  title="Send this email?"
                  description={
                    <>
                      To <strong>{draft.to_address}</strong>: “{draft.subject}”. In this build the email provider is a mock: the
                      send is recorded with a receipt, but nothing leaves the system. Sending twice is prevented.
                    </>
                  }
                  confirmLabel="Send"
                  onConfirm={async () => {
                    try {
                      await api.sendDraft(draft.id);
                      done("Sent via the mock provider. No real email left this system.")();
                    } catch (e) {
                      fail(e);
                      throw e;
                    }
                  }}
                />
                <Button variant="outline" onClick={() => revoke.mutate()} disabled={revoke.isPending}>
                  <Undo2 aria-hidden /> Revoke approval
                </Button>
              </>
            )}
            <ConfirmDialog
              trigger={
                <Button variant="ghost">
                  <XCircle aria-hidden /> Discard
                </Button>
              }
              title="Discard this draft?"
              description="A discarded draft cannot be edited, approved or sent. Re-running the analysis creates a new draft."
              confirmLabel="Discard"
              destructive
              onConfirm={async () => {
                try {
                  await api.discardDraft(draft.id);
                  done("Draft discarded.")();
                } catch (e) {
                  fail(e);
                  throw e;
                }
              }}
            />
            {dirty && <span className="text-xs text-muted-foreground">Unsaved changes. Approval applies to the saved version only.</span>}
          </div>
        )}
      </div>
    </article>
  );
}
