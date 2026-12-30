"use client";

import Link from "next/link";
import { useState } from "react";
import { Cover } from "@/components/cover";
import { stillUrl } from "@/lib/api";
import type { Project } from "@/lib/api";

const BAR: Record<string, string> = { done: "bg-clay", rendering: "beam", failed: "bg-rose" };

/** The lesson as a strip of film. Move across the picture, or use the arrow keys, to look through its scenes. */
export function Screening({ project, first }: { project: Project; first: string | null }) {
  const board = project.storyboard;
  const scenes = board?.content.scenes ?? [];
  const start = Math.max(0, scenes.findIndex((s) => s.id === first));
  const [index, setIndex] = useState<number | null>(null);
  const [loaded, setLoaded] = useState(false);
  if (!board || scenes.length === 0) return <Cover project={project} scene={first} version={null} className="aspect-video w-full rounded-lg" />;

  const at = Math.min(index ?? start, scenes.length - 1);
  const scene = scenes[at];
  const status = new Map(project.renders.map((r) => [r.scene_id, r.status]));

  function load() {
    if (loaded) return;
    setLoaded(true);
    for (const s of scenes) new Image().src = stillUrl(project, s.id, board!.digest);
  }

  function scrub(event: React.PointerEvent<HTMLElement>) {
    if (event.pointerType !== "mouse") return;
    const box = event.currentTarget.getBoundingClientRect();
    setIndex(Math.min(scenes.length - 1, Math.max(0, Math.floor(((event.clientX - box.left) / box.width) * scenes.length))));
  }

  return (
    <div>
      <Link href={`/projects/${project.id}?view=storyboard&scene=${scene.id}`} onPointerEnter={load} onPointerMove={scrub} onPointerLeave={() => setIndex(null)} className="gate block overflow-hidden rounded-lg bg-panel">
        <Cover project={project} scene={scene.id} version={board.digest} eager className="aspect-video w-full" />
        <span className="sr-only">Open the scene {scene.title}</span>
      </Link>
      <div className="relative mt-3 flex h-6 items-center gap-[3px] has-focus-visible:outline-2 has-focus-visible:outline-offset-4 has-focus-visible:outline-ember">
        {scenes.map((s, i) => (
          <span key={s.id} aria-hidden className={`flex-1 rounded-[1px] transition-[height] duration-150 ${i === at ? "h-5" : "h-1.5"} ${BAR[status.get(s.id) ?? ""] ?? (i === at ? "bg-soft" : "bg-line")}`} />
        ))}
        <input type="range" min={0} max={scenes.length - 1} value={at} onFocus={load} onPointerDown={load} onChange={(e) => setIndex(Number(e.target.value))} aria-label="Look through the scenes" aria-valuetext={`Scene ${at + 1} of ${scenes.length}, ${scene.title}`} className="absolute -inset-y-2.5 inset-x-0 w-full cursor-pointer opacity-0" />
      </div>
      <p className="mt-1.5 flex justify-between gap-6 text-soft">
        <span className="truncate text-text">{scene.title}</span>
        <span className="shrink-0 tabular-nums">
          {at + 1} of {scenes.length}
        </span>
      </p>
    </div>
  );
}
