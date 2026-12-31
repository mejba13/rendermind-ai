"use client";

import { ArrowRight, ArrowUpRight, CircleAlert, CirclePlay, Clapperboard, Layers, Pause, Play, Plus, ShieldCheck, Workflow } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Activity } from "@/components/studio-activity";
import { Screening } from "@/components/screening";
import { useStudio } from "@/components/shell";
import { Loading, Problem } from "@/components/ui";
import { VideoCard, VideoDialog } from "@/components/video-card";
import { duration, type Overview, type ProjectRow, type VideoRow } from "@/lib/api";
import { useApi } from "@/lib/use-api";

function StudioReel() {
  const player = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    const video = player.current;
    if (!video) return;
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => {
      if (motion.matches) video.pause();
      else void video.play().catch(() => {});
    };
    sync();
    motion.addEventListener("change", sync);
    return () => motion.removeEventListener("change", sync);
  }, []);
  return (
    <div className="absolute inset-y-0 right-0 hidden w-[38%] sm:block">
      <video
        ref={player}
        aria-hidden
        muted
        loop
        playsInline
        poster="/brand/sign-in.jpg"
        src="/brand/sign-in.mp4"
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        className="size-full scale-125 object-contain mix-blend-screen [mask-image:radial-gradient(ellipse_closest-side,black_68%,transparent_100%)]"
      />
      <button
        className="absolute right-3 bottom-3 grid size-10 cursor-pointer place-items-center rounded-full border border-white/15 bg-black/40 text-soft hover:text-white"
        aria-label={playing ? "Pause studio animation" : "Play studio animation"}
        onClick={() => (playing ? player.current?.pause() : void player.current?.play())}
      >
        {playing ? <Pause size={15} /> : <Play size={15} />}
      </button>
    </div>
  );
}

function Hero({ projects }: { projects: ProjectRow[] | null }) {
  const issues = projects?.filter((p) => p.stage === "failed").length ?? 0;
  const review = projects?.filter((p) => !p.demo && p.pending.length).length ?? 0;
  return (
    <header className="panel relative isolate overflow-hidden bg-[radial-gradient(ellipse_at_80%_100%,#51213e55,transparent_46%),linear-gradient(110deg,#231916,#111116_55%,#21161a)] p-5 sm:p-7 lg:px-9">
      <StudioReel />
      <div className="relative sm:w-[65%]">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl lg:text-[2.65rem] lg:leading-tight">Studio overview</h1>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-soft lg:text-base">
          {issues > 0 && (
            <Link className="inline-flex items-center gap-2 text-rose hover:underline" href="/projects?show=stopped">
              <CircleAlert size={16} />
              {issues} stopped
            </Link>
          )}
          {review > 0 && (
            <Link className="inline-flex items-center gap-2 text-amber hover:underline" href="/approvals">
              <ShieldCheck size={17} />
              {review} ready for review
            </Link>
          )}
          {!issues &&
            !review &&
            projects &&
            (projects.length ? "No stopped productions or pending reviews" : "Start your first production from a lesson or tutorial.")}
        </div>
        <div className="mt-6 flex flex-wrap gap-2 text-[0.9375rem] sm:gap-3">
          <Link className="button gap-1.5 bg-ember px-3 font-semibold text-ink hover:bg-orange-300 sm:px-4" href="/new">
            <Plus size={18} />
            New production
          </Link>
          <Link className="button-quiet gap-2 bg-white/5 px-3 sm:px-4" href="/harness">
            <Workflow size={17} />
            Open harness
          </Link>
        </div>
      </div>
    </header>
  );
}

function Metrics({ projects, overview, videos }: { projects: ProjectRow[]; overview: Overview; videos: VideoRow[] | null }) {
  const { counts, queue } = overview;
  const total = queue.reduce((n, t) => n + t.total, 0);
  const done = queue.reduce((n, t) => n + t.done, 0);
  const seconds = videos?.reduce((n, v) => n + (v.file?.seconds ?? 0), 0);
  const paused = projects.filter((p) => p.stage === "rendering" && p.paused).length;
  const metrics = [
    { name: "Scenes rendered", value: done, note: total ? `of ${total} in queue` : "Queue empty", href: "/harness", icon: Clapperboard, tint: "text-ember" },
    {
      name: "Ready to watch",
      value: counts.videos,
      note: seconds ? `${duration(seconds)} total` : "Video library",
      href: "/videos?show=completed",
      icon: CirclePlay,
      tint: "text-emerald-300",
    },
    {
      name: "In production",
      value: counts.active,
      note: paused ? `${paused} paused` : "Active projects",
      href: "/projects?show=active",
      icon: Layers,
      tint: "text-violet-300",
    },
    {
      name: "Waiting for you",
      value: counts.pending,
      note: counts.pending ? "Review approvals" : "Up to date",
      href: "/approvals",
      icon: ShieldCheck,
      tint: "text-amber",
    },
  ];
  return (
    <section aria-label="Production summary" className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:gap-4">
      {metrics.map(({ name, value, note, href, icon: Icon, tint }) => (
        <Link key={name} href={href} className="panel group p-3 transition hover:-translate-y-0.5 hover:border-soft/50 hover:bg-raised lg:p-5">
          <div className="flex items-center justify-between">
            <span className={`grid size-9 place-items-center rounded-xl bg-current/10 ${tint}`}>
              <Icon size={19} />
            </span>
            <ArrowUpRight size={16} className="text-soft/60 transition group-hover:text-text" />
          </div>
          <div className="mt-3 text-sm font-medium lg:text-base">{name}</div>
          <div className="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <strong className="metric tabular-nums">{value}</strong>
            <span className="text-sm text-soft">{note}</span>
          </div>
        </Link>
      ))}
    </section>
  );
}

export default function Dashboard() {
  const { projects, error } = useStudio();
  const overview = useApi<Overview>("/overview", 5000);
  const videos = useApi<VideoRow[]>("/videos", 15000);
  const [playing, setPlaying] = useState<VideoRow | null>(null);
  const made = videos.data?.filter((v) => v.file).slice(0, 3) ?? [];
  const problem = error || overview.error || videos.error;
  return (
    <div className="space-y-5 lg:space-y-6">
      <Hero projects={projects} />
      {problem && <Problem>{problem}</Problem>}
      {projects && overview.data ? (
        <Metrics projects={projects} overview={overview.data} videos={videos.data} />
      ) : (
        !problem && <Loading label="studio overview" />
      )}
      {!!projects?.length && (
        <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(320px,1fr)] lg:gap-6">
          <Screening projects={projects} />
          {overview.data && <Activity events={overview.data.events} projects={projects} />}
        </div>
      )}
      <section>
        <div className="mb-4 flex items-center justify-between pt-2">
          <h2 className="section-title">Ready to watch</h2>
          <Link className="button gap-2 px-1 text-sm text-soft hover:text-text" href="/videos">
            View all videos <ArrowRight size={16} />
          </Link>
        </div>
        <div className={`grid gap-5 sm:grid-cols-2 ${made.length > 2 ? "lg:grid-cols-3" : ""}`}>
          {made.map((v) => (
            <VideoCard key={v.id} video={v} onPlay={setPlaying} />
          ))}
        </div>
        {!made.length && videos.data && <p className="text-soft">Finished videos will appear here.</p>}
      </section>
      <VideoDialog video={playing} onClose={() => setPlaying(null)} />
    </div>
  );
}
