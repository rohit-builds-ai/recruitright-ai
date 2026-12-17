"use client";

import { useQuery } from "@tanstack/react-query";
import { MailCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { DraftStatusBadge } from "@/components/draft-editor";
import { NativeSelect } from "@/components/native-select";
import { EmptyState, ErrorState, LoadingBlock, PageHeader } from "@/components/states";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import type { DraftStatus } from "@/lib/types";

export function ApprovalsView() {
  const [status, setStatus] = useState<DraftStatus | "">("draft");
  const q = useQuery({ queryKey: ["drafts", status], queryFn: () => api.drafts(status || undefined) });

  return (
    <>
      <PageHeader
        title="Approvals"
        description="Every outbound email waits here for a recruiter. Approval is tied to the exact content; any edit revokes it. Sending uses a mock provider."
      />
      <div className="mb-4 flex items-end gap-3">
        <div className="grid gap-1">
          <Label htmlFor="draft-status" className="text-xs text-muted-foreground">
            Status
          </Label>
          <NativeSelect id="draft-status" value={status} onChange={(e) => setStatus(e.target.value as DraftStatus | "")}>
            <option value="draft">Needs approval</option>
            <option value="approved">Approved, not sent</option>
            <option value="sent">Sent (mock)</option>
            <option value="discarded">Discarded</option>
            <option value="">All</option>
          </NativeSelect>
        </div>
      </div>
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isPending && <LoadingBlock />}
      {q.data?.length === 0 && (
        <EmptyState
          icon={MailCheck}
          title={status === "draft" ? "Nothing waiting for approval" : "No drafts with this status"}
          description="Drafts appear here after a candidate is analysed."
        />
      )}
      {q.data && q.data.length > 0 && (
        <div className="overflow-x-auto rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Subject</TableHead>
                <TableHead>Recipient</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Updated</TableHead>
                <TableHead>
                  <span className="sr-only">Action</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {q.data.map((d) => (
                <TableRow key={d.id}>
                  <TableCell className="max-w-80 truncate font-medium">{d.subject}</TableCell>
                  <TableCell className="text-muted-foreground">{d.to_address ?? <em>missing</em>}</TableCell>
                  <TableCell>
                    <DraftStatusBadge status={d.status} />
                  </TableCell>
                  <TableCell className="text-muted-foreground">{timeAgo(d.updated_at)}</TableCell>
                  <TableCell className="text-right">
                    <Link href={`/candidates/${d.candidate_id}?tab=email`} className="text-sm font-medium text-primary hover:underline">
                      Review
                    </Link>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </>
  );
}
