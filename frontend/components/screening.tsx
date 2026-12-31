"use client";

import { ChevronDown, MonitorPlay, Pause, Play, PanelsTopLeft, ArrowUpRight } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Cover } from "@/components/cover";
import { Timeline } from "@/components/timeline";
import { DemoBadge, Loading, Problem, StageLabel } from "@/components/ui";
import { useStudio } from "@/components/shell";
import { api, message, send, seriesPart, STAGES, type ProjectRow } from "@/lib/api";
import { featured, useProject } from "@/lib/use-project";

export function Screening({ projects }: { projects: ProjectRow[] }) {
  const [id, setId] = useState("");
  const row =
    projects.find((p) => p.id === id) ??
    featured(projects.filter((p) => !p.paused && !p.demo && ["rendering", "assembling", "planning", "storyboarding"].includes(p.stage))) ??
    featured(projects);
  if (!row) return null;
  return (
    <section className="panel min-w-0 p-4 sm:p-5">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <h2 className="section-title flex items-center gap-2.5">
          <MonitorPlay size={21} className="text-ember" />
          Production monitor
        </h2>
        <label className="button-quiet relative min-w-0 gap-2 focus-within:ring-2 focus-within:ring-ember px-3 text-sm">
          Switch production <ChevronDown size={16} />
          <select
            className="absolute inset-0 w-full cursor-pointer opacity-0"
            aria-label="Switch production"
            value={row.id}
            onChange={(e) => setId(e.target.value)}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title} · {p.paused ? "Paused" : STAGES[p.stage]}
              </option>
            ))}
          </select>
        </label>
      </div>
      <Monitor pin={() => setId(row.id)} row={row} key={row.id} />
    </section>
  );
}

function Monitor({ row, pin }: { row: ProjectRow; pin: () => void }) {
  const studio = useStudio();
  const { project, error, reload } = useProject(row.id);
  const [index, setIndex] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const series = seriesPart(row.title);
  const path = `/projects/${row.id}`;
  const board = project?.storyboard;
  const scenes = board?.content.scenes ?? [];
  const live = project?.renders.find((r) => r.status === "rendering");
  const current = scenes.findIndex((s) => s.id === live?.scene_id);
  const at = Math.max(0, Math.min(index ?? (current >= 0 ? current : row.rendered), scenes.length - 1));
  const scene = scenes[at];
  const render = project?.renders.find((r) => r.scene_id === scene?.id);
  const percent = row.scenes ? Math.round((row.rendered * 100) / row.scenes) : 0;
  const storyboard = `${path}?view=storyboard${scene ? "&scene=" + encodeURIComponent(scene.id) : ""}`;
  async function control() {
    pin();
    setBusy(true);
    setProblem("");
    try {
      await api(`${path}/${row.paused ? "resume" : "pause"}`, send("POST"));
      await Promise.all([studio.reload(), reload()]);
    } catch (e) {
      setProblem(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <Link href={path} className="title break-words hover:text-ember">
            {series?.lesson ?? row.title}
          </Link>
          {series && (
            <span className="rounded-lg bg-violet-400/10 px-2.5 py-1 text-sm font-medium text-violet-200">
              Part {series.part} of {series.of}
            </span>
          )}
          {row.demo && <DemoBadge />}
        </div>
        <StageLabel stage={row.stage} paused={row.paused} />
      </div>
      {(error || problem) && <Problem>{error || problem}</Problem>}
      {row.stage === "failed" && <p className="mt-3 line-clamp-3 text-sm text-rose">{row.error || "Open this production to inspect the last step."}</p>}
      <div className="mt-4 grid items-center gap-5 sm:grid-cols-[1.4fr_1fr] lg:max-xl:grid-cols-1">
        <div className="min-w-0">
          {scene ? (
            <Link
              className="group block overflow-hidden rounded-xl border border-line transition hover:border-ember"
              href={storyboard}
              aria-label={`Review scene ${at + 1}, ${scene.title}`}
            >
              <Cover
                project={row}
                scene={scene.id}
                version={board?.digest ?? null}
                eager
                className="block aspect-video w-full transition duration-300 group-hover:scale-[1.025]"
              />
            </Link>
          ) : project || error ? (
            <p className="rounded-xl bg-raised p-6 text-soft">No storyboard frames available yet.</p>
          ) : (
            <Loading label="storyboard" className="aspect-video" />
          )}
          {scene && (
            <p className="mt-2 wrap-anywhere text-sm text-soft" title={scene.title}>
              Scene {at + 1} · {scene.title}
            </p>
          )}
        </div>
        <div className="min-w-0 space-y-3">
          {row.scenes > 0 && (
            <div>
              <div className="flex items-baseline justify-between gap-1 text-sm text-soft">
                <span>
                  {row.rendered} of {row.scenes} scenes rendered
                </span>
                <strong className="text-lg text-text">{percent}%</strong>
              </div>
              <progress aria-label="Scenes rendered" className="meter mt-2 block h-2 w-full" value={row.rendered} max={row.scenes} />
              {scene && (
                <div className="mt-2 text-sm text-soft">
                  Scene {at + 1} · {render?.status === "rendering" && row.paused ? "Paused" : (render?.status ?? "Planned")}
                  {render && render.total > 0 && render.status === "rendering" && ` · ${render.done}/${render.total} frames`}
                </div>
              )}
              {index !== null && current >= 0 && at !== current && !row.paused && (
                <button className="mt-2 cursor-pointer text-sm text-ember hover:underline" onClick={() => setIndex(null)}>
                  Follow scene {current + 1}
                </button>
              )}
              {row.failed_scenes > 0 && <p className="text-rose">{row.failed_scenes} failed</p>}
            </div>
          )}
          <div className="flex gap-2">
            <Link className="button-main flex-1 gap-2 px-2 text-sm" href={path}>
              Open production <ArrowUpRight size={16} />
            </Link>
            {!row.demo && row.stage === "rendering" && row.paused != null && (
              <button
                className="button-quiet w-12 px-0"
                title={row.paused ? "Resume rendering" : "Pause rendering"}
                aria-label={row.paused ? "Resume rendering" : "Pause rendering"}
                disabled={busy}
                onClick={control}
              >
                {row.paused ? <Play size={17} /> : <Pause size={17} />}
              </button>
            )}
          </div>
          {scene && (
            <Link className="button-quiet w-full gap-2 text-sm" href={storyboard}>
              <PanelsTopLeft size={16} />
              Review storyboard
            </Link>
          )}
        </div>
      </div>
      {project && scene && (
        <Timeline
          project={project}
          at={at}
          select={(i) => {
            pin();
            setIndex(i);
          }}
        />
      )}
    </>
  );
}
