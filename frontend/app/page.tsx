"use client";

import { ArrowRight, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Cover } from "@/components/cover";
import { HarnessLanes } from "@/components/harness-graph";
import { Screening } from "@/components/screening";
import { SYSTEMS, useStudio } from "@/components/shell";
import { Timeline } from "@/components/timeline";
import { DemoBadge, Loading, PageHead, Problem, StageLabel } from "@/components/ui";
import { VideoCard, VideoDialog } from "@/components/video-card";
import { ago, duration, type Gate, type Overview, type Project, type ProjectRow, sentence, seriesPart, type VideoRow } from "@/lib/api";
import { reached, STEPS } from "@/lib/pipeline";
import { useApi } from "@/lib/use-api";
import { featured, useProject } from "@/lib/use-project";

const GATES: Record<Gate, string> = { screenplay: "Read the screenplay", storyboard: "Look at the storyboard", final: "Watch the video" };
const viewOf = (gate: Gate) => (gate === "final" ? "video" : gate);

/** What matters most right now, in one line. */
function headline(projects: ProjectRow[] | null, counts: Overview["counts"] | undefined): string {
  if (!projects || !counts) return "Studio";
  if (projects.length === 0) return "Turn your first lesson into a video";
  if (counts.pending) return counts.pending === 1 ? "One decision needs you" : `${counts.pending} decisions need you`;
  if (counts.stopped) return counts.stopped === 1 ? "One video has stopped" : `${counts.stopped} videos have stopped`;
  const rendering = projects.filter((p) => p.stage === "rendering");
  if (rendering.length > 0 && rendering.length === counts.active && rendering.every((p) => p.paused)) return "Rendering is paused";
  if (counts.active) return counts.active === 1 ? "One video is in production" : `${counts.active} videos are in production`;
  return "Everything is finished";
}

function lead(projects: ProjectRow[] | null, overview: Overview | null): string {
  if (!projects || !overview) return "";
  if (projects.length === 0) return "Paste a lesson. The agents write it, check it and film it.";
  const rendering = projects.filter((p) => p.stage === "rendering");
  if (rendering.length > 0 && rendering.every((p) => p.paused)) return "No new scene starts until you resume. Finished scenes are kept.";
  return overview.auto_approve ? "Work that passes every check continues without you." : "You approve the plan and the finished video.";
}

export default function Dashboard() {
  const { projects, error } = useStudio();
  const { data: overview, error: overviewError } = useApi<Overview>("/overview", 5000);
  const { data: videos } = useApi<VideoRow[]>("/videos", 15000);
  const main = projects ? featured(projects) : undefined;
  const { project } = useProject(main?.id ?? null);
  const [playing, setPlaying] = useState<VideoRow | null>(null);
  const made = videos?.filter((v) => v.file).slice(0, 3) ?? [];
  const waiting = projects?.filter((p) => !p.demo).flatMap((p) => p.pending.map((gate) => ({ p, gate }))) ?? [];
  const paused = new Set(projects?.filter((p) => p.paused).map((p) => p.id));

  return (
    <div className="space-y-14 lg:space-y-18">
      <div className="space-y-7">
        <PageHead
          title={headline(projects, overview?.counts)}
          actions={
            <Link href="/new" className="button-main gap-2 md:hidden">
              <Plus aria-hidden className="size-5" /> New production
            </Link>
          }
        >
          {lead(projects, overview)}
        </PageHead>
        {(error || overviewError) && <Problem>{error || overviewError}</Problem>}
        {waiting.length > 0 && <Waiting items={waiting} />}
        {projects === null && !error && <Loading label="your productions" className="aspect-video lg:w-2/3" />}
        {projects && projects.length > 0 && <Glance projects={projects} overview={overview} videos={videos} />}
        {main && (
          <div className="grid gap-x-10 gap-y-12 pt-3 lg:grid-cols-12">
            <div className="min-w-0 lg:col-span-7 xl:col-span-8">
              <Now row={main} project={project} />
            </div>
            <div className="min-w-0 lg:col-span-5 xl:col-span-4">
              <Section title="Activity">{overview ? <Activity events={overview.events} /> : <Loading label="the activity" />}</Section>
            </div>
          </div>
        )}
      </div>

      {overview && overview.queue.length > 0 && (
        <Section title="Render timeline" more={{ href: "/projects?show=active", label: "All running projects" }}>
          <Timeline tracks={overview.queue} paused={paused} />
        </Section>
      )}

      {made.length > 0 && (
        <Section title="Ready to watch" more={{ href: "/videos", label: "Video library" }}>
          <div className={`grid gap-6 sm:grid-cols-2 ${made.length > 2 ? "lg:grid-cols-3" : ""}`}>
            {made.map((v) => (
              <VideoCard key={v.id} video={v} onPlay={setPlaying} />
            ))}
          </div>
        </Section>
      )}

      {project && (
        <Section title="The crew" more={{ href: `/harness?project=${project.id}`, label: "Open the harness" }}>
          <HarnessLanes project={project} />
        </Section>
      )}

      {projects && projects.length > 0 && (
        <Section title="Studio" more={{ href: "/settings", label: "Settings" }}>
          <Systems />
        </Section>
      )}
      <VideoDialog video={playing} onClose={() => setPlaying(null)} />
    </div>
  );
}

