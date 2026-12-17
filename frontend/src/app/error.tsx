"use client";

import { ErrorState } from "@/components/states";

export default function Error({ error, retry }: { error: Error & { digest?: string }; retry: () => void }) {
  return <ErrorState error={error} onRetry={retry} title="This page hit an unexpected error" />;
}
