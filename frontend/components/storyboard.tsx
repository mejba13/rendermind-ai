"use client";

import { useEffect, useRef, useState } from "react";
import { Findings } from "@/components/findings";
import { Still } from "@/components/still";
import { VisualForm } from "@/components/visual-form";
import { chaptersOf, editable, type Project, termNumber } from "@/lib/api";

const STATUS: Record<string, string> = { done: "Rendered", rendering: "Rendering", failed: "Failed" };

export function Storyboard({ project, start, onSaved }: { project: Project; start?: string | null; onSaved: () => Promise<void> }) {
  const board = project.storyboard!;
  const scenes = board.content.scenes;
  const [picked, setPicked] = useState(start && scenes.some((s) => s.id === start) ? start : scenes[0].id);
  const viewer = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const index = Math.max(0, scenes.findIndex((s) => s.id === picked));
  const scene = scenes[index];
  const renders = new Map(project.renders.map((r) => [r.scene_id, r]));
  const flagged = new Set(board.findings.map((f) => f.scene_id));

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      const typing = e.target instanceof Element && e.target.closest("input, textarea, select, video");
      if (!step || typing || e.metaKey || e.ctrlKey || e.altKey) return;
      e.preventDefault();
      setPicked((id) => scenes[Math.min(scenes.length - 1, Math.max(0, scenes.findIndex((s) => s.id === id) + step))].id);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [scenes]);

  // Scroll the list only. scrollIntoView would also move the page under the reader.
  useEffect(() => {
    const box = list.current;
    const row = box?.querySelector<HTMLElement>('[aria-current="true"]');
    if (!box || !row) return;
    const top = row.getBoundingClientRect().top - box.getBoundingClientRect().top;
    if (top < 40 || top > box.clientHeight - row.offsetHeight) box.scrollTop += top - box.clientHeight / 2;
  }, [picked]);

  const pick = (id: string) => {
    setPicked(id);
    const top = viewer.current?.getBoundingClientRect().top ?? 0;
    if (top < 0) viewer.current?.scrollIntoView({ block: "start" });
  };

  return (
    <div className="space-y-12">
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div ref={viewer} className="scroll-mt-4 space-y-5">
          <Still project={project} scene={scene} className="aspect-video w-full rounded-lg object-cover" />
          <div className="flex items-center justify-between gap-3">
            <p className="text-soft tabular-nums" aria-live="polite">
              <span className="sr-only">{scene.title}, </span>Scene {index + 1} of {scenes.length}
            </p>
            <div className="flex gap-2">
              <button className="button-quiet" disabled={index === 0} onClick={() => setPicked(scenes[index - 1].id)}>
                Previous
              </button>
              <button className="button-quiet" disabled={index === scenes.length - 1} onClick={() => setPicked(scenes[index + 1].id)}>
                Next
              </button>
            </div>
          </div>
          <section className="max-w-[70ch]">
            <h2 className="font-display text-2xl font-semibold">{scene.title}</h2>
            <p className="mt-2 text-lg leading-relaxed">{scene.narration}</p>
            {scene.evidence.map((e) => (
              <p key={e.line} className="mt-2 text-sm text-soft">
                {e.origin === "source" ? "Definition from your source" : "Definition added to your source, so check it"}, line {e.line}
              </p>
            ))}
            {board.findings
              .filter((f) => f.scene_id === scene.id)
              .map((f, i) => (
                <p key={i} className={`mt-3 ${f.severity === "blocking" ? "text-rose" : "text-amber"}`}>
                  {f.message}
                </p>
              ))}
          </section>
          {editable(project) && <VisualForm key={`${board.digest}-${scene.id}`} project={project} scene={scene} onSaved={onSaved} />}
        </div>

        <nav aria-label="Scenes" className="lg:relative">
          <div ref={list} tabIndex={-1} className="max-h-96 relative overflow-y-auto rounded-lg bg-panel lg:absolute lg:inset-x-0 lg:top-0 lg:max-h-full">
            {chaptersOf(scenes).map((chapter) => (
              <section key={chapter[0].id}>
                <h3 className="sticky top-0 z-10 bg-panel px-3 pt-4 pb-2 text-sm font-semibold text-soft">{chapter[0].title}</h3>
                <ul>
                  {chapter.map((s) => {
                    const r = renders.get(s.id);
                    const number = termNumber(s);
                    return (
                      <li key={s.id}>
                        <button onClick={() => pick(s.id)} aria-current={s.id === scene.id} className="grid w-full cursor-pointer grid-cols-[5.5rem_1fr] items-center gap-3 px-3 py-1.5 text-left hover:bg-raised/60 aria-[current=true]:bg-raised">
                          <Still project={project} scene={s} className="aspect-video w-full rounded-sm object-cover" />
                          <span className="min-w-0 text-sm">
                            <span className="line-clamp-2">{number ? `${number}. ${s.title}` : s.kind === "chapter" ? "Chapter opening" : s.title}</span>
                            {flagged.has(s.id) && <span className="block text-amber">Check</span>}
                            {r && <span className={`block ${r.status === "failed" ? "text-rose" : r.status === "done" ? "text-soft" : "text-ember"}`}>{STATUS[r.status] ?? r.status}</span>}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}
          </div>
        </nav>
      </div>

      <section>
        <h2 className="mb-3 text-lg font-semibold">Checks on this version</h2>
        <Findings items={board.findings} scenes={scenes} onPick={pick} />
      </section>
    </div>
  );
}
