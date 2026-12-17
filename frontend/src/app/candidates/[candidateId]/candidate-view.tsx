"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Pencil, Play, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { NativeSelect } from "@/components/native-select";
import { ErrorState, PageHeader, PageSkeleton } from "@/components/states";
import { CoverageBar, RunBadge, SyntheticBadge } from "@/components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, errorMessage } from "@/lib/api";
import { STAGE_LABEL } from "@/lib/format";
import type { CandidateDetail, SourceSpan, Stage } from "@/lib/types";
import { EmailPanel } from "./email-panel";
import { EvidencePanel } from "./evidence-panel";
import { ProfilePanel } from "./profile-panel";
import { QuestionsPanel } from "./questions-panel";
import { ResumeViewer } from "./resume-viewer";
import { TracePanel } from "./trace-panel";

const TABS = ["evidence", "profile", "questions", "email", "trace"] as const;
type Tab = (typeof TABS)[number];

function EmailField({ cand }: { cand: CandidateDetail }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(cand.email ?? "");
  const valid = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value.trim());
  const save = useMutation({
    mutationFn: () => api.updateCandidate(cand.id, { email: value.trim() }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["candidate", cand.id] });
      setEditing(false);
      toast.success("Email updated. Any approval on open drafts was revoked so the new recipient can be reviewed.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  if (!editing)
    return (
      <span className="inline-flex items-center gap-1">
        {cand.email ?? <span className="italic">no email on file</span>}
        <Button variant="ghost" size="icon-xs" aria-label="Edit email" onClick={() => setEditing(true)}>
          <Pencil aria-hidden />
        </Button>
      </span>
    );
  return (
    <form
      className="inline-flex items-center gap-1.5"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) save.mutate();
      }}
    >
      <Label htmlFor="cand-email" className="sr-only">
        Candidate email
      </Label>
      <Input id="cand-email" type="email" value={value} onChange={(e) => setValue(e.target.value)} className="h-7 w-56" aria-invalid={!valid} />
      <Button size="sm" type="submit" disabled={!valid || save.isPending}>
        Save
      </Button>
      <Button size="sm" variant="ghost" type="button" onClick={() => setEditing(false)}>
        Cancel
      </Button>
    </form>
  );
}

