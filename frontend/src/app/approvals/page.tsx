import type { Metadata } from "next";
import { ClientGate } from "@/components/client-gate";
import { PageSkeleton } from "@/components/states";
import { ApprovalsView } from "./approvals-view";

export const metadata: Metadata = { title: "Approvals" };

export default function Page() {
  return (
    <ClientGate fallback={<PageSkeleton />}>
      <ApprovalsView />
    </ClientGate>
  );
}
