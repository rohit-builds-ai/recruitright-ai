"use client";

import { useQuery } from "@tanstack/react-query";
import { Briefcase, Plus } from "lucide-react";
import Link from "next/link";
import { SeedDemoButton } from "@/components/seed-button";
import { EmptyState, ErrorState, LoadingBlock, PageHeader } from "@/components/states";
import { Pill, SyntheticBadge } from "@/components/status";
import { buttonVariants } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";

export function RolesView() {
  const q = useQuery({ queryKey: ["roles"], queryFn: api.roles });

  return (
    <>
      <PageHeader
        title="Roles"
        description="Each role holds its job description, the criteria extracted from it, and the candidates who applied."
        actions={
          <>
            {q.data && q.data.length > 0 && <SeedDemoButton variant="outline" />}
            <Link href="/roles/new" className={buttonVariants()}>
              <Plus aria-hidden /> New role
            </Link>
          </>
        }
      />
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isPending && <LoadingBlock />}
      {q.data?.length === 0 && (
        <EmptyState
          icon={Briefcase}
          title="No roles yet"
          description="Paste a job description to extract must-have and nice-to-have criteria, or load the synthetic demo."
          action={
            <div className="flex flex-wrap justify-center gap-2">
              <Link href="/roles/new" className={buttonVariants()}>
                <Plus aria-hidden /> New role
              </Link>
              <SeedDemoButton variant="outline" />
            </div>
          }
        />
      )}
      {q.data && q.data.length > 0 && (
        <div className="overflow-x-auto rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Role</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Must-have</TableHead>
                <TableHead className="text-right">Nice-to-have</TableHead>
                <TableHead className="text-right">Candidates</TableHead>
                <TableHead>Created</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {q.data.map((r) => (
                <TableRow key={r.id}>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Link href={`/roles/${r.id}`} className="font-medium hover:underline">
                        {r.title}
                      </Link>
                      {r.is_synthetic && <SyntheticBadge />}
                    </div>
                  </TableCell>
                  <TableCell>
                    <Pill tone={r.status === "open" ? "success" : "neutral"}>{r.status === "open" ? "Open" : "Closed"}</Pill>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{r.must_count}</TableCell>
                  <TableCell className="text-right tabular-nums">{r.nice_count}</TableCell>
                  <TableCell className="text-right tabular-nums">{r.candidate_count}</TableCell>
                  <TableCell className="text-muted-foreground">{formatDate(r.created_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </>
  );
}
