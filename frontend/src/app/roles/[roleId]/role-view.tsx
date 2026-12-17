"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Pencil, Play, Trash2, Users } from "lucide-react";
import Link from "next/link";
import { useParams, usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { NativeSelect } from "@/components/native-select";
import { EmptyState, ErrorState, LoadingBlock, PageHeader, PageSkeleton } from "@/components/states";
import { CoverageBar, Pill, RunBadge, StageBadge, SyntheticBadge } from "@/components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import { EVIDENCE_LABEL, formatDate, STAGE_LABEL } from "@/lib/format";
import type { EvidenceStatus, RoleDetail, Stage } from "@/lib/types";
import { CriteriaEditor } from "./criteria-editor";
import { UploadZone } from "./upload-zone";

const TABS = ["candidates", "criteria", "description"] as const;
type Tab = (typeof TABS)[number];

function CandidatesPanel({ role }: { role: RoleDetail }) {
  const qc = useQueryClient();
  const [stage, setStage] = useState<Stage | "">("");
  const [criterionId, setCriterionId] = useState("");
  const [evStatus, setEvStatus] = useState<EvidenceStatus | "">("");
  const filter = {
    stage: stage || undefined,
    criterion_id: criterionId && evStatus ? criterionId : undefined,
    evidence_status: criterionId && evStatus ? evStatus : undefined,
  };
  const q = useQuery({
    queryKey: ["candidates", role.id, filter],
    queryFn: () => api.candidates(role.id, filter),
    refetchInterval: (query) =>
      query.state.data?.some((c) => c.last_run_status === "queued" || c.last_run_status === "running") ? 1500 : false,
  });

  const analyseAll = useMutation({
    mutationFn: () => api.analyzeRole(role.id),
    onSuccess: (runs) => {
      toast.success(runs.length ? `Started analysis for ${runs.length} candidate(s).` : "Nothing to analyse: no candidates are waiting.");
      qc.invalidateQueries({ queryKey: ["candidates", role.id] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const filtered = !!(stage || (criterionId && evStatus));
  const noCriteria = role.criteria.length === 0;

  return (
    <div className="space-y-4">
      <UploadZone roleId={role.id} />

      <div className="flex flex-wrap items-end justify-between gap-3">
        <fieldset className="flex flex-wrap items-end gap-3">
          <legend className="sr-only">Filter candidates</legend>
          <div className="grid gap-1">
            <Label htmlFor="f-stage" className="text-xs text-muted-foreground">
              Stage
            </Label>
            <NativeSelect id="f-stage" value={stage} onChange={(e) => setStage(e.target.value as Stage | "")}>
              <option value="">All stages</option>
              {(Object.keys(STAGE_LABEL) as Stage[]).map((s) => (
                <option key={s} value={s}>
                  {STAGE_LABEL[s]}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="grid gap-1">
            <Label htmlFor="f-crit" className="text-xs text-muted-foreground">
              Criterion
            </Label>
            <NativeSelect id="f-crit" value={criterionId} onChange={(e) => setCriterionId(e.target.value)} className="max-w-64">
              <option value="">Any criterion</option>
              {role.criteria.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.kind === "must" ? "Must: " : "Nice: "}
                  {c.text}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="grid gap-1">
            <Label htmlFor="f-ev" className="text-xs text-muted-foreground">
              Evidence
            </Label>
            <NativeSelect
              id="f-ev"
              value={evStatus}
              disabled={!criterionId}
              onChange={(e) => setEvStatus(e.target.value as EvidenceStatus | "")}
            >
              <option value="">Any status</option>
              {(Object.keys(EVIDENCE_LABEL) as EvidenceStatus[]).map((s) => (
                <option key={s} value={s}>
                  {EVIDENCE_LABEL[s]}
                </option>
              ))}
            </NativeSelect>
          </div>
          {filtered && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setStage("");
                setCriterionId("");
                setEvStatus("");
              }}
            >
              Clear filters
            </Button>
          )}
        </fieldset>
        <Button onClick={() => analyseAll.mutate()} disabled={analyseAll.isPending || noCriteria || !q.data?.length}>
          {analyseAll.isPending ? <Loader2 aria-hidden className="animate-spin" /> : <Play aria-hidden />}
          Analyse all
        </Button>
      </div>
      {noCriteria && (
        <p className="text-sm text-warning">Add at least one criterion on the Criteria tab before analysing candidates.</p>
      )}

      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isPending && <LoadingBlock />}
      {q.data?.length === 0 && (
        <EmptyState
          icon={Users}
          title={filtered ? "No candidates match these filters" : "No candidates yet"}
          description={filtered ? "Try a different filter." : "Upload PDF or DOCX resumes above to add candidates to this role."}
        />
      )}
      {q.data && q.data.length > 0 && (
        <div className="overflow-x-auto rounded-xl border bg-card">
          <Table>
            <caption className="sr-only">
              Candidates in upload order. The list is never sorted by a score.
            </caption>
            <TableHeader>
              <TableRow>
                <TableHead>Candidate</TableHead>
                <TableHead>Stage</TableHead>
                <TableHead>Must-have evidence</TableHead>
                <TableHead>Last analysis</TableHead>
                <TableHead>Uploaded</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {q.data.map((c) => (
                <TableRow key={c.id}>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Link href={`/candidates/${c.id}`} className="font-medium hover:underline">
                        {c.display_name ?? "Unnamed candidate"}
                      </Link>
                      {c.is_synthetic && <SyntheticBadge />}
                    </div>
                  </TableCell>
                  <TableCell>
                    <StageBadge stage={c.stage} />
                  </TableCell>
                  <TableCell>
                    <CoverageBar coverage={c.coverage} />
                  </TableCell>
                  <TableCell>
                    {c.last_run_status ? <RunBadge status={c.last_run_status} /> : <span className="text-xs text-muted-foreground">Never run</span>}
                  </TableCell>
                  <TableCell className="text-muted-foreground">{formatDate(c.created_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      <p className="text-xs text-muted-foreground">
        Listed in upload order. RecruitRight shows evidence for each requirement; it does not score, rank or reject candidates.
      </p>
    </div>
  );
}

function DescriptionPanel({ role }: { role: RoleDetail }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(role.title);
  const [desc, setDesc] = useState(role.description);
  const save = useMutation({
    mutationFn: () => api.updateRole(role.id, { title: title.trim(), description: desc.trim() }),
    onSuccess: (r) => {
      qc.setQueryData(["role", role.id], r);
      qc.invalidateQueries({ queryKey: ["roles"] });
      setEditing(false);
      toast.success("Role updated. Re-extract criteria if the requirements changed.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (!editing)
    return (
      <div className="rounded-xl border bg-card">
        <div className="flex items-center justify-between border-b px-4 py-3">
          <h2 className="text-sm font-semibold">Job description</h2>
          <Button variant="outline" size="sm" onClick={() => setEditing(true)}>
            <Pencil aria-hidden /> Edit
          </Button>
        </div>
        <pre className="max-h-[60vh] overflow-auto px-4 py-3 font-sans text-sm leading-relaxed whitespace-pre-wrap">{role.description}</pre>
      </div>
    );
  return (
    <form
      className="space-y-4 rounded-xl border bg-card p-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (title.trim().length >= 2 && desc.trim().length >= 20) save.mutate();
        else toast.error("Title needs 2+ characters and description 20+ characters.");
      }}
    >
      <div className="grid gap-1.5">
        <Label htmlFor="r-title">Title</Label>
        <Input id="r-title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
      </div>
      <div className="grid gap-1.5">
        <Label htmlFor="r-desc">Job description</Label>
        <Textarea id="r-desc" rows={16} value={desc} maxLength={20000} onChange={(e) => setDesc(e.target.value)} className="font-mono text-[13px]" />
      </div>
      <div className="flex gap-2">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending && <Loader2 aria-hidden className="animate-spin" />} Save
        </Button>
        <Button type="button" variant="ghost" onClick={() => setEditing(false)}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

export function RoleView() {
  const { roleId } = useParams<{ roleId: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const qc = useQueryClient();
  const tabParam = searchParams.get("tab");
  const tab: Tab = (TABS as readonly string[]).includes(tabParam ?? "") ? (tabParam as Tab) : "candidates";

  const q = useQuery({ queryKey: ["role", roleId], queryFn: () => api.role(roleId) });

  const toggleStatus = useMutation({
    mutationFn: (status: "open" | "closed") => api.updateRole(roleId, { status }),
    onSuccess: (r) => {
      qc.setQueryData(["role", roleId], r);
      qc.invalidateQueries({ queryKey: ["roles"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (q.isPending) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} title="Could not load this role" />;
  const role = q.data;

  return (
    <>
      <PageHeader
        eyebrow={
          <Link href="/roles" className="hover:underline">
            Roles
          </Link>
        }
        title={
          <span className="flex flex-wrap items-center gap-2">
            {role.title}
            {role.is_synthetic && <SyntheticBadge />}
            <Pill tone={role.status === "open" ? "success" : "neutral"}>{role.status === "open" ? "Open" : "Closed"}</Pill>
          </span>
        }
        description={`${role.must_count} must-have and ${role.nice_count} nice-to-have criteria · ${role.candidate_count} candidate(s)`}
        actions={
          <>
            <Button
              variant="outline"
              size="sm"
              disabled={toggleStatus.isPending}
              onClick={() => toggleStatus.mutate(role.status === "open" ? "closed" : "open")}
            >
              {role.status === "open" ? "Close role" : "Reopen role"}
            </Button>
            <ConfirmDialog
              trigger={
                <Button variant="ghost" size="sm" aria-label="Delete role">
                  <Trash2 aria-hidden /> Delete
                </Button>
              }
              title={`Delete “${role.title}”?`}
              description="This permanently deletes the role, its criteria, every candidate, their resumes, evidence, questions and drafts."
              confirmLabel="Delete role"
              destructive
              onConfirm={async () => {
                try {
                  await api.deleteRole(roleId);
                  qc.invalidateQueries();
                  toast.success("Role deleted.");
                  router.push("/roles");
                } catch (e) {
                  toast.error(errorMessage(e));
                  throw e;
                }
              }}
            />
          </>
        }
      />
      <Tabs value={tab} onValueChange={(v) => router.replace(`${pathname}?tab=${v}`, { scroll: false })}>
        <TabsList>
          <TabsTrigger value="candidates">Candidates</TabsTrigger>
          <TabsTrigger value="criteria">Criteria ({role.criteria.length})</TabsTrigger>
          <TabsTrigger value="description">Job description</TabsTrigger>
        </TabsList>
        <TabsContent value="candidates" className="pt-4">
          <CandidatesPanel role={role} />
        </TabsContent>
        <TabsContent value="criteria" className="pt-4">
          <CriteriaEditor role={role} />
        </TabsContent>
        <TabsContent value="description" className="pt-4">
          <DescriptionPanel role={role} />
        </TabsContent>
      </Tabs>
    </>
  );
}
