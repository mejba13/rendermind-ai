"use client";

import { Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Cover } from "@/components/cover";
import { Filmstrip } from "@/components/filmstrip";
import { HarnessLanes } from "@/components/harness-graph";
import { Pipeline } from "@/components/pipeline";
import { SYSTEMS, useStudio } from "@/components/shell";
import { DemoBadge, Loading, PageHead, Panel, Problem, StageLabel } from "@/components/ui";
import { VideoCard, VideoDialog } from "@/components/video-card";
import { ago, type Gate, type Overview, type Project, type ProjectRow, type VideoRow } from "@/lib/api";
import { nextStep } from "@/lib/pipeline";
import { useApi } from "@/lib/use-api";
import { featured, useProject } from "@/lib/use-project";

const GATES: Record<Gate, string> = { screenplay: "Read the screenplay", storyboard: "Look at the storyboard", final: "Watch the video" };
const viewOf = (gate: Gate) => (gate === "final" ? "video" : gate);

function headline(counts: Overview["counts"] | undefined): string {
  if (!counts) return "Studio";
  if (counts.projects === 0) return "Turn your first lesson into a video";
  if (counts.active) return counts.active === 1 ? "One production is running" : `${counts.active} productions are running`;
  if (counts.pending) return counts.pending === 1 ? "One decision is waiting for you" : `${counts.pending} decisions are waiting for you`;
  return "Nothing is waiting for you";
}

export default function Dashboard() {
  const { projects, error } = useStudio();
  const { data: overview, error: overviewError } = useApi<Overview>("/overview", 5000);
  const { data: videos } = useApi<VideoRow[]>("/videos", 10000);
  const main = projects ? featured(projects) : undefined;
  const { project } = useProject(main?.id ?? null);
  const [playing, setPlaying] = useState<VideoRow | null>(null);
  const made = videos?.filter((v) => v.file).slice(0, 3) ?? [];
  const waiting = projects?.filter((p) => !p.demo).flatMap((p) => p.pending.map((gate) => ({ p, gate }))) ?? [];

  return (
    <div className="space-y-5">
      <PageHead
        title={headline(overview?.counts)}
        actions={
          <>
            <Link href="/harness" className="button-quiet">
              View harness
            </Link>
            <Link href="/new" className="button-main gap-2">
              <Plus aria-hidden className="size-5" /> New production
            </Link>
          </>
        }
      >
        You approve every step before a lesson becomes a 4K video.
      </PageHead>

      {(error || overviewError) && <Problem>{error || overviewError}</Problem>}
      {projects === null && !error && <Loading label="your productions" className="h-96" />}
      {main && <Feature row={main} project={project} />}
      {overview && <Counts counts={overview.counts} />}

      {project && (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_21rem]">
          <Panel title="Harness" more={{ href: `/harness?project=${project.id}`, label: "Open the control room" }}>
            <HarnessLanes project={project} />
          </Panel>
          <div className="flex flex-col gap-5">
            <Panel title="Waiting for you" more={{ href: "/approvals", label: "All approvals" }}>
              {waiting.length === 0 && <p className="text-soft">Nothing to review right now.</p>}
              <ul className="space-y-1">
                {waiting.slice(0, 5).map(({ p, gate }) => (
                  <li key={`${p.id}-${gate}`}>
                    <Link href={`/projects/${p.id}?view=${viewOf(gate)}`} className="-mx-2 grid grid-cols-[4.5rem_1fr] items-center gap-3 rounded-xl p-2 hover:bg-raised">
                      <Cover project={p} scene={p.cover} version={p.digest} className="aspect-video w-full rounded-md" />
                      <span className="min-w-0">
                        <span className="block font-medium">{GATES[gate]}</span>
                        <span className="block truncate text-sm text-soft">{p.title}</span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </Panel>
            {overview && <Queue queue={overview.queue} />}
          </div>
        </div>
      )}

      {made.length > 0 && (
        <section>
          <div className="mt-8 mb-4 flex items-baseline justify-between gap-4">
            <h2 className="text-lg font-semibold">Newest videos</h2>
            <Link href="/videos" className="text-sm text-soft underline-offset-4 hover:text-text hover:underline">
              Open the video library
            </Link>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {made.map((v) => (
              <VideoCard key={v.id} video={v} onPlay={setPlaying} />
            ))}
          </div>
        </section>
      )}

      {overview && projects && projects.length > 0 && (
        <div className="grid items-start gap-5 lg:grid-cols-2 xl:grid-cols-3">
          <Panel title="Recent projects" more={{ href: "/projects", label: "All projects" }}>
            <ul className="divide-y divide-line/60">
              {[...projects]
                .sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at))
                .slice(0, 5)
                .map((p) => (
                  <li key={p.id} className="py-2.5 first:pt-0 last:pb-0">
                    <Link href={`/projects/${p.id}`} className="font-medium hover:underline hover:underline-offset-4">
                      {p.title}
                    </Link>{" "}
                    {p.demo && <DemoBadge />}
                    <span className="flex flex-wrap justify-between gap-x-4 text-sm">
                      <StageLabel stage={p.stage} />
                      <span className="text-soft">{ago(p.updated_at)}</span>
                    </span>
                  </li>
                ))}
            </ul>
          </Panel>
          <Panel title="Activity">
            <ol className="space-y-3">
              {overview.events.slice(0, 7).map((e) => (
                <li key={e.id} className="grid grid-cols-[4.75rem_1fr] gap-3">
                  <time dateTime={e.at} className="text-sm leading-6 text-soft">
                    {ago(e.at)}
                  </time>
                  <span className="min-w-0">
                    <span className={`block break-words ${e.kind === "failure" ? "text-rose" : ""}`}>{e.message}</span>
                    <Link href={`/projects/${e.project_id}?view=activity`} className="block truncate text-sm text-soft hover:underline hover:underline-offset-4">
                      {e.title}
                    </Link>
                  </span>
                </li>
              ))}
            </ol>
          </Panel>
          <Systems />
        </div>
      )}
      <VideoDialog video={playing} onClose={() => setPlaying(null)} />
    </div>
  );
}

