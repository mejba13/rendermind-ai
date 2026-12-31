"use client";

import {
  PanelLeftClose,
  PanelLeftOpen,
  BookOpen,
  Film,
  FolderOpen,
  Image as Picture,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Settings,
  ShieldCheck,
  Workflow,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, Suspense, useContext, useEffect, useState } from "react";
import { Mark } from "@/components/mark";
import { SignIn } from "@/components/sign-in";
import type { Health, ProjectRow } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import { useSession } from "@/lib/use-session";

interface Studio {
  projects: ProjectRow[] | null;
  health: Health | null;
  error: string;
  reload: () => Promise<void>;
}

const StudioContext = createContext<Studio>({ projects: null, health: null, error: "", reload: async () => {} });
export const useStudio = () => useContext(StudioContext);

const NAV = [
  { href: "/", section: "Workspace", label: "Dashboard", icon: LayoutDashboard },
  { href: "/projects", label: "Projects", icon: FolderOpen },
  { href: "/sources", label: "Sources", icon: BookOpen },
  { href: "/harness", label: "Harness", icon: Workflow },
  { href: "/videos", section: "Library", label: "Videos", icon: Film },
  { href: "/thumbnails", label: "Thumbnails", icon: Picture },
  { href: "/approvals", label: "Approvals", icon: ShieldCheck },
  { href: "/settings", section: "Preferences", label: "Settings", icon: Settings },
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
      {NAV.map(({ href, label, icon: Icon, section }, index) => {
        const here = href === "/" ? path === "/" : path.startsWith(href);
        const count = href === "/approvals" ? pending : 0;
        return (
          <li key={href}>
            {section && (
              <div
                className={`px-3 pb-2 text-xs font-semibold uppercase tracking-[.1em] text-soft/90 ${index ? "pt-5" : ""} ${wide ? "" : "hidden xl:block"}`}
              >
                {section}
              </div>
            )}
            <Link
              href={href}
              onClick={onGo}
              aria-label={count ? `${label}, ${count} waiting for you` : label}
              title={wide ? undefined : label}
              aria-current={here ? "page" : undefined}
              className={`studio-link group relative flex min-h-11 items-center gap-3 rounded-xl px-3 text-base font-medium text-soft transition hover:bg-raised hover:text-text ${wide ? "" : "justify-center xl:justify-start"}`}
            >
              <Icon aria-hidden className="size-[19px] shrink-0 transition-transform group-hover:scale-110 group-aria-[current=page]:text-ember" />
              <span className={wide ? "" : "sr-only xl:not-sr-only"}>{label}</span>
              {count > 0 && (
                <span
                  className={`min-w-5 rounded-full bg-amber/15 px-1.5 text-center text-xs leading-5 font-semibold text-amber tabular-nums ${wide ? "ml-auto" : "absolute top-0.5 right-0.5 xl:static xl:ml-auto"}`}
                >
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

function SystemStatus({ health, unreachable, wide, onGo }: { onGo?: () => void; health: Health | null; unreachable: boolean; wide?: boolean }) {
  const down = health ? SYSTEMS.filter((s) => !health[s.key]) : [];
  let text = "Checking systems";
  if (unreachable) text = "Studio API is offline";
  else if (down.length === 1) text = `${down[0].name} is offline`;
  else if (down.length > 1) text = `${down.length} systems are offline`;
  else if (health) text = "All systems ready";
  const dot =
    unreachable || down.length > 0 ? "rounded-[2px] bg-rose" : health ? "rounded-full bg-leaf ring-4 ring-leaf/10" : "rounded-full border-2 border-line";
  return (
    <Link
      href="/settings"
      aria-label={text}
      title={text}
      onClick={onGo}
      className={`flex min-h-11 items-center gap-3 rounded-xl border border-line/60 bg-white/3 px-3 py-2.5 text-sm hover:bg-raised ${wide ? "" : "justify-center xl:justify-start"}`}
    >
      <span aria-hidden className={`mx-1.5 size-2.5 shrink-0 ${dot}`} />
      <span className={wide ? "" : "sr-only xl:not-sr-only"}>
        {text}
        {health && !unreachable && <span className="block text-xs text-soft">{health.free_gb.toFixed(1)} GB free</span>}
      </span>
    </Link>
  );
}

function Account({ user, onSignOut, wide }: { user: string; onSignOut: () => void; wide?: boolean }) {
  return (
    <div className={`flex items-center gap-1 border-t border-line/60 pt-3 ${wide ? "" : "flex-col xl:flex-row"}`}>
      <span title={user} className={`flex min-w-0 flex-1 items-center gap-3 px-1.5 ${wide ? "" : "justify-center xl:justify-start"}`}>
        <span
          aria-hidden
          className="grid size-9 shrink-0 place-items-center rounded-full bg-linear-to-br from-violet-300 to-violet-500 text-ink text-sm font-semibold uppercase"
        >
          {user.slice(0, 1)}
        </span>
        {!wide && <span className="sr-only xl:hidden">{user}</span>}
        <span className={`truncate text-[0.9375rem] font-medium ${wide ? "" : "hidden xl:block"}`}>{wide ? user : user.split("@")[0]}</span>
      </span>
      <button
        onClick={onSignOut}
        aria-label="Sign out"
        title="Sign out"
        className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-lg text-soft transition-colors hover:bg-raised hover:text-text"
      >
        <LogOut aria-hidden className="size-[1.125rem]" />
        <span className="sr-only">Sign out</span>
      </button>
    </div>
  );
}

export function Shell({ children }: { children: React.ReactNode }) {
  const { session, problem, ask, signOut } = useSession();
  if (!session) return <Opening problem={problem} onRetry={ask} />;
  if (!session.user) return <SignIn adminReady={session.admin_ready} onDone={ask} />;
  return (
    <Frame user={session.user} onSignOut={signOut}>
      {children}
    </Frame>
  );
}

/** Shown for the moment before the studio knows who is there. */
function Opening({ problem, onRetry }: { problem: string; onRetry: () => Promise<void> }) {
  return (
    <main className="grid min-h-dvh place-content-center justify-items-center gap-5 p-6 text-center">
      <Mark className="size-10" />
      {problem ? (
        <>
          <h1 className="title">The studio does not answer</h1>
          <p className="max-w-[44ch] text-soft">
            Start it with <code className="font-sans text-text">scripts/dev.sh</code> in the project folder, then try again.
          </p>
          <button onClick={() => void onRetry()} className="button-main">
            Try again
          </button>
        </>
      ) : (
        <p role="status" className="sr-only">
          Opening the studio
        </p>
      )}
    </main>
  );
}

function Frame({ user, onSignOut, children }: { user: string; onSignOut: () => Promise<void>; children: React.ReactNode }) {
  const path = usePathname();
  const [compact, setCompact] = useState(false);
  const [open, setOpen] = useState(false);
  const leave = () => void onSignOut();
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
      <div className="studio min-h-dvh bg-ink md:flex">
        <aside data-compact={compact} className="studio-rail sticky top-0 z-20 hidden h-dvh shrink-0 flex-col border-r border-line/60 p-3 md:flex">
          <div className="flex min-h-14 items-center justify-center gap-1 xl:justify-between">
            <Link href="/" aria-label="RenderMind AI" className="brand flex min-h-11 items-center gap-2 rounded-xl px-1 text-lg font-semibold tracking-tight">
              <span className="grid size-9 place-items-center rounded-xl border border-ember/20 bg-ember/10">
                <Mark />
              </span>
              <span className="hidden xl:block">
                RenderMind <span className="text-ember">AI</span>
              </span>
            </Link>
            <button
              onClick={() => setCompact(!compact)}
              aria-expanded={!compact}
              title={compact ? "Expand sidebar" : "Collapse sidebar"}
              aria-label={compact ? "Expand sidebar" : "Collapse sidebar"}
              className="hidden size-9 cursor-pointer place-items-center rounded-xl text-soft hover:bg-raised hover:text-text xl:grid"
            >
              {compact ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
            </button>
          </div>
          <Link
            href="/new"
            aria-label="New production"
            title="New production"
            aria-current={path === "/new" ? "page" : undefined}
            className="create button-main mt-4 mb-6 w-full gap-2 px-0 text-sm"
          >
            <Plus aria-hidden className="size-5" />
            <span className="sr-only xl:not-sr-only">New production</span>
          </Link>
          <nav aria-label="Main" className="relative min-h-0 flex-1 overflow-y-auto [scrollbar-width:thin]">
            <NavLinks path={path} pending={pending} />
          </nav>
          <div className="rail-footer space-y-3 pt-3">
            <SystemStatus health={health.data} unreachable={!!health.error} />
            <Account user={user} onSignOut={leave} />
          </div>
        </aside>

        <header className="sticky top-0 z-30 border-b border-line/60 bg-ink/95 backdrop-blur-xl md:hidden">
          <div className="flex h-14 items-center justify-between px-4">
            <Link href="/" className="flex items-center gap-2.5 text-lg font-semibold tracking-tight">
              <Mark />
              RenderMind AI
            </Link>
            <button
              aria-expanded={open}
              aria-controls="menu"
              onClick={() => setOpen(!open)}
              className="relative grid size-11 cursor-pointer place-items-center rounded-xl hover:bg-raised"
            >
              {open ? <X aria-hidden /> : <Menu aria-hidden />}
              <span className="sr-only">{open ? "Close menu" : "Open menu"}</span>
              {!open && pending > 0 && <span aria-hidden className="absolute top-2 right-2 size-2.5 rounded-full bg-amber" />}
            </button>
          </div>
          {open && (
            <nav
              id="menu"
              aria-label="Main"
              className="absolute inset-x-0 top-14 max-h-[calc(100dvh-3.5rem)] space-y-2 overflow-y-auto border-b border-line bg-panel p-3"
            >
              <NavLinks path={path} pending={pending} wide onGo={() => setOpen(false)} />
              <SystemStatus health={health.data} unreachable={!!health.error} wide onGo={() => setOpen(false)} />
              <Link href="/new" onClick={() => setOpen(false)} className="button-main w-full gap-2">
                <Plus aria-hidden className="size-5" /> New production
              </Link>
              <Account user={user} onSignOut={leave} wide />
            </nav>
          )}
        </header>

        <main id="content" tabIndex={-1} className="mx-auto w-full max-w-[92rem] min-w-0 px-4 pt-6 pb-16 outline-none sm:px-6 lg:px-10">
          <Suspense>{children}</Suspense>
        </main>
      </div>
    </StudioContext>
  );
}