function Section({ title, more, children }: { title: string; more?: { href: string; label: string }; children: React.ReactNode }) {
  return (
    <section className="min-w-0">
      <div className="mb-5 flex items-baseline justify-between gap-4">
        <h2 className="title">{title}</h2>
        {more && (
          <Link href={more.href} className="text-link shrink-0 text-soft hover:text-text">
            {more.label}
          </Link>
        )}
      </div>
      {children}
    </section>
  );
}

/** The studio in four figures. Every figure opens the list behind it. */
function Glance({ projects, overview, videos }: { projects: ProjectRow[]; overview: Overview | null; videos: VideoRow[] | null }) {
  if (!overview || !videos) return <Loading label="the summary" className="h-36" />;
  const { counts, queue, auto_approve } = overview;
  const done = queue.reduce((n, t) => n + t.done, 0);
  const total = queue.reduce((n, t) => n + t.total, 0);
  const seconds = videos.reduce((n, v) => n + (v.file?.seconds ?? 0), 0);
  const paused = projects.filter((p) => p.paused).length;
  return (
    <section aria-label="At a glance" className="panel grid grid-cols-3 divide-line/60 lg:grid-cols-[minmax(0,2fr)_repeat(3,minmax(0,1fr))] lg:divide-x">
      <Link href="/harness" className="col-span-3 flex flex-col p-5 transition-colors hover:bg-raised/60 max-lg:border-b max-lg:border-line/60 lg:col-span-1">
        <Figure value={total ? String(done) : "0"} of={total ? `of ${total}` : undefined} name="Scenes rendered" />
        <Reel tracks={queue} />
      </Link>
      <Stat href="/videos?show=completed" value={counts.videos} name="Ready to watch" note={seconds ? `${duration(seconds)} of film` : "No finished film yet"} />
      <Stat href="/projects?show=active" value={counts.active} name="In production" note={counts.active === 0 ? "Nothing is running" : paused === counts.active ? "All paused" : paused ? `${paused} paused` : "Running now"} />
      <Stat href="/approvals" value={counts.pending} name="Waiting for you" note={auto_approve ? "Approval is automatic" : "You approve each step"} urgent={counts.pending > 0} />
    </section>
  );
}

function Figure({ value, of, name, urgent }: { value: string; of?: string; name: string; urgent?: boolean }) {
  return (
    <span className="flex flex-col-reverse">
      <span className={`headline ${urgent ? "text-amber" : ""}`}>
        {value} {of && <span className="text-[0.5em] tracking-normal text-soft">{of}</span>}
      </span>
      <span className="mb-1.5 font-medium">{name}</span>
    </span>
  );
}

function Stat({ href, value, name, note, urgent }: { href: string; value: number; name: string; note: string; urgent?: boolean }) {
  return (
    <Link href={href} className="flex flex-col p-4 transition-colors hover:bg-raised/60 max-lg:not-last:border-r max-lg:border-line/60 sm:p-5">
      <Figure value={String(value)} name={name} urgent={urgent} />
      <span className="mt-auto pt-3 text-sm text-soft">{note}</span>
    </Link>
  );
}

/** All waiting work as one reel. The width of a piece is the length of that video. */
function Reel({ tracks }: { tracks: Overview["queue"] }) {
  if (tracks.length === 0) return <span className="mt-auto pt-3 text-sm text-soft">No scene is waiting</span>;
  return (
    <span aria-hidden className="mt-auto flex h-9 gap-[3px] pt-4">
      {tracks.map((t) => {
        const live = t.active.reduce((n, a) => n + (a.total ? a.done / a.total : 0), 0);
        return (
          <span key={t.project_id} title={t.title} style={{ flexGrow: t.total }} className="flex min-w-1 basis-0 overflow-hidden rounded-[2px] bg-line/70">
            <span className="bg-clay" style={{ width: `${(t.done / t.total) * 100}%` }} />
            <span className="beam" style={{ width: `${(live / t.total) * 100}%` }} />
          </span>
        );
      })}
    </span>
  );
}

