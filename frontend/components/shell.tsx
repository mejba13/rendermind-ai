"use client";

import { BookOpen, Film, FolderOpen, Image as Picture, LayoutDashboard, Menu, Plus, Settings, ShieldCheck, Workflow, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, Suspense, useContext, useEffect, useState } from "react";
import { SignIn } from "@/components/sign-in";
import { type Health, type ProjectRow, SIGNED_OUT } from "@/lib/api";
import { useApi } from "@/lib/use-api";

interface Studio {
  projects: ProjectRow[] | null;
  health: Health | null;
  error: string;
  reload: () => Promise<void>;
}

const StudioContext = createContext<Studio>({ projects: null, health: null, error: "", reload: async () => {} });
export const useStudio = () => useContext(StudioContext);

const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/projects", label: "Projects", icon: FolderOpen },
  { href: "/sources", label: "Sources", icon: BookOpen },
  { href: "/harness", label: "Harness", icon: Workflow },
  { href: "/videos", label: "Videos", icon: Film },
  { href: "/thumbnails", label: "Thumbnails", icon: Picture },
  { href: "/approvals", label: "Approvals", icon: ShieldCheck },
  { href: "/settings", label: "Settings", icon: Settings },
];

export const SYSTEMS: { key: Exclude<keyof Health, "free_gb">; name: string; fix: string }[] = [
  { key: "database", name: "Database", fix: "docker compose up -d" },
  { key: "temporal", name: "Workflow engine", fix: "docker compose up -d" },
  { key: "worker", name: "Production worker", fix: "scripts/dev.sh" },
  { key: "blender", name: "Blender", fix: "Install it in Applications" },
  { key: "ffmpeg", name: "FFmpeg", fix: "Install FFmpeg" },
  { key: "voice_model", name: "Voice model", fix: "scripts/setup.sh" },
];

