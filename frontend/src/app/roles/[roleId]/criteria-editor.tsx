"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, Pencil, Plus, RefreshCw, Trash2, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { NativeSelect } from "@/components/native-select";
import { EmptyState } from "@/components/states";
import { Pill } from "@/components/status";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, errorMessage } from "@/lib/api";
import type { Criterion, CriterionCategory, CriterionKind, RoleDetail } from "@/lib/types";

const CATEGORIES: CriterionCategory[] = ["skill", "experience", "education", "certification", "other"];

type FormState = {
  text: string;
  kind: CriterionKind;
  category: CriterionCategory;
  keywords: string;
  match_mode: "all" | "any";
  min_years: string;
};

const blank: FormState = { text: "", kind: "must", category: "skill", keywords: "", match_mode: "all", min_years: "" };

function toForm(c: Criterion): FormState {
  return {
    text: c.text,
    kind: c.kind,
    category: c.category,
    keywords: c.keywords.join(", "),
    match_mode: c.match_mode,
    min_years: c.min_years == null ? "" : String(c.min_years),
  };
}

function CriterionDialog({
  roleId,
  criterion,
  open,
  onOpenChange,
}: {
  roleId: string;
  criterion: Criterion | null;
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const qc = useQueryClient();
  const [form, setForm] = useState<FormState>(criterion ? toForm(criterion) : blank);
  const [touched, setTouched] = useState(false);
  const set = <K extends keyof FormState>(k: K, v: FormState[K]) => setForm((f) => ({ ...f, [k]: v }));
  const years = form.min_years.trim() === "" ? null : Number(form.min_years);
  const textError = form.text.trim().length < 2 ? "Describe the requirement (at least 2 characters)." : null;
  const yearsError = years !== null && (Number.isNaN(years) || years < 0 || years > 40) ? "Enter a number from 0 to 40." : null;

  const save = useMutation({
    mutationFn: () => {
      const keywords = form.keywords
        .split(",")
        .map((k) => k.trim())
        .filter(Boolean)
        .slice(0, 12);
      const data = { text: form.text.trim(), kind: form.kind, category: form.category, keywords, match_mode: form.match_mode };
      if (criterion) {
        return api.updateCriterion(criterion.id, years === null ? { ...data, clear_min_years: true } : { ...data, min_years: years });
      }
      return api.addCriterion(roleId, { ...data, min_years: years });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["role", roleId] });
      toast.success(criterion ? "Criterion updated. Re-run analysis to refresh evidence." : "Criterion added.");
      onOpenChange(false);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{criterion ? "Edit criterion" : "Add criterion"}</DialogTitle>
          <DialogDescription>
            Keywords are what the matcher looks for in the resume. Common aliases (for example “Postgres” for PostgreSQL) are
            recognised automatically.
          </DialogDescription>
        </DialogHeader>
        <form
          id="criterion-form"
          noValidate
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            setTouched(true);
            if (!textError && !yearsError) save.mutate();
          }}
        >
          <div className="grid gap-1.5">
            <Label htmlFor="crit-text">Requirement</Label>
            <Input
              id="crit-text"
              value={form.text}
              maxLength={500}
              onChange={(e) => set("text", e.target.value)}
              aria-invalid={touched && !!textError}
            />
            {touched && textError && <p className="text-xs text-danger">{textError}</p>}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-1.5">
              <Label htmlFor="crit-kind">Priority</Label>
              <NativeSelect id="crit-kind" value={form.kind} onChange={(e) => set("kind", e.target.value as CriterionKind)}>
                <option value="must">Must-have</option>
                <option value="nice">Nice-to-have</option>
              </NativeSelect>
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="crit-cat">Category</Label>
              <NativeSelect
                id="crit-cat"
                value={form.category}
                onChange={(e) => set("category", e.target.value as CriterionCategory)}
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c[0].toUpperCase() + c.slice(1)}
                  </option>
                ))}
              </NativeSelect>
            </div>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="crit-kw">Keywords</Label>
            <Input
              id="crit-kw"
              value={form.keywords}
              onChange={(e) => set("keywords", e.target.value)}
              placeholder="Python, FastAPI"
              aria-describedby="crit-kw-help"
            />
            <p id="crit-kw-help" className="text-xs text-muted-foreground">
              Comma-separated, up to 12.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-1.5">
              <Label htmlFor="crit-mode">Keyword match</Label>
              <NativeSelect
                id="crit-mode"
                value={form.match_mode}
                onChange={(e) => set("match_mode", e.target.value as "all" | "any")}
              >
                <option value="all">All keywords</option>
                <option value="any">Any keyword</option>
              </NativeSelect>
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="crit-years">Minimum years</Label>
              <Input
                id="crit-years"
                inputMode="decimal"
                value={form.min_years}
                onChange={(e) => set("min_years", e.target.value)}
                placeholder="Optional"
                aria-invalid={touched && !!yearsError}
              />
              {touched && yearsError && <p className="text-xs text-danger">{yearsError}</p>}
            </div>
          </div>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button type="submit" form="criterion-form" disabled={save.isPending}>
            {save.isPending && <Loader2 aria-hidden className="animate-spin" />}
            {criterion ? "Save changes" : "Add criterion"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function CriterionRow({ c, onEdit, roleId }: { c: Criterion; onEdit: () => void; roleId: string }) {
  const qc = useQueryClient();
  return (
    <li className="flex flex-col gap-2 py-3 sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0 space-y-1.5">
        <p className="text-sm font-medium">{c.text}</p>
        <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          <Pill tone="neutral">{c.category}</Pill>
          {c.min_years != null && <Pill tone="info">{c.min_years}+ years</Pill>}
          {c.keywords.length > 0 && (
            <span>
              {c.match_mode === "any" ? "Any of" : "All of"}: <span className="text-foreground">{c.keywords.join(", ")}</span>
            </span>
          )}
          <span>· {c.source === "recruiter" ? "Added by recruiter" : "Extracted from the job description"}</span>
        </div>
        {c.ambiguity_note && (
          <p className="flex items-start gap-1.5 rounded-md bg-warning-soft px-2 py-1.5 text-xs text-warning">
            <TriangleAlert aria-hidden className="mt-px size-3.5 shrink-0" />
            <span>
              <span className="font-medium">Review this criterion:</span> {c.ambiguity_note}
            </span>
          </p>
        )}
      </div>
      <div className="flex shrink-0 gap-1">
        <Button variant="ghost" size="icon-sm" aria-label={`Edit “${c.text}”`} onClick={onEdit}>
          <Pencil aria-hidden />
        </Button>
        <ConfirmDialog
          trigger={
            <Button variant="ghost" size="icon-sm" aria-label={`Delete “${c.text}”`}>
              <Trash2 aria-hidden />
            </Button>
          }
          title="Delete this criterion?"
          description="Evidence already gathered for it will also be removed. You can add it again later."
          confirmLabel="Delete"
          destructive
          onConfirm={async () => {
            try {
              await api.deleteCriterion(c.id);
              qc.invalidateQueries({ queryKey: ["role", roleId] });
              toast.success("Criterion deleted.");
            } catch (e) {
              toast.error(errorMessage(e));
              throw e;
            }
          }}
        />
      </div>
    </li>
  );
}

export function CriteriaEditor({ role }: { role: RoleDetail }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Criterion | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [dialogKey, setDialogKey] = useState(0);

  const reextract = useMutation({
    mutationFn: () => api.extractCriteria(role.id, true),
    onSuccess: (r) => {
      qc.setQueryData(["role", role.id], r);
      toast.success(`Extracted ${r.criteria.length} criteria. Recruiter-added criteria were kept.`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  function openDialog(c: Criterion | null) {
    setEditing(c);
    setDialogKey((k) => k + 1);
    setDialogOpen(true);
  }

  const groups: { kind: CriterionKind; title: string; hint: string }[] = [
    { kind: "must", title: "Must-have", hint: "Coverage counts are based on these." },
    { kind: "nice", title: "Nice-to-have", hint: "Shown as evidence, never required." },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          {role.criteria_extracted_by ? `Extracted by ${role.criteria_extracted_by}. ` : ""}Edit anything that looks wrong
          before analysing candidates.
        </p>
        <div className="flex gap-2">
          <ConfirmDialog
            trigger={
              <Button variant="outline" size="sm">
                <RefreshCw aria-hidden /> Re-extract
              </Button>
            }
            title="Re-extract criteria from the job description?"
            description="Extracted criteria will be replaced. Criteria you added by hand are kept."
            confirmLabel="Re-extract"
            onConfirm={() => reextract.mutateAsync()}
          />
          <Button size="sm" onClick={() => openDialog(null)}>
            <Plus aria-hidden /> Add criterion
          </Button>
        </div>
      </div>

      {role.criteria.length === 0 ? (
        <EmptyState
          icon={Plus}
          title="No criteria yet"
          description="Extract criteria from the job description or add them by hand. Analysis needs at least one criterion."
          action={
            <div className="flex gap-2">
              <Button onClick={() => reextract.mutate()} disabled={reextract.isPending}>
                {reextract.isPending && <Loader2 aria-hidden className="animate-spin" />} Extract from description
              </Button>
              <Button variant="outline" onClick={() => openDialog(null)}>
                Add by hand
              </Button>
            </div>
          }
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {groups.map((g) => {
            const items = role.criteria.filter((c) => c.kind === g.kind);
            return (
              <section key={g.kind} className="rounded-xl border bg-card">
                <header className="flex items-baseline justify-between border-b px-4 py-3">
                  <h3 className="text-sm font-semibold">
                    {g.title} <span className="font-normal text-muted-foreground">({items.length})</span>
                  </h3>
                  <span className="text-xs text-muted-foreground">{g.hint}</span>
                </header>
                {items.length === 0 ? (
                  <p className="px-4 py-6 text-sm text-muted-foreground">None.</p>
                ) : (
                  <ul className="divide-y px-4">
                    {items.map((c) => (
                      <CriterionRow key={c.id} c={c} roleId={role.id} onEdit={() => openDialog(c)} />
                    ))}
                  </ul>
                )}
              </section>
            );
          })}
        </div>
      )}
      <CriterionDialog key={dialogKey} roleId={role.id} criterion={editing} open={dialogOpen} onOpenChange={setDialogOpen} />
    </div>
  );
}
