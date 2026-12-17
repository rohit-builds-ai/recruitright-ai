"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api, ApiError, errorMessage } from "@/lib/api";

export function NewRoleForm() {
  const router = useRouter();
  const qc = useQueryClient();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [extract, setExtract] = useState(true);
  const [touched, setTouched] = useState(false);

  const titleError = title.trim().length < 2 ? "Enter a role title (at least 2 characters)." : null;
  const descError = description.trim().length < 20 ? "Paste the job description (at least 20 characters)." : null;

  const create = useMutation({
    mutationFn: () => api.createRole({ title: title.trim(), description: description.trim(), extract_criteria: extract }),
    onSuccess: (role) => {
      qc.invalidateQueries({ queryKey: ["roles"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(
        role.criteria.length
          ? `Role created with ${role.criteria.length} extracted criteria. Review them before analysing candidates.`
          : "Role created. No criteria were extracted; add them by hand.",
      );
      router.push(`/roles/${role.id}?tab=criteria`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const fieldErrors = create.error instanceof ApiError && create.error.status === 422;

  return (
    <div className="max-w-3xl">
      <PageHeader
        eyebrow={
          <Link href="/roles" className="hover:underline">
            Roles
          </Link>
        }
        title="New role"
        description="Criteria are extracted from the job description. You can edit, add or remove any of them afterwards."
      />
      <form
        noValidate
        className="space-y-6 rounded-xl border bg-card p-5"
        onSubmit={(e) => {
          e.preventDefault();
          setTouched(true);
          if (!titleError && !descError) create.mutate();
        }}
      >
        <div className="space-y-2">
          <Label htmlFor="title">Role title</Label>
          <Input
            id="title"
            value={title}
            maxLength={200}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Senior Backend Engineer"
            aria-invalid={touched && !!titleError}
            aria-describedby={touched && titleError ? "title-error" : undefined}
          />
          {touched && titleError && (
            <p id="title-error" className="text-xs text-danger">
              {titleError}
            </p>
          )}
        </div>
        <div className="space-y-2">
          <Label htmlFor="description">Job description</Label>
          <Textarea
            id="description"
            value={description}
            maxLength={20000}
            onChange={(e) => setDescription(e.target.value)}
            rows={14}
            placeholder={"Requirements\n- 5+ years of Python\n- Experience with PostgreSQL\n\nNice to have\n- Kubernetes"}
            className="font-mono text-[13px]"
            aria-invalid={touched && !!descError}
            aria-describedby={touched && descError ? "description-error description-help" : "description-help"}
          />
          <p id="description-help" className="text-xs text-muted-foreground">
            Headings like “Requirements” and “Nice to have” help the extractor tell must-haves from preferences. Vague or
            proxy terms (for example “culture fit” or “digital native”) are flagged for review.
          </p>
          {touched && descError && (
            <p id="description-error" className="text-xs text-danger">
              {descError}
            </p>
          )}
        </div>
        <label className="flex items-start gap-2.5 text-sm">
          <Checkbox checked={extract} onCheckedChange={(v) => setExtract(v === true)} className="mt-0.5" />
          <span>
            Extract criteria now
            <span className="block text-xs text-muted-foreground">You can also run extraction later from the role page.</span>
          </span>
        </label>
        {fieldErrors && <p className="text-sm text-danger">{errorMessage(create.error)}</p>}
        <div className="flex items-center gap-2">
          <Button type="submit" disabled={create.isPending}>
            {create.isPending && <Loader2 aria-hidden className="animate-spin" />}
            {create.isPending ? "Creating…" : "Create role"}
          </Button>
          <Link href="/roles" className={buttonVariants({ variant: "ghost" })}>
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
