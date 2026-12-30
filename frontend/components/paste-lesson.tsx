"use client";

import { LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, type LessonDraft, message, send } from "@/lib/api";
import { type Lesson, look, outline } from "@/lib/lesson";

const LEAST = 80;
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));
const fileOf = (text: string) => new File([text], "pasted-lesson.md", { type: "text/markdown" });

/** Any text goes in. The lesson editor sorts it, the fact checker reads it, and the person sees the result. */
export function PasteLesson({ limit, onLesson, onBusy }: { limit: number; onLesson: (lesson: Lesson | null, about?: { title: string; audience: string }) => void; onBusy: (busy: boolean) => void }) {
  const [text, setText] = useState("");
  const [sorted, setSorted] = useState<{ text: string; notes: string[] } | null>(null);
  const [step, setStep] = useState("");
  const [error, setError] = useState("");
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      onBusy(false);
    };
  }, [onBusy]);

  function show(next: string, notes: string[]) {
    const lesson = look(fileOf(next), next);
    setSorted({ text: next, notes });
    onLesson(lesson.terms.length ? lesson : null);
  }

  async function sort() {
    setError("");
    if (look(fileOf(text), text).terms.length > 0) return show(text, []);
    setStep("Starting");
    onBusy(true);
    try {
      const { id } = await api<{ id: string }>("/lessons", send("POST", { text }));
      for (;;) {
        await wait(1500);
        if (!alive.current) return;
        const draft = await api<LessonDraft>(`/lessons/${id}`);
        if (draft.state === "failed") throw new Error(draft.error ?? "The agents could not sort this text.");
        if (draft.result) {
          const { text: next, notes, title, audience } = draft.result;
          setSorted({ text: next, notes });
          onLesson(look(fileOf(next), next), { title, audience });
          return;
        }
        setStep(draft.step);
      }
    } catch (e) {
      if (alive.current) setError(message(e));
    } finally {
      if (alive.current) {
        setStep("");
        onBusy(false);
      }
    }
  }

  if (sorted) {
    const groups = outline(sorted.text);
    const count = groups.reduce((n, g) => n + g.terms.length, 0);
    return (
      <div className="mt-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-lg font-medium">
            {count} {count === 1 ? "term" : "terms"} in {groups.length} {groups.length === 1 ? "chapter" : "chapters"}
          </p>
          <button
            type="button"
            className="button-quiet"
            onClick={() => {
              setSorted(null);
              onLesson(null);
            }}
          >
            Change my text
          </button>
        </div>
        {sorted.notes.length > 0 && (
          <div className="rounded-xl bg-ink p-4">
            <h3 className="font-medium">Notes from the agents</h3>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-soft">
              {sorted.notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          </div>
        )}
        <div tabIndex={0} role="region" aria-label="Sorted lesson" className="relative max-h-96 space-y-6 overflow-y-auto rounded-xl bg-ink p-4">
          {groups.map((g, i) => (
            <section key={`${i}-${g.title}`}>
              {g.title && <h3 className="text-lg font-semibold">{g.title}</h3>}
              <dl className="mt-2 space-y-3">
                {g.terms.map((t, n) => (
                  <div key={`${n}-${t.name}`}>
                    <dt className="font-medium">{t.name}</dt>
                    <dd className="text-soft">{t.definition}</dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}
        </div>
        <details>
          <summary className="min-h-11 cursor-pointer py-2 font-medium">Edit the sorted text</summary>
          <textarea aria-label="Sorted text" value={sorted.text} onChange={(e) => show(e.target.value, sorted.notes)} rows={14} className="field mt-2 h-auto py-3" />
          <p className="mt-2 text-sm text-soft">The fact checker reads your changes again when the video is planned.</p>
        </details>
      </div>
    );
  }

  const length = text.trim().length;
  return (
    <div className="mt-5">
      <label>
        <span className="mb-2 block text-soft">Paste an article, notes, a transcript or a list. One agent sorts it into chapters and terms. A second agent checks every definition.</span>
        <textarea value={text} onChange={(e) => setText(e.target.value)} disabled={step !== ""} rows={12} placeholder="Paste your content here" className="field h-auto py-3" />
      </label>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <p className={`text-sm tabular-nums ${length > limit ? "text-rose" : "text-soft"}`}>
          {length.toLocaleString()} of {limit.toLocaleString()} characters{length > 0 && length < LEAST && `, at least ${LEAST} needed`}
        </p>
        <button type="button" onClick={() => void sort()} disabled={step !== "" || length < LEAST || length > limit} className="button-main gap-2">
          {step && <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />}
          {step ? "Working…" : "Sort and check"}
        </button>
      </div>
      <p role="status" className="mt-3 text-soft">
        {step && `${step}. This takes a few minutes for a long text.`}
      </p>
      {error && (
        <p role="alert" className="mt-3 text-rose">
          {error}
        </p>
      )}
    </div>
  );
}
