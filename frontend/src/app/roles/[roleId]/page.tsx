import type { Metadata } from "next";
import { ClientGate } from "@/components/client-gate";
import { PageSkeleton } from "@/components/states";
import { RoleView } from "./role-view";

export const metadata: Metadata = { title: "Role" };

export default function Page() {
  return (
    <ClientGate fallback={<PageSkeleton />}>
      <RoleView />
    </ClientGate>
  );
}
