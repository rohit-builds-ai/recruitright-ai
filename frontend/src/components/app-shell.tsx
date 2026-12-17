"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity, Briefcase, FlaskConical, LayoutDashboard, Mail, Menu, Settings, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useState } from "react";
import { cn } from "cn";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { api } from "@/lib/api";
import { useHydrated } from "./client-gate";

const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/roles", label: "Roles", icon: Briefcase },
  { href: "/approvals", label: "Approvals", icon: Mail },
  { href: "/activity", label: "Activity", icon: Activity },
  { href: "/settings", label: "Settings", icon: Settings },
];

function isActive(pathname: string, href: string) {
  if (href === "/") return pathname === "/";
  if (href === "/roles") return pathname.startsWith("/roles") || pathname.startsWith("/candidates");
  return pathname.startsWith(href);
}

function NavLinks({ onNavigate, pathname }: { onNavigate?: () => void; pathname: string | null }) {
  return (
    <ul className="space-y-0.5">
      {NAV.map(({ href, label, icon: Icon }) => {
        const active = pathname !== null && isActive(pathname, href);
        return (
          <li key={href}>
            <Link
              href={href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
                active && "bg-sidebar-accent text-sidebar-accent-foreground",
              )}
            >
              <Icon aria-hidden className="size-4" />
              {label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function ActiveNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return <NavLinks onNavigate={onNavigate} pathname={pathname} />;
}

function Nav({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Main">
      <Suspense fallback={<NavLinks pathname={null} />}>
        <ActiveNav onNavigate={onNavigate} />
      </Suspense>
    </nav>
  );
}

function Brand() {
  return (
    <Link href="/" className="flex items-center gap-2 rounded-md px-1 py-1">
      <span className="grid size-7 place-items-center rounded-md bg-primary text-primary-foreground">
        <ShieldCheck aria-hidden className="size-4" />
      </span>
      <span className="text-sm font-semibold tracking-tight">RecruitRight AI</span>
    </Link>
  );
}

export function ProviderIndicator() {
  const hydrated = useHydrated();
  const { data, isError } = useQuery({ queryKey: ["status"], queryFn: api.status, staleTime: 60_000 });
  if (!hydrated) return <span className="text-xs text-muted-foreground">Checking provider…</span>;
  if (isError)
    return (
      <span className="flex items-center gap-1.5 text-xs text-danger">
        <span aria-hidden className="size-2 rounded-full bg-danger" /> API unreachable
      </span>
    );
  if (!data) return <span className="text-xs text-muted-foreground">Checking provider…</span>;
  const demo = data.provider.is_demo;
  return (
    <Link
      href="/settings"
      className="flex items-center gap-1.5 rounded-md text-xs text-muted-foreground hover:text-foreground"
      title={demo ? "Deterministic rules engine. No model calls, no API key needed." : `Model: ${data.provider.model}`}
    >
      {demo ? <FlaskConical aria-hidden className="size-3.5 text-warning" /> : <span aria-hidden className="size-2 rounded-full bg-success" />}
      {demo ? "Demo provider (no AI calls)" : `Anthropic · ${data.provider.model}`}
    </Link>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="flex min-h-dvh">
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-background px-3 py-2 text-sm focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Skip to content
      </a>
      <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r bg-sidebar px-3 py-4 lg:flex">
        <div className="mb-6 px-1">
          <Brand />
        </div>
        <Nav />
        <div className="mt-auto space-y-3 border-t px-1 pt-4">
          <ProviderIndicator />
          <p className="text-xs leading-relaxed text-muted-foreground">
            Decision support only. A recruiter makes every hiring decision.
          </p>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b bg-background/90 px-4 backdrop-blur lg:hidden">
          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger render={<Button variant="ghost" size="icon" aria-label="Open navigation" />}>
              <Menu aria-hidden />
            </SheetTrigger>
            <SheetContent side="left" className="w-72 p-4">
              <SheetTitle className="mb-4">
                <Brand />
              </SheetTitle>
              <Nav onNavigate={() => setOpen(false)} />
              <div className="mt-6 border-t pt-4">
                <ProviderIndicator />
              </div>
            </SheetContent>
          </Sheet>
          <Brand />
        </header>
        <main id="main" className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {children}
        </main>
      </div>
    </div>
  );
}