function Feature({ row, project }: { row: ProjectRow; project: Project | null }) {
  const gate = row.pending[0];
  const href = gate ? `/projects/${row.id}?view=${viewOf(gate)}` : `/projects/${row.id}`;
  return (
    <section aria-label="Main production" className="panel overflow-hidden">
      <div className="relative">
        <div className="lg:absolute lg:inset-y-0 lg:right-0 lg:w-[62%]">
          <Cover project={row} scene={row.cover} version={row.digest} className="aspect-video w-full lg:aspect-auto lg:h-full" />
          <div aria-hidden className="absolute inset-0 hidden bg-linear-to-r from-panel via-panel/35 to-transparent to-70% lg:block" />
        </div>
        <div className="relative p-5 md:p-8 lg:flex lg:min-h-80 lg:w-[42%] lg:flex-col lg:justify-center">
          <h2 className="font-display text-4xl leading-tight font-semibold text-balance">
            {row.title} {row.demo && <DemoBadge />}
          </h2>
          <p className="mt-3 text-lg">
            <StageLabel stage={row.stage} />
          </p>
          <p className="mt-1 max-w-[45ch] text-soft">{project ? nextStep(project) : "Loading this production"}</p>
          <div className="mt-6 flex flex-wrap gap-2">
            <Link href={href} className="button-main">
              {gate ? GATES[gate] : "Open production"}
            </Link>
          </div>
        </div>
      </div>
      <div className="space-y-5 p-5 md:px-8 md:pb-7">
        {project ? (
          <>
            <Filmstrip project={project} />
            <Pipeline project={project} />
          </>
        ) : (
          <div className="h-28" />
        )}
      </div>
    </section>
  );
}

const COUNTS: { key: keyof Overview["counts"]; label: string; href: string; tone?: string }[] = [
  { key: "projects", label: "Projects", href: "/projects" },
  { key: "active", label: "Running now", href: "/projects?show=active", tone: "text-ember" },
  { key: "queued", label: "Scenes in the queue", href: "/harness" },
  { key: "videos", label: "Finished videos", href: "/videos?show=completed" },
  { key: "pending", label: "Waiting for you", href: "/approvals", tone: "text-amber" },
  { key: "stopped", label: "Stopped by a problem", href: "/projects?show=stopped", tone: "text-rose" },
];

function Counts({ counts }: { counts: Overview["counts"] }) {
  return (
    <ul aria-label="Studio totals" className="panel grid grid-cols-2 gap-y-5 p-5 sm:grid-cols-3 md:p-6 xl:grid-cols-6">
      {COUNTS.map((c) => (
        <li key={c.key} className="px-1 xl:border-l xl:border-line xl:pl-5 xl:first:border-0 xl:first:pl-1">
          <Link href={c.href} className="group block">
            <span className={`block font-display text-3xl font-semibold ${counts[c.key] ? (c.tone ?? "") : "text-soft"}`}>{counts[c.key]}</span>
            <span className="block text-sm text-soft group-hover:text-text">{c.label}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function Queue({ queue }: { queue: Overview["queue"] }) {
  return (
    <Panel title="Render queue" className="flex-1">
      {queue.length === 0 && <p className="text-soft">Empty. A production joins the queue after you approve its plan.</p>}
      <ul className="space-y-4">
        {queue.map((q) => (
          <li key={q.project_id}>
            <Link href={`/projects/${q.project_id}`} className="font-medium hover:underline hover:underline-offset-4">
              {q.title}
            </Link>
            <progress value={q.done} max={q.total || 1} aria-label={`${q.title}, scenes finished`} className="meter mt-2 h-1.5 w-full" />
            <p className="mt-1 text-sm text-soft">
              {q.done} of {q.total} finished, {q.active.length} rendering, {q.waiting} waiting
              {q.failed > 0 && <span className="text-rose">, {q.failed} failed</span>}
            </p>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Systems() {
  const { health } = useStudio();
  return (
    <Panel title="System health" more={{ href: "/settings", label: "Settings" }}>
      {!health && <p className="text-soft">Checking…</p>}
      {health && (
        <ul className="grid grid-cols-[1fr_auto] gap-y-2">
          {SYSTEMS.map((s) => (
            <li key={s.key} className="contents">
              <span>{s.name}</span>
              <span className={`text-right ${health[s.key] ? "text-soft" : "text-rose"}`}>{health[s.key] ? "Ready" : "Offline"}</span>
            </li>
          ))}
          <li className="contents">
            <span>Free disk space</span>
            <span className={`text-right tabular-nums ${health.free_gb < 15 ? "text-rose" : "text-soft"}`}>{Math.round(health.free_gb)} GB</span>
          </li>
        </ul>
      )}
    </Panel>
  );
}
