"use client";

import { useQuery } from "@tanstack/react-query";
import { History } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { NativeSelect } from "@/components/native-select";
import { EmptyState, ErrorState, LoadingBlock, PageHeader } from "@/components/states";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";
import { actionLabel, formatDateTime } from "@/lib/format";
import type { AuditEvent } from "@/lib/types";

const FILTERS = [
  ["", "All actions"],
  ["run.", "Analysis runs"],
  ["draft.", "Drafts and approvals"],
  ["email.", "Emails sent"],
  ["resume.", "Resume uploads"],
  ["candidate.", "Candidate changes"],
  ["criteri", "Criteria changes"],
  ["role.", "Role changes"],
] as const;

function entityLink(a: AuditEvent): string | null {
  if (!a.entity_id) return null;
  if (a.entity_type === "candidate") return `/candidates/${a.entity_id}`;
  if (a.entity_type === "role") return `/roles/${a.entity_id}`;
  const cid = a.detail?.candidate_id;
  if (typeof cid === "string") return `/candidates/${cid}${a.entity_type === "run" ? "?tab=trace" : a.entity_type === "email_draft" ? "?tab=email" : ""}`;
  return null;
}

export function ActivityView() {
  const [action, setAction] = useState("");
  const q = useQuery({ queryKey: ["activity", action], queryFn: () => api.activity(action || undefined), refetchInterval: 20_000 });
  return (
    <>
      <PageHeader
        title="Activity"
        description="Audit log of recruiter and system actions. Entries record what happened and to which record; they never store resume text or email bodies."
      />
      <div className="mb-4 grid w-fit gap-1">
        <Label htmlFor="act-filter" className="text-xs text-muted-foreground">
          Show
        </Label>
        <NativeSelect id="act-filter" value={action} onChange={(e) => setAction(e.target.value)}>
          {FILTERS.map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </NativeSelect>
      </div>
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isPending && <LoadingBlock rows={8} />}
      {q.data?.length === 0 && <EmptyState icon={History} title="No activity recorded" />}
      {q.data && q.data.length > 0 && (
        <div className="overflow-x-auto rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>When</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>Actor</TableHead>
                <TableHead>Details</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {q.data.map((a) => {
                const href = entityLink(a);
                const details = Object.entries(a.detail ?? {})
                  .filter(([k]) => k !== "candidate_id")
                  .map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`)
                  .join(" · ");
                return (
                  <TableRow key={a.id}>
                    <TableCell className="whitespace-nowrap text-muted-foreground">
                      <time dateTime={a.created_at}>{formatDateTime(a.created_at)}</time>
                    </TableCell>
                    <TableCell className="font-medium">
                      {href ? (
                        <Link href={href} className="hover:underline">
                          {actionLabel(a.action)}
                        </Link>
                      ) : (
                        actionLabel(a.action)
                      )}
                    </TableCell>
                    <TableCell className="text-muted-foreground">{a.actor}</TableCell>
                    <TableCell className="max-w-md truncate font-mono text-xs text-muted-foreground" title={details}>
                      {details}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>
      )}
    </>
  );
}