function Waiting({ items }: { items: { p: ProjectRow; gate: Gate }[] }) {
  return (
    <ul aria-label="Waiting for you" className="border-t border-amber/50">
      {items.slice(0, 4).map(({ p, gate }) => (
        <li key={`${p.id}-${gate}`}>
          <Link href={`/projects/${p.id}?view=${viewOf(gate)}`} className="group grid grid-cols-[6rem_1fr_auto] items-center gap-5 border-b border-line/60 py-3 hover:bg-panel">
            <Cover project={p} scene={p.cover} version={p.digest} className="aspect-video w-full rounded-md" />
            <span className="min-w-0">
              <span className="block font-medium">{GATES[gate]}</span>
              <span className="block truncate text-soft">{p.title}</span>
            </span>
            <ArrowRight aria-hidden className="mr-2 size-5 text-amber transition-transform group-hover:translate-x-1" />
          </Link>
        </li>
      ))}
      {items.length > 4 && (
        <li className="pt-3">
          <Link href="/approvals" className="text-link text-soft hover:text-text">
            {items.length - 4} more
          </Link>
        </li>
      )}
    </ul>
  );
}

/** The production to look at now: its film, then its state and the way in. */
function Now({ row, project }: { row: ProjectRow; project: Project | null }) {
  const gate = row.pending[0];
  const part = seriesPart(row.title);
  const facts = [part && `Part ${part.part} of ${part.of}`, row.scenes ? `${row.rendered} of ${row.scenes} scenes rendered` : "Not planned yet", project && `Step: ${STEPS[reached(project)]?.name ?? "Finished"}`].filter(Boolean);
  return (
    <section aria-label="Main production">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h2 className="title">
            {part?.lesson ?? row.title} {row.demo && <DemoBadge />}
          </h2>
          <p className="mt-1.5 flex flex-wrap gap-x-5 gap-y-1 text-soft">
            <StageLabel stage={row.stage} paused={row.paused} />
            {facts.map((fact) => (
              <span key={String(fact)}>{fact}</span>
            ))}
          </p>
        </div>
        <Link href={gate ? `/projects/${row.id}?view=${viewOf(gate)}` : `/projects/${row.id}`} className="button-quiet shrink-0">
          {gate ? GATES[gate] : "Open production"}
        </Link>
      </div>
      {project ? <Screening key={project.id} project={project} first={row.cover} /> : <Cover project={row} scene={row.cover} version={row.digest} eager className="aspect-video w-full rounded-lg" />}
    </section>
  );
}

const HOUR = 3_600_000;
type Event = Overview["events"][number];

/** The same step on many videos within an hour is one line, so eight pauses do not fill the page. */
function grouped(events: Event[]) {
  const groups: { first: Event; what: string; titles: Set<string> }[] = [];
  for (const event of events) {
    const what = sentence(event.message.split(". ")[0]);
    const same = groups.find((g) => g.what === what && Date.parse(g.first.at) - Date.parse(event.at) < HOUR);
    if (same) same.titles.add(event.title);
    else groups.push({ first: event, what, titles: new Set([event.title]) });
  }
  return groups.slice(0, 7);
}

/** Parts of one series are counted, not listed. */
function named(titles: Set<string>): string {
  if (titles.size === 1) return [...titles][0];
  const lessons = new Map<string, number>();
  for (const title of titles) {
    const lesson = seriesPart(title)?.lesson ?? title;
    lessons.set(lesson, (lessons.get(lesson) ?? 0) + 1);
  }
  return [...lessons].map(([lesson, n]) => (n > 1 ? `${lesson}, ${n} parts` : lesson)).join(" and ");
}

function Activity({ events }: { events: Event[] }) {
  return (
    <ol className="border-t border-line/60">
      {grouped(events).map(({ first: e, what, titles }) => (
        <li key={e.id}>
          <Link href={`/projects/${e.project_id}?view=activity`} className="grid grid-cols-[1fr_auto] gap-x-4 border-b border-line/60 py-2.5 transition-colors hover:bg-panel">
            <span className={`font-medium break-words ${e.kind === "failure" ? "text-rose" : ""}`}>{what}</span>
            <time dateTime={e.at} className="text-sm leading-6 text-soft tabular-nums">
              {ago(e.at)}
            </time>
            <span className="col-span-2 truncate text-sm text-soft">{named(titles)}</span>
          </Link>
        </li>
      ))}
    </ol>
  );
}

function Systems() {
  const { health } = useStudio();
  if (!health) return <p className="text-soft">Checking…</p>;
  const rows = [
    ...SYSTEMS.map((s) => ({ name: s.name, value: health[s.key] ? "Ready" : "Offline", ok: health[s.key] })),
    { name: "Free disk space", value: `${Math.round(health.free_gb)} GB`, ok: health.free_gb >= 15 },
  ];
  return (
    <dl className="grid gap-x-8 border-t border-line/60 sm:grid-cols-2 lg:grid-cols-4">
      {rows.map((r) => (
        <div key={r.name} className="flex justify-between gap-6 border-b border-line/60 py-2.5">
          <dt>{r.name}</dt>
          <dd className={`tabular-nums ${r.ok ? "text-soft" : "text-rose"}`}>{r.value}</dd>
        </div>
      ))}
    </dl>
  );
}