export function CandidateView() {
  const { candidateId } = useParams<{ candidateId: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const qc = useQueryClient();
  const tabParam = searchParams.get("tab");
  const tab: Tab = (TABS as readonly string[]).includes(tabParam ?? "") ? (tabParam as Tab) : "evidence";
  const [activeSpan, setActiveSpan] = useState<SourceSpan | null>(null);

  const q = useQuery({
    queryKey: ["candidate", candidateId],
    queryFn: () => api.candidate(candidateId),
    refetchInterval: (query) => {
      const s = query.state.data?.runs[0]?.status;
      return s === "queued" || s === "running" ? 1200 : false;
    },
  });
  const roleQ = useQuery({
    queryKey: ["role", q.data?.role_id],
    queryFn: () => api.role(q.data!.role_id),
    enabled: !!q.data?.role_id,
  });

  const analyse = useMutation({
    mutationFn: () => api.analyzeCandidate(candidateId),
    onSuccess: () => {
      toast.success("Analysis started.");
      qc.invalidateQueries({ queryKey: ["candidate", candidateId] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const stage = useMutation({
    mutationFn: (s: Stage) => api.updateCandidate(candidateId, { stage: s }),
    onSuccess: (_, s) => {
      toast.success(`Stage set to ${STAGE_LABEL[s]}.`);
      qc.invalidateQueries({ queryKey: ["candidate", candidateId] });
      qc.invalidateQueries({ queryKey: ["candidates"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const spans = useMemo(() => q.data?.evidence.flatMap((e) => e.evidence) ?? [], [q.data]);

  if (q.isPending) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} title="Could not load this candidate" />;
  const cand = q.data;
  const latestRun = cand.runs[0];
  const running = latestRun?.status === "queued" || latestRun?.status === "running";
  const criteria = roleQ.data?.criteria ?? [];
  const openDrafts = cand.drafts.filter((d) => d.status === "draft" || d.status === "approved").length;

  function selectSpan(s: SourceSpan) {
    setActiveSpan(s);
  }

  return (
    <>
      <PageHeader
        eyebrow={
          <span>
            <Link href="/roles" className="hover:underline">
              Roles
            </Link>{" "}
            /{" "}
            <Link href={`/roles/${cand.role_id}`} className="hover:underline">
              {cand.role_title}
            </Link>
          </span>
        }
        title={
          <span className="flex flex-wrap items-center gap-2">
            {cand.display_name ?? "Unnamed candidate"}
            {cand.is_synthetic && <SyntheticBadge />}
          </span>
        }
        description={
          <span className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <EmailField key={cand.email ?? ""} cand={cand} />
            <CoverageBar coverage={cand.coverage} />
            {latestRun && <RunBadge status={latestRun.status} />}
          </span>
        }
        actions={
          <>
            <div className="flex items-center gap-2">
              <Label htmlFor="stage" className="text-sm text-muted-foreground">
                Stage
              </Label>
              <NativeSelect id="stage" value={cand.stage} disabled={stage.isPending} onChange={(e) => stage.mutate(e.target.value as Stage)}>
                {(Object.keys(STAGE_LABEL) as Stage[]).map((s) => (
                  <option key={s} value={s}>
                    {STAGE_LABEL[s]}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <Button onClick={() => analyse.mutate()} disabled={running || analyse.isPending || criteria.length === 0}>
              {running || analyse.isPending ? <Loader2 aria-hidden className="animate-spin" /> : <Play aria-hidden />}
              {running ? "Analysing…" : latestRun ? "Re-analyse" : "Analyse"}
            </Button>
            <ConfirmDialog
              trigger={
                <Button variant="ghost" size="icon" aria-label="Delete candidate">
                  <Trash2 aria-hidden />
                </Button>
              }
              title="Delete this candidate?"
              description="This permanently deletes the resume file, extracted text, evidence, questions, drafts and run history for this candidate."
              confirmLabel="Delete candidate"
              destructive
              onConfirm={async () => {
                try {
                  await api.deleteCandidate(candidateId);
                  qc.invalidateQueries();
                  toast.success("Candidate and their data deleted.");
                  router.push(`/roles/${cand.role_id}`);
                } catch (e) {
                  toast.error(errorMessage(e));
                  throw e;
                }
              }}
            />
          </>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,0.85fr)]">
        <Tabs value={tab} onValueChange={(v) => router.replace(`${pathname}?tab=${v}`, { scroll: false })} className="min-w-0">
          <div className="overflow-x-auto">
            <TabsList>
              <TabsTrigger value="evidence">Evidence</TabsTrigger>
              <TabsTrigger value="profile">Profile</TabsTrigger>
              <TabsTrigger value="questions">Questions ({cand.questions.length})</TabsTrigger>
              <TabsTrigger value="email">Email{openDrafts ? ` (${openDrafts})` : ""}</TabsTrigger>
              <TabsTrigger value="trace">Run trace</TabsTrigger>
            </TabsList>
          </div>
          <TabsContent value="evidence" className="pt-4">
            <EvidencePanel criteria={criteria} evidence={cand.evidence} activeSpan={activeSpan} onSelect={selectSpan} />
          </TabsContent>
          <TabsContent value="profile" className="pt-4">
            <ProfilePanel profile={cand.profile} onSelect={selectSpan} />
          </TabsContent>
          <TabsContent value="questions" className="pt-4">
            <QuestionsPanel candidateId={cand.id} questions={cand.questions} criteria={criteria} />
          </TabsContent>
          <TabsContent value="email" className="pt-4">
            <EmailPanel drafts={cand.drafts} onChanged={() => qc.invalidateQueries({ queryKey: ["candidate", candidateId] })} />
          </TabsContent>
          <TabsContent value="trace" className="pt-4">
            <TracePanel runs={cand.runs} />
          </TabsContent>
        </Tabs>
        <div className="xl:sticky xl:top-6 xl:self-start">
          <ResumeViewer
            candidateId={cand.id}
            document={cand.document}
            spans={activeSpan && !spans.some((s) => s.start === activeSpan.start) ? [...spans, activeSpan] : spans}
            active={activeSpan}
          />
        </div>
      </div>
    </>
  );
}
