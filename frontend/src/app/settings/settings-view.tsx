"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, KeyRound } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { SeedDemoButton } from "@/components/seed-button";
import { ErrorState, LoadingBlock, PageHeader, Section } from "@/components/states";
import { Pill } from "@/components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, errorMessage, getToken, setToken } from "@/lib/api";

const PROVIDER_NAME: Record<string, string> = { anthropic: "Anthropic", openrouter: "OpenRouter", groq: "Groq" };

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-1 gap-1 py-2.5 sm:grid-cols-[14rem_1fr]">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

function TokenForm() {
  const qc = useQueryClient();
  const [value, setValue] = useState("");
  // Rendered only after hydration (see ClientGate), so reading sessionStorage here is safe.
  const [hasToken, setHasToken] = useState(() => !!getToken());
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        setToken(value.trim() || null);
        setHasToken(!!value.trim());
        setValue("");
        qc.invalidateQueries();
        toast.success(value.trim() ? "Token saved for this browser tab." : "Token cleared.");
      }}
    >
      <div className="grid gap-1.5">
        <Label htmlFor="api-token">API token</Label>
        <Input
          id="api-token"
          type="password"
          autoComplete="off"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder={hasToken ? "•••••••• (saved)" : "Paste API_TOKEN"}
          className="w-72"
        />
      </div>
      <Button type="submit" variant="outline">
        <KeyRound aria-hidden /> {value.trim() ? "Save token" : "Clear token"}
      </Button>
      <p className="w-full text-xs text-muted-foreground">
        Stored in session storage for this tab only. Required when the backend runs outside demo mode.
      </p>
    </form>
  );
}

export function SettingsView() {
  const q = useQuery({ queryKey: ["status"], queryFn: api.status });
  return (
    <>
      <PageHeader title="Settings" description="Provider, limits and data handling for this deployment. Configuration lives in environment variables." />
      {q.isError && (
        <div className="mb-6 space-y-4">
          <ErrorState error={q.error} onRetry={() => q.refetch()} title="Could not read system status" />
          <Section title="Access">
            <TokenForm />
          </Section>
        </div>
      )}
      {q.isPending && <LoadingBlock rows={6} />}
      {q.data && (
        <div className="space-y-6">
          <Section
            title="AI provider"
            actions={
              q.data.provider.is_demo ? (
                <Pill tone="warning" icon={FlaskConical}>
                  Demo mode
                </Pill>
              ) : (
                <Pill tone="success">Live model</Pill>
              )
            }
          >
            <dl className="divide-y">
              <Row label="Provider">{q.data.provider.is_demo ? "Deterministic rules engine (no model calls)" : PROVIDER_NAME[q.data.provider.provider] ?? q.data.provider.provider}</Row>
              <Row label="Model / engine">
                <code className="text-xs">{q.data.provider.model}</code>
              </Row>
              <Row label="Credentials">{q.data.provider.credentials.replaceAll("_", " ")}</Row>
              <Row label="Prompt version">
                <code className="text-xs">{q.data.prompt_version}</code>
              </Row>
              <Row label="App version">{q.data.version}</Row>
            </dl>
            {q.data.provider.is_demo && (
              <p className="mt-3 text-xs text-muted-foreground">
                To use a live model, set <code>LLM_PROVIDER</code> to <code>anthropic</code>, <code>openrouter</code>{" "}
                or <code>groq</code>, plus the matching API key, in the backend environment and restart. Demo output is deterministic and clearly labelled.
              </p>
            )}
          </Section>

          <Section title="Environment and safety">
            <dl className="divide-y">
              <Row label="Environment">{q.data.app_env}</Row>
              <Row label="Database">{q.data.database}</Row>
              <Row label="Email provider">{q.data.email_provider}</Row>
              <Row label="API authentication">{q.data.auth_required ? "Bearer token required" : "Not required (demo/test mode)"}</Row>
              <Row label="Max resume size">
                {q.data.limits.max_resume_mb} MB · {q.data.limits.max_resume_pages} pages
              </Row>
              <Row label="Workflow limits">
                {q.data.limits.agent_max_steps} base steps · {q.data.limits.tool_timeout_seconds}s tool timeout ·{" "}
                {q.data.limits.tool_max_retries} retries with backoff
              </Row>
              <Row label="Retention">{q.data.retention_days} days, then candidate data can be purged</Row>
            </dl>
          </Section>

          <Section title="Access">
            <TokenForm />
          </Section>

          <Section title="Data">
            <div className="flex flex-wrap gap-2">
              {q.data.app_env !== "production" && <SeedDemoButton variant="outline" />}
              <ConfirmDialog
                trigger={<Button variant="outline">Purge expired candidates</Button>}
                title="Purge expired candidate data?"
                description={`Deletes candidates (and their resumes, evidence, questions and drafts) uploaded more than ${q.data.retention_days} days ago.`}
                confirmLabel="Purge"
                destructive
                onConfirm={async () => {
                  try {
                    const r = await api.purgeExpired();
                    toast.success(`Purged ${r.deleted_candidates} expired candidate(s).`);
                  } catch (e) {
                    toast.error(errorMessage(e));
                    throw e;
                  }
                }}
              />
            </div>
          </Section>
        </div>
      )}
    </>
  );
}
