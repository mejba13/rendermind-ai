"use client";

import { useState } from "react";
import { api, chaptersOf, editable, message, type Project, type Scene, send, termNumber } from "@/lib/api";

const LIMITS = { min: 40, max: 1000 };

function Explanation({ project, scene, onSaved }: { project: Project; scene: Scene; onSaved: () => Promise<void> }) {
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (draft === null) {
    return (
      <div className="mt-2 flex items-start gap-3">
        <p className="leading-relaxed">{scene.explanation}</p>
        {editable(project) && (
          <button
            className="-mt-2.5 -mr-2 ml-auto min-h-11 shrink-0 cursor-pointer rounded-md px-2 text-sm text-soft underline underline-offset-4 hover:text-text"
            aria-label={`Edit the explanation of ${scene.title}`}
            onClick={() => setDraft(scene.explanation ?? "")}
          >
            Edit
          </button>
        )}
      </div>
    );
  }

  async function save() {
    setBusy(true);
    setError("");
    try {
      await api(`/projects/${project.id}/scenes/${scene.id}/explanation`, send("PUT", { explanation: draft, base_digest: project.storyboard!.digest }));
      await onSaved();
      setDraft(null);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  const length = draft.trim().length;
  const fits = length >= LIMITS.min && length <= LIMITS.max;
  return (
    <div className="mt-2">
      <label>
        <span className="sr-only">Explanation of {scene.title}</span>
        <textarea autoFocus rows={8} value={draft} onChange={(e) => setDraft(e.target.value)} className="field leading-relaxed" />
      </label>
      <p className={`mt-1 text-sm ${fits ? "text-soft" : "text-amber"}`}>
        {length} characters. Use {LIMITS.min} to {LIMITS.max}. Saving makes a new version that needs both approvals.
      </p>
      {error && (
        <p role="alert" className="mt-1 text-rose">
          {error}
        </p>
      )}
      <div className="mt-2 flex gap-2">
        <button className="button-main" disabled={busy || !fits || draft.trim() === scene.explanation} onClick={save}>
          {busy ? "Saving…" : "Save explanation"}
        </button>
        <button className="button-quiet" disabled={busy} onClick={() => setDraft(null)}>
          Discard
        </button>
      </div>
    </div>
  );
}

export function Screenplay({ project, read, onRead, onSaved }: { project: Project; read: string[]; onRead: (ids: string[]) => void; onSaved: () => Promise<void> }) {
  const [query, setQuery] = useState("");
  const chapters = chaptersOf(project.storyboard!.content.scenes);
  const needle = query.trim().toLowerCase();
  const match = (s: Scene) => `${s.title} ${s.body} ${s.explanation ?? ""}`.toLowerCase().includes(needle);
  const shown = chapters.map((c) => (needle ? c.filter(match) : c)).filter((c) => c.length > 0);

  return (
    <div className="grid gap-8 lg:grid-cols-[15rem_minmax(0,46rem)] lg:gap-14">
      <aside className="space-y-4 self-start lg:sticky lg:top-6">
        <label className="block">
          <span className="mb-1 block text-sm">Find a term</span>
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Attention" className="field" />
        </label>
        <nav aria-label="Chapters" className="hidden lg:block">
          <ol>
            {chapters.map(([head]) => (
              <li key={head.id}>
                <a href={`#${head.id}`} onClick={() => setQuery("")} className="flex min-h-9 items-center justify-between gap-3 rounded-md px-2 text-soft hover:bg-panel hover:text-text">
                  <span className="truncate">{head.title}</span>
                  {read.includes(head.id) && <span className="text-sm text-clay">Read</span>}
                </a>
              </li>
            ))}
          </ol>
        </nav>
      </aside>

      <div className="space-y-14">
        {shown.length === 0 && <p className="text-soft">No term matches “{query}”.</p>}
        {shown.map((chapter) => {
          const [head] = chapter;
          const done = read.includes(head.id);
          return (
            <section key={head.id} id={head.id} aria-label={head.title} className="scroll-mt-6">
              {chapter.map((s) =>
                s.kind === "card" ? (
                  <article key={s.id} className="grid grid-cols-[2rem_1fr] gap-x-3 border-t border-line/60 py-5 first:border-0">
                    <span className="text-soft tabular-nums">{termNumber(s)}</span>
                    <div>
                      <h3 className="text-lg leading-snug font-semibold">{s.title}</h3>
                      <p className="mt-1.5 leading-relaxed text-soft">{s.body}</p>
                      {s.explanation && <Explanation project={project} scene={s} onSaved={onSaved} />}
                    </div>
                  </article>
                ) : (
                  <header key={s.id} className="pb-3">
                    <h2 className="font-display text-2xl font-semibold">{s.title}</h2>
                    <p className="mt-1.5 leading-relaxed">{s.narration}</p>
                  </header>
                ),
              )}
              {!needle && (
                <label className="mt-2 inline-flex min-h-11 cursor-pointer items-center gap-3 rounded-md bg-panel px-4 has-checked:text-clay">
                  <input type="checkbox" checked={done} onChange={() => onRead(done ? read.filter((i) => i !== head.id) : [...read, head.id])} className="size-4 accent-clay" />
                  I read this part
                </label>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