/** `wide` always shows the words. Otherwise they appear from the xl width, and the rail shows icons only. */
function NavLinks({ path, pending, wide, onGo }: { path: string; pending: number; wide?: boolean; onGo?: () => void }) {
  return (
    <ul className="space-y-1">
      {NAV.map(({ href, label, icon: Icon }) => {
        const here = href === "/" ? path === "/" : path.startsWith(href);
        const count = href === "/approvals" ? pending : 0;
        return (
          <li key={href}>
            <Link
              href={href}
              onClick={onGo}
              title={wide ? undefined : label}
              aria-current={here ? "page" : undefined}
              className={`group relative flex min-h-11 items-center gap-3 rounded-xl px-3 font-medium text-soft transition-colors hover:bg-raised/60 hover:text-text aria-[current=page]:bg-raised aria-[current=page]:text-text ${wide ? "" : "justify-center xl:justify-start"}`}
            >
              <Icon aria-hidden className="size-5 shrink-0 group-aria-[current=page]:text-ember" />
              <span className={wide ? "" : "sr-only xl:not-sr-only"}>{label}</span>
              {count > 0 && (
                <span className={`min-w-5 rounded-full bg-amber px-1.5 text-center text-xs leading-5 font-semibold text-ink tabular-nums ${wide ? "ml-auto" : "absolute top-0.5 right-0.5 xl:static xl:ml-auto"}`}>
                  {count}
                  <span className="sr-only"> waiting for you</span>
                </span>
              )}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function SystemStatus({ health, unreachable, wide }: { health: Health | null; unreachable: boolean; wide?: boolean }) {
  const down = health ? SYSTEMS.filter((s) => !health[s.key]) : [];
  let text = "Checking systems";
  if (unreachable) text = "Studio API is offline";
  else if (down.length === 1) text = `${down[0].name} is offline`;
  else if (down.length > 1) text = `${down.length} systems are offline`;
  else if (health) text = "All systems ready";
  const dot = unreachable || down.length > 0 ? "rounded-[2px] bg-rose" : health ? "rounded-full bg-leaf" : "rounded-full border-2 border-line";
  return (
    <Link href="/settings" title={text} className={`flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm text-soft hover:text-text ${wide ? "" : "justify-center xl:justify-start"}`}>
      <span aria-hidden className={`mx-1.5 size-2.5 shrink-0 ${dot}`} />
      <span className={wide ? "" : "sr-only xl:not-sr-only"}>{text}</span>
    </Link>
  );
}

function Mark() {
  return (
    <svg viewBox="0 0 28 28" aria-hidden className="size-7 shrink-0">
      <path d="M4 6.5A2.5 2.5 0 0 1 6.5 4H14v20H6.5A2.5 2.5 0 0 1 4 21.5z" fill="var(--color-text)" />
      <path d="M16.5 6.2 25 14l-8.5 7.8z" fill="var(--color-ember)" />
    </svg>
  );
}

export function Shell({ children }: { children: React.ReactNode }) {
  const [signedOut, setSignedOut] = useState(false);
  useEffect(() => {
    const ask = () => setSignedOut(true);
    window.addEventListener(SIGNED_OUT, ask);
    return () => window.removeEventListener(SIGNED_OUT, ask);
  }, []);
  // Signing in mounts the frame again, so every screen reads its data once more.
  return signedOut ? <SignIn onDone={() => setSignedOut(false)} /> : <Frame>{children}</Frame>;
}

function Frame({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const list = useApi<ProjectRow[]>("/projects", 5000);
  const health = useApi<Health>("/health", 15000);
  const pending = list.data?.reduce((n, p) => n + (p.demo ? 0 : p.pending.length), 0) ?? 0;

  useEffect(() => {
    if (!open) return;
    const close = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [open]);

  return (
    <StudioContext value={{ projects: list.data, health: health.data, error: list.error, reload: list.reload }}>
      <a href="#content" className="sr-only rounded-xl bg-text px-4 py-3 text-ink focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50">
        Skip to content
      </a>
      <div className="md:flex md:gap-3 md:p-3">
        <aside className="panel sticky top-3 hidden h-[calc(100dvh-1.5rem)] w-[4.75rem] shrink-0 flex-col p-3 md:flex xl:w-60">
          <Link href="/" className="mb-6 flex min-h-11 items-center justify-center gap-3 rounded-xl px-2 font-display text-lg font-semibold xl:justify-start">
            <Mark />
            <span className="sr-only xl:not-sr-only">RenderMind AI</span>
          </Link>
          <nav aria-label="Main" className="min-h-0 flex-1 relative overflow-y-auto">
            <NavLinks path={path} pending={pending} />
          </nav>
          <div className="space-y-2 pt-3">
            <SystemStatus health={health.data} unreachable={!!health.error} />
            <Link href="/new" title="New production" className="button-main w-full gap-2 px-0">
              <Plus aria-hidden className="size-5" />
              <span className="sr-only xl:not-sr-only">New production</span>
            </Link>
          </div>
        </aside>

        <header className="sticky top-0 z-30 bg-ink md:hidden">
          <div className="flex h-14 items-center justify-between px-4">
            <Link href="/" className="flex items-center gap-2.5 font-display text-lg font-semibold">
              <Mark />
              RenderMind AI
            </Link>
            <button aria-expanded={open} aria-controls="menu" onClick={() => setOpen(!open)} className="relative grid size-11 cursor-pointer place-items-center rounded-xl hover:bg-raised">
              {open ? <X aria-hidden /> : <Menu aria-hidden />}
              <span className="sr-only">{open ? "Close menu" : "Open menu"}</span>
              {!open && pending > 0 && <span aria-hidden className="absolute top-2 right-2 size-2.5 rounded-full bg-amber" />}
            </button>
          </div>
          {open && (
            <nav id="menu" aria-label="Main" className="absolute inset-x-0 top-14 max-h-[calc(100dvh-3.5rem)] space-y-2 overflow-y-auto border-b border-line bg-panel p-3">
              <NavLinks path={path} pending={pending} wide onGo={() => setOpen(false)} />
              <SystemStatus health={health.data} unreachable={!!health.error} wide />
              <Link href="/new" onClick={() => setOpen(false)} className="button-main w-full gap-2">
                <Plus aria-hidden className="size-5" /> New production
              </Link>
            </nav>
          )}
        </header>

        <main id="content" tabIndex={-1} className="mx-auto w-full max-w-[90rem] min-w-0 px-4 py-5 outline-none md:py-4 lg:px-6">
          <Suspense>{children}</Suspense>
        </main>
      </div>
    </StudioContext>
  );
}
