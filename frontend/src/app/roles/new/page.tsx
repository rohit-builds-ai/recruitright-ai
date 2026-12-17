import type { Metadata } from "next";
import { ClientGate } from "@/components/client-gate";
import { PageSkeleton } from "@/components/states";
import { NewRoleForm } from "./new-role-form";

export const metadata: Metadata = { title: "New role" };

export default function Page() {
  return (
    <ClientGate fallback={<PageSkeleton />}>
      <NewRoleForm />
    </ClientGate>
  );
}
