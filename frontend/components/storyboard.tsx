"use client";

import { useRef, useState } from "react";
import { api, type Finding, message, type Project, type Scene, send } from "@/lib/api";

function Still({ project, scene, className }: { project: Project; scene: Scene; className: string }) {
  const [missing, setMissing] = useState("");
  // The last drawing event is part of the key, so a missing picture is requested again once it exists.
  const drawn = project.events.find((e) => e.kind === "stills")?.id ?? 0;
  const key = `${project.storyboard!.digest}-${drawn}`;
  if (missing === key) {
    return <span className={`${className} grid place-items-center bg-raised p-2 text-center text-xs text-soft`}>{scene.title}</span>;
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={`/api/projects/${project.id}/scenes/${scene.id}/still?v=${key}`} alt="" loading="lazy" onError={() => setMissing(key)} className={className} />
  );
}

export function Findings({ items, scenes = [], onPick }: { items: Finding[]; scenes?: Scene[]; onPick?: (id: string) => void }) {
  if (items.length === 0) return <p className="text-soft">No problems found.</p>;
  return (
    <ul className="space-y-2">
      {items.map((f, i) => (
        <li key={i} className="grid max-w-4xl grid-cols-[5rem_1fr]">
          <span className={f.severity === "blocking" ? "font-semibold text-rose" : "font-semibold text-amber"}>
            {f.severity === "blocking" ? "Must fix" : "Check"}
          </span>
          <div>
            {f.scene_id && onPick && (
              <button className="cursor-pointer underline underline-offset-4" onClick={() => onPick(f.scene_id!)}>
                {scenes.find((s) => s.id === f.scene_id)?.title ?? f.scene_id}
              </button>
            )}
            <p className="text-soft">{f.message}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}

function VisualEditor({ project, scene, onSaved }: { project: Project; scene: Scene; onSaved: () => void }) {
  const [error, setError] = useState("");

  async function save(form: FormData) {
    try {
      const visual: unknown = JSON.parse(String(form.get("visual")));
      await api(`/projects/${project.id}/scenes/${scene.id}/visual`, send("PUT", { visual, base_digest: project.storyboard!.digest }));
      setError("");
      onSaved();
    } catch (e) {
      setError(e instanceof SyntaxError ? "This is not valid JSON. Check the commas and quotes." : message(e));
    }
  }

  return (
    <details className="mt-4">
      <summary className="cursor-pointer text-soft">Edit the picture</summary>
      <form action={save} className="mt-3 space-y-3">
        <label className="block">
          <span className="sr-only">Picture settings as JSON</span>
          <textarea name="visual" rows={10} spellCheck={false} defaultValue={JSON.stringify(scene.visual, null, 2)} className="field font-mono text-sm" />
        </label>
        <p className="text-sm text-soft">Saving makes a new version. You will need to approve it again.</p>
        {error && (
          <p role="alert" className="text-rose">
            {error}
          </p>
        )}
        <button className="button-quiet">Save new version</button>
      </form>
    </details>
  );
}

export function Storyboard({ project, onSaved }: { project: Project; onSaved: () => void }) {
  const board = project.storyboard!;
  const scenes = board.content.scenes;
  const [picked, setPicked] = useState(scenes[1]?.id ?? scenes[0].id);
  const preview = useRef<HTMLDivElement>(null);
  const scene = scenes.find((s) => s.id === picked) ?? scenes[0];
  const pick = (id: string) => {
    setPicked(id);
    preview.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  };
  const renders = new Map(project.renders.map((r) => [r.scene_id, r]));
  const reels: Scene[][] = [];
  for (const s of scenes) {
    if (s.kind !== "card" || reels.length === 0) reels.push([s]);
    else reels[reels.length - 1].push(s);
  }

  return (
    <div className="space-y-10">
      <div ref={preview} className="grid scroll-mt-4 gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <Still project={project} scene={scene} className="aspect-video w-full rounded-lg object-cover" />
        <section aria-live="polite">
          <h2 className="font-display text-2xl font-semibold">{scene.title}</h2>
          <p className="mt-3 text-lg leading-relaxed">{scene.narration}</p>
          {scene.evidence.map((e) => (
            <p key={e.line} className="mt-3 text-sm text-soft">
              {e.origin === "source" ? "From the source" : "Supplementary definition, needs your check"}, line {e.line}
            </p>
          ))}
          <VisualEditor key={`${board.digest}-${scene.id}`} project={project} scene={scene} onSaved={onSaved} />
        </section>
      </div>
      <section>
        <h2 className="mb-3 font-display text-xl font-semibold">Checks</h2>
        <Findings items={board.findings} scenes={scenes} onPick={pick} />
      </section>
      {reels.map((reel) => (
        <section key={reel[0].id} aria-label={reel[0].title}>
          <h2 className="mb-3 font-display text-lg font-semibold">{reel[0].title}</h2>
          <ul className="flex snap-x gap-1 overflow-x-auto pb-3">
            {reel.map((s) => {
              const r = renders.get(s.id);
              return (
                <li key={s.id} className="w-44 shrink-0 snap-start md:w-52">
                  <button onClick={() => pick(s.id)} aria-pressed={s.id === scene.id} className="block w-full cursor-pointer rounded-sm border-2 border-transparent text-left aria-pressed:border-violet">
                    <Still project={project} scene={s} className="aspect-video w-full object-cover" />
                    <span className="block truncate px-1 py-1.5 text-sm">{s.title}</span>
                  </button>
                  {r && (
                    <progress value={r.status === "done" ? 1 : r.done} max={r.status === "done" ? 1 : r.total || 1} aria-label={`${s.title} ${r.status}`} className="h-1 w-full accent-cyan" />
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
  );
}
