"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Database, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api";

type SeedResult = { roles: { role_id: string; title: string; skipped?: boolean }[] };

export function SeedDemoButton({ variant = "default" }: { variant?: "default" | "outline" }) {
  const qc = useQueryClient();
  const router = useRouter();
  const seed = useMutation({
    mutationFn: async () => (await api.seedDemo()) as SeedResult,
    onSuccess: (res) => {
      qc.invalidateQueries();
      const fresh = res.roles.filter((r) => !r.skipped).length;
      toast.success(fresh ? `Loaded ${fresh} synthetic role(s) with fictional resumes.` : "Demo data is already loaded.");
      if (res.roles[0]) router.push(`/roles/${res.roles[0].role_id}`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Button variant={variant} onClick={() => seed.mutate()} disabled={seed.isPending}>
      {seed.isPending ? <Loader2 aria-hidden className="animate-spin" /> : <Database aria-hidden />}
      {seed.isPending ? "Loading demo data…" : "Load demo data"}
    </Button>
  );
}
