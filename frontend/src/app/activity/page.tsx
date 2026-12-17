import type { Metadata } from "next";
import { ClientGate } from "@/components/client-gate";
import { PageSkeleton } from "@/components/states";
import { ActivityView } from "./activity-view";

export const metadata: Metadata = { title: "Activity" };

export default function Page() {
  return (
    <ClientGate fallback={<PageSkeleton />}>
      <ActivityView />
    </ClientGate>
  );
}
