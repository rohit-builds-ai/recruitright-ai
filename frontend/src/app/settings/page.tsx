import type { Metadata } from "next";
import { ClientGate } from "@/components/client-gate";
import { PageSkeleton } from "@/components/states";
import { SettingsView } from "./settings-view";

export const metadata: Metadata = { title: "Settings" };

export default function Page() {
  return (
    <ClientGate fallback={<PageSkeleton />}>
      <SettingsView />
    </ClientGate>
  );
}
