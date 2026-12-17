import type { Metadata } from "next";
import { ClientGate } from "@/components/client-gate";
import { PageSkeleton } from "@/components/states";
import { CandidateView } from "./candidate-view";

export const metadata: Metadata = { title: "Candidate" };

export default function Page() {
  return (
    <ClientGate fallback={<PageSkeleton />}>
      <CandidateView />
    </ClientGate>
  );
}
