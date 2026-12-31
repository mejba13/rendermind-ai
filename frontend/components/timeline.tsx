import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useRef } from "react";
import { Cover } from "@/components/cover";
import type { Project } from "@/lib/api";

export function Timeline({ project, at, select }: { project: Project; at: number; select: (index: number) => void }) {
  const strip = useRef<HTMLDivElement>(null);
  const scenes = project.storyboard?.content.scenes ?? [];
  const renders = new Map(project.renders.map((r) => [r.scene_id, r]));
  useEffect(() => {
    const box = strip.current;
    const tile = box?.children[at] as HTMLElement | undefined;
    if (box && tile) box.scrollLeft = tile.offsetLeft - (box.clientWidth - tile.offsetWidth) / 2;
  }, [at]);
  return (
    <section className="mt-5 border-t border-line/60 pt-3">
      <div className="mb-2 flex items-center gap-2">
        <h3 className="mr-auto font-semibold">Render timeline</h3>
        <button className="button size-10 px-0 hover:bg-raised" aria-label="Previous scene" disabled={!at} onClick={() => select(at - 1)}>
          <ChevronLeft size={18} />
        </button>
        <span className="text-sm text-soft tabular-nums">
          {at + 1} / {scenes.length}
        </span>
        <button className="button size-10 px-0 hover:bg-raised" aria-label="Next scene" disabled={at >= scenes.length - 1} onClick={() => select(at + 1)}>
          <ChevronRight size={18} />
        </button>
      </div>
      <div ref={strip} className="relative flex gap-2 overflow-x-auto p-1 [scrollbar-width:thin]">
        {scenes.map((scene, i) => {
          const render = renders.get(scene.id);
          const state = render?.status === "rendering" && project.paused ? "paused" : (render?.status ?? "planned");
          const color =
            state === "done" ? "bg-leaf" : state === "failed" ? "bg-rose" : state === "rendering" ? "beam" : state === "paused" ? "bg-amber" : "bg-line";
          const label = `Scene ${i + 1} · ${scene.title} · ${state}`;
          return (
            <button
              key={scene.id}
              aria-label={label}
              title={label}
              aria-pressed={at === i}
              onClick={() => select(i)}
              className="relative min-w-24 flex-1 cursor-pointer overflow-hidden rounded-lg border-2 border-transparent transition hover:border-soft aria-pressed:border-ember"
            >
              <Cover project={project} version={project.storyboard?.digest ?? null} scene={scene.id} className="block aspect-video w-full" />
              <span className="absolute bottom-1 left-1 rounded bg-black/85 px-1.5 text-xs font-medium tabular-nums">{String(i + 1).padStart(2, "0")}</span>
              <span className={`block h-1 ${color}`} />
            </button>
          );
        })}
      </div>
    </section>
  );
}
