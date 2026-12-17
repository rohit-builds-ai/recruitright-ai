import type { Metadata } from "next";
import { ClientGate } from "@/components/client-gate";
import { PageSkeleton } from "@/components/states";
import { RolesView } from "./roles-view";

export const metadata: Metadata = { title: "Roles" };

export default function Page() {
  return (
    <ClientGate fallback={<PageSkeleton />}>
      <RolesView />
    </ClientGate>
  );
}
