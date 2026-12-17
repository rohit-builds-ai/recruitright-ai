"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, MessageSquareText, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { NativeSelect } from "@/components/native-select";
import { EmptyState } from "@/components/states";
import { Pill } from "@/components/status";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import type { Criterion, Question, QuestionKind } from "@/lib/types";

const KIND_LABEL: Record<QuestionKind, string> = {
  technical: "Technical",
  behavioral: "Behavioural",
  gap: "Gap probe",
  project: "Project",
};

const SOURCE_LABEL: Record<string, string> = { generated: "Generated", edited: "Edited", recruiter: "Added by you" };

function QuestionItem({ q, candidateId, criterion }: { q: Question; candidateId: string; criterion?: Criterion }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(q.text);
  const save = useMutation({
    mutationFn: () => api.updateQuestion(q.id, { text: text.trim() }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["candidate", candidateId] });
      setEditing(false);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <li className="rounded-xl border bg-card p-4">
      <div className="mb-2 flex flex-wrap items-center gap-1.5">
        <Pill tone={q.kind === "gap" ? "warning" : "info"}>{KIND_LABEL[q.kind]}</Pill>
        <Pill tone="neutral">{SOURCE_LABEL[q.source] ?? q.source}</Pill>
        {criterion && <span className="truncate text-xs text-muted-foreground">for “{criterion.text}”</span>}
      </div>
      {editing ? (
        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim().length >= 5) save.mutate();
            else toast.error("A question needs at least 5 characters.");
          }}
        >
          <Label htmlFor={`q-${q.id}`} className="sr-only">
            Question text
          </Label>
          <Textarea id={`q-${q.id}`} value={text} maxLength={600} rows={3} onChange={(e) => setText(e.target.value)} />
          <div className="flex gap-2">
            <Button size="sm" type="submit" disabled={save.isPending}>
              {save.isPending && <Loader2 aria-hidden className="animate-spin" />} Save
            </Button>
            <Button
              size="sm"
              variant="ghost"
              type="button"
              onClick={() => {
                setText(q.text);
                setEditing(false);
              }}
            >
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-sm font-medium">{q.text}</p>
            {q.rationale && <p className="mt-1 text-xs text-muted-foreground">Why: {q.rationale}</p>}
          </div>
          <div className="flex shrink-0 gap-1">
            <Button variant="ghost" size="icon-sm" aria-label="Edit question" onClick={() => setEditing(true)}>
              <Pencil aria-hidden />
            </Button>
            <ConfirmDialog
              trigger={
                <Button variant="ghost" size="icon-sm" aria-label="Delete question">
                  <Trash2 aria-hidden />
                </Button>
              }
              title="Delete this question?"
              description="It will be removed from this candidate's interview plan."
              confirmLabel="Delete"
              destructive
              onConfirm={async () => {
                try {
                  await api.deleteQuestion(q.id);
                  qc.invalidateQueries({ queryKey: ["candidate", candidateId] });
                } catch (e) {
                  toast.error(errorMessage(e));
                  throw e;
                }
              }}
            />
          </div>
        </div>
      )}
    </li>
  );
}

export function QuestionsPanel({
  candidateId,
  questions,
  criteria,
}: {
  candidateId: string;
  questions: Question[];
  criteria: Criterion[];
}) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const [kind, setKind] = useState<QuestionKind>("technical");
  const add = useMutation({
    mutationFn: () => api.addQuestion(candidateId, { text: text.trim(), kind }),
    onSuccess: () => {
      setText("");
      qc.invalidateQueries({ queryKey: ["candidate", candidateId] });
      toast.success("Question added.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const critById = new Map(criteria.map((c) => [c.id, c]));

  return (
    <div className="space-y-4">
      {questions.length === 0 ? (
        <EmptyState
          icon={MessageSquareText}
          title="No interview questions yet"
          description="Questions are generated from the evidence when the analysis runs: they probe gaps and verify claims. You can also add your own."
        />
      ) : (
        <ul className="space-y-3">
          {questions.map((q) => (
            <QuestionItem key={q.id} q={q} candidateId={candidateId} criterion={q.criterion_id ? critById.get(q.criterion_id) : undefined} />
          ))}
        </ul>
      )}
      <form
        className="space-y-3 rounded-xl border bg-card p-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim().length >= 5) add.mutate();
          else toast.error("A question needs at least 5 characters.");
        }}
      >
        <h3 className="text-sm font-semibold">Add a question</h3>
        <div className="grid gap-1.5">
          <Label htmlFor="new-q">Question</Label>
          <Textarea id="new-q" rows={2} maxLength={600} value={text} onChange={(e) => setText(e.target.value)} />
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <div className="grid gap-1.5">
            <Label htmlFor="new-q-kind">Type</Label>
            <NativeSelect id="new-q-kind" value={kind} onChange={(e) => setKind(e.target.value as QuestionKind)}>
              {(Object.keys(KIND_LABEL) as QuestionKind[]).map((k) => (
                <option key={k} value={k}>
                  {KIND_LABEL[k]}
                </option>
              ))}
            </NativeSelect>
          </div>
          <Button type="submit" disabled={add.isPending}>
            {add.isPending ? <Loader2 aria-hidden className="animate-spin" /> : <Plus aria-hidden />} Add question
          </Button>
        </div>
      </form>
      <p className="text-xs text-muted-foreground">
        Regenerating questions replaces generated ones but keeps questions you edited or added.
      </p>
    </div>
  );
}
