"use client";

import { useSyncExternalStore } from "react";

const subscribe = () => () => {};

/** True only after hydration. The server snapshot is false, so SSR and hydration render identical HTML. */
export function useHydrated() {
  return useSyncExternalStore(subscribe, () => true, () => false);
}

/**
 * All application data is fetched in the browser. Rendering data views only after hydration prevents
 * mismatches when a shared query (for example provider status) resolves before a later Suspense boundary hydrates.
 */
export function ClientGate({ children, fallback }: { children: React.ReactNode; fallback: React.ReactNode }) {
  return useHydrated() ? children : fallback;
}
