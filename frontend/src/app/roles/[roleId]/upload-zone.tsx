"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CircleCheck, CircleX, FileUp, Loader2 } from "lucide-react";
import Link from "next/link";
import { useId, useRef, useState } from "react";
import { cn } from "cn";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api";
import type { UploadResult } from "@/lib/types";

const ACCEPT = ".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document";
const MAX_FILES = 25;

export function UploadZone({ roleId, maxMb }: { roleId: string; maxMb?: number }) {
  const qc = useQueryClient();
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [results, setResults] = useState<UploadResult[]>([]);

  const upload = useMutation({
    mutationFn: (files: File[]) => api.upload(roleId, files),
    onSuccess: ({ results }) => {
      setResults(results);
      qc.invalidateQueries({ queryKey: ["candidates", roleId] });
      qc.invalidateQueries({ queryKey: ["role", roleId] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      const ok = results.filter((r) => r.ok).length;
      const bad = results.length - ok;
      if (ok) toast.success(`${ok} resume(s) added.${bad ? ` ${bad} could not be processed.` : ""}`);
      else toast.error("No resumes could be processed. See details below.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  function handle(list: FileList | null) {
    if (!list || list.length === 0) return;
    const files = Array.from(list);
    if (files.length > MAX_FILES) {
      toast.error(`Upload at most ${MAX_FILES} files at a time.`);
      return;
    }
    upload.mutate(files);
  }

  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handle(e.dataTransfer.files);
        }}
        className={cn(
          "flex flex-col items-center gap-2 rounded-xl border border-dashed px-4 py-6 text-center transition-colors",
          dragging ? "border-primary bg-info-soft" : "bg-muted/30",
        )}
      >
        <FileUp aria-hidden className="size-5 text-muted-foreground" />
        <p className="text-sm">
          <span className="font-medium">Drop resumes here</span> or{" "}
          <label htmlFor={inputId} className="cursor-pointer font-medium text-primary underline-offset-4 hover:underline">
            browse files
          </label>
        </p>
        <p className="text-xs text-muted-foreground">
          PDF or DOCX · up to {maxMb ?? 10} MB each · up to {MAX_FILES} files. Scanned image-only PDFs are rejected with a clear
          message.
        </p>
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept={ACCEPT}
          multiple
          className="sr-only"
          onChange={(e) => {
            handle(e.target.files);
            e.target.value = "";
          }}
        />
        {upload.isPending && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
            <Loader2 aria-hidden className="size-4 animate-spin" /> Uploading and extracting text…
          </p>
        )}
      </div>
      {results.length > 0 && (
        <div className="rounded-xl border bg-card" role="status" aria-live="polite">
          <div className="flex items-center justify-between border-b px-3 py-2">
            <h3 className="text-sm font-medium">Last upload</h3>
            <Button variant="ghost" size="xs" onClick={() => setResults([])}>
              Dismiss
            </Button>
          </div>
          <ul className="divide-y text-sm">
            {results.map((r, i) => (
              <li key={`${r.filename}-${i}`} className="flex items-start gap-2 px-3 py-2">
                {r.ok ? (
                  <CircleCheck aria-label="Added" className="mt-0.5 size-4 shrink-0 text-success" />
                ) : (
                  <CircleX aria-label="Rejected" className="mt-0.5 size-4 shrink-0 text-danger" />
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-x-2">
                    <span className="truncate font-medium">{r.filename}</span>
                    {r.ok && r.candidate_id && (
                      <Link href={`/candidates/${r.candidate_id}`} className="text-xs text-primary hover:underline">
                        Open
                      </Link>
                    )}
                  </div>
                  {r.message && <p className="text-xs text-muted-foreground">{r.message}</p>}
                  {r.warnings.map((w) => (
                    <p key={w} className="text-xs text-warning">
                      {w}
                    </p>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
