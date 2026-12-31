"use client";

import { FileText, Upload } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useStudio } from "@/components/shell";
import { PasteLesson } from "@/components/paste-lesson";
import { PageHead } from "@/components/ui";
import { api, message, send, size, type StudioSettings } from "@/lib/api";
import { type Lesson, look } from "@/lib/lesson";
import { useApi } from "@/lib/use-api";

const STEPS = ["Source", "Details", "Output", "Start"];

export default function NewProduction() {
  const router = useRouter();
  const { reload } = useStudio();
  const { data: settings } = useApi<StudioSettings>("/settings");
  const { data: agents } = useApi<Record<string, string | null>>("/agents");
  const heading = useRef<HTMLHeadingElement>(null);
  const [step, setStep] = useState(0);
  const [paste, setPaste] = useState(true);
  const [sorting, setSorting] = useState(false);
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [title, setTitle] = useState("");
  const [audience, setAudience] = useState("");
  const [rights, setRights] = useState("owned");
  const [begin, setBegin] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const parts = useParts(lesson);
  const videos = parts?.length ?? 1;
  const limit = settings?.source_limit_bytes ?? 5_000_000;
  const go = (to: number) => {
    setStep(to);
    setError("");
    requestAnimationFrame(() => heading.current?.focus());
  };

  function switchTo(to: boolean) {
    if (to === paste) return;
    setPaste(to);
    setLesson(null);
    setError("");
  }

  async function choose(file: File | undefined) {
    if (!file) return;
    setError("");
    setLesson(null);
    if (!/\.(md|txt)$/i.test(file.name)) return setError("Only .md and .txt files work today.");
    if (file.size > limit) return setError(`This file is larger than ${size(limit)}.`);
    const found = look(file, await file.text());
    if (found.terms.length === 0) return setError("No terms found. Write each one on its own line, like the example.");
    setLesson(found);
    if (!title) setTitle(file.name.replace(/\.\w+$/, "").replaceAll(/[-_]+/g, " ").replace(/^./, (c) => c.toUpperCase()).slice(0, 80));
  }

  async function create() {
    if (!lesson) return;
    setBusy(true);
    setError("");
    const form = new FormData();
    form.set("title", title.trim());
    form.set("audience", audience.trim());
    form.set("rights", rights);
    form.set("file", lesson.file);
    let ids: string[];
    try {
      ({ ids } = await api<{ ids: string[] }>("/projects", { method: "POST", body: form }));
    } catch (e) {
      setError(message(e));
      setBusy(false);
      return;
    }
    // The project exists now, so a failed start is reported on its page, next to the start button.
    let started = true;
    if (begin) for (const id of ids) await api(`/projects/${id}/start`, send("POST")).catch(() => (started = false));
    await reload();
    router.push(ids.length > 1 ? "/projects" : `/projects/${ids[0]}${started ? "" : "?start=failed"}`);
  }

  const problems = Object.values(agents ?? {}).filter(Boolean);
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHead title="New production">{settings?.auto_approve ? "Four short steps. After that, the agents check the plan and the video is made on its own." : "Four short steps. Nothing renders in 4K before you approve the plan."}</PageHead>
      <ol aria-label="Steps" className="panel grid grid-cols-4 gap-3 p-4">
        {STEPS.map((name, i) => (
          <li key={name} aria-current={i === step ? "step" : undefined}>
            <button type="button" disabled={i >= step || busy} onClick={() => go(i)} className="block w-full cursor-pointer text-left disabled:cursor-default">
              <span className={`block h-1 rounded-full ${i < step ? "bg-leaf" : i === step ? "bg-ember" : "bg-line"}`} />
              <span className={`mt-2 block text-sm ${i === step ? "font-semibold text-ember" : "text-soft"}`}>
                {i + 1}. {name}
              </span>
            </button>
          </li>
        ))}
      </ol>

      <form
        className="panel p-5 md:p-8"
        onSubmit={(e) => {
          e.preventDefault();
          if (step < 3) go(step + 1);
          else void create();
        }}
      >
        {step === 0 && (
          <>
            <Title of={heading}>Add your lesson</Title>
            <div role="group" aria-label="How to add it" className="mt-5 inline-flex gap-1 rounded-xl bg-ink p-1">
              {[
                { paste: true, name: "Paste text" },
                { paste: false, name: "Upload a file" },
              ].map((o) => (
                <button key={o.name} type="button" aria-pressed={paste === o.paste} disabled={sorting} onClick={() => switchTo(o.paste)} className="min-h-11 cursor-pointer rounded-lg px-4 font-medium text-soft aria-pressed:bg-text aria-pressed:text-ink">
                  {o.name}
                </button>
              ))}
            </div>
            {paste ? (
              <PasteLesson
                limit={settings?.paste_limit ?? 30_000}
                onBusy={setSorting}
                onLesson={(found, about) => {
                  setLesson(found);
                  if (about) {
                    setTitle(about.title);
                    setAudience(about.audience);
                  }
                }}
              />
            ) : (
              <>
                <label
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => {
                    e.preventDefault();
                    void choose(e.dataTransfer.files[0]);
                  }}
                  className="mt-5 grid cursor-pointer place-items-center gap-2 rounded-2xl border-2 border-dashed border-line p-10 text-center hover:border-soft has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ember"
                >
                  {lesson ? <FileText aria-hidden className="size-8 text-ember" /> : <Upload aria-hidden className="size-8 text-soft" />}
                  <span className="text-lg font-medium break-all">{lesson ? lesson.file.name : "Drop a file here, or choose one"}</span>
                  <span className="text-soft">
                    {lesson ? `${lesson.terms.length} terms${lesson.chapters ? ` in ${lesson.chapters} chapters` : ""}, ${size(lesson.file.size)}. Choose again to replace it.` : `Markdown or text, up to ${size(limit)}`}
                  </span>
                  <input type="file" accept=".md,.txt" className="sr-only" onChange={(e) => void choose(e.target.files?.[0])} />
                </label>
                {lesson ? (
                  <p className="mt-4 text-soft">
                    Starts with {lesson.terms.slice(0, 4).join(", ")}
                    {lesson.terms.length > 4 && ` and ${lesson.terms.length - 4} more`}.
                  </p>
                ) : (
                  <div className="mt-5 text-soft">
                    <p>Write one term on each line. Chapter headings are optional.</p>
                    <pre className="mt-2 relative overflow-x-auto rounded-xl bg-ink p-4 font-sans text-text">{"## Chapter 1: Basics\n1. **Machine learning** — Systems that learn patterns from data."}</pre>
                  </div>
                )}
              </>
            )}
          </>
        )}

        {step === 1 && (
          <>
            <Title of={heading}>Describe the video</Title>
            <div className="mt-5 grid gap-5 sm:grid-cols-2">
              <label className="sm:col-span-2">
                <span className="mb-1 block">Title</span>
                <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={80} pattern=".*\S.*" className="field" />
              </label>
              <label>
                <span className="mb-1 block">Who is it for?</span>
                <input value={audience} onChange={(e) => setAudience(e.target.value)} required maxLength={80} pattern=".*\S.*" placeholder="Beginners" className="field" />
              </label>
              <label>
                <span className="mb-1 block">Rights to the material</span>
                <select value={rights} onChange={(e) => setRights(e.target.value)} className="field">
                  <option value="owned">I own it</option>
                  <option value="licensed">I have a licence</option>
                  <option value="public-domain">Public domain</option>
                </select>
              </label>
            </div>
          </>
        )}

        {step === 2 && (
          <>
            <Title of={heading}>Choose the output</Title>
            <div className="mt-5 space-y-6">
              <div>
                <h3 className="font-medium">Length</h3>
                <p className="mt-1 text-soft">
                  {videos > 1 ? `Your lesson becomes a series of ${videos} videos. ` : "Your lesson fits in one video. "}
                  Every video is 1 to 5 minutes long, and the studio cuts the lesson for you.
                </p>
                {parts && parts.length > 1 && (
                  <ol aria-label="Terms in each video" className="mt-4 flex flex-wrap gap-x-[3px] gap-y-3">
                    {parts.map((terms, i) => (
                      <li key={i} style={{ flexGrow: terms }} className="min-w-9 basis-0">
                        <span aria-hidden className="block h-5 rounded-[2px] bg-clay" />
                        <span className="mt-1 block text-sm text-soft tabular-nums">
                          <span className="sr-only">Video {i + 1}, terms: </span>
                          {terms}
                        </span>
                      </li>
                    ))}
                  </ol>
                )}
                {parts && parts.length > 1 && <p className="mt-1 text-sm text-soft">The number of terms in each video, in the order of your lesson</p>}
              </div>
              <Options
                legend="Format"
                options={[
                  { name: "YouTube, 16:9", detail: "3840×2160, 30 frames per second", ready: true },
                  { name: "Shorts, 9:16", detail: "Not built yet", ready: false },
                ]}
              />
              <Options
                legend="Template"
                options={[
                  { name: "Visual glossary", detail: "One scene for each term, grouped by chapter", ready: true },
                  { name: "Free-form lecture", detail: "Not built yet", ready: false },
                ]}
              />
              <Options
                legend="Captions"
                options={[
                  { name: "Separate track", detail: "Viewers can switch them off. SRT and VTT files included", ready: true },
                  { name: "Burned into the picture", detail: "Not built yet", ready: false },
                ]}
              />
              <div>
                <h3 className="font-medium">Narration</h3>
                <p className="mt-1 text-soft">
                  {settings ? `English, voice ${settings.voice.name} at ${settings.voice.speed}× speed. ${settings.host.name ? `${settings.host.name} teaches on screen.` : "No class host."}` : "Reading the voice settings…"}{" "}
                  These are studio settings and apply to every production.{" "}
                  <Link href="/settings" className="text-text underline underline-offset-4">
                    See settings
                  </Link>
                </p>
              </div>
            </div>
          </>
        )}

        {step === 3 && lesson && (
          <>
            <Title of={heading}>Check and start</Title>
            <dl className="mt-5 grid gap-x-6 gap-y-2 sm:grid-cols-[7rem_1fr]">
              {[
                ["Lesson", `${paste ? "Your pasted text" : lesson.file.name}, ${lesson.terms.length} terms`],
                ["Title", title],
                ["Audience", audience],
                ["Output", `${videos > 1 ? `${videos} videos` : "One video"}, 1 to 5 minutes each, in 4K for YouTube, 16:9, with separate captions`],
              ].map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-soft">{k}</dt>
                  <dd className="mb-2 break-words sm:mb-0">{v}</dd>
                </div>
              ))}
            </dl>
            <label className="mt-6 flex cursor-pointer items-start gap-3">
              <input type="checkbox" checked={begin} onChange={(e) => setBegin(e.target.checked)} className="mt-1 size-5 accent-ember" />
              <span>
                Start planning now
                <span className="block text-soft">Claude Code and Codex use your subscription limits. No paid API call is made.</span>
              </span>
            </label>
            {begin && problems.map((p) => (
              <p key={p} className="mt-4 text-amber">
                {p}
              </p>
            ))}
          </>
        )}

        {error && (
          <p role="alert" className="mt-5 text-rose">
            {error}
          </p>
        )}
        <div className="mt-8 flex justify-between gap-3">
          {step > 0 ? (
            <button type="button" disabled={busy} onClick={() => go(step - 1)} className="button-quiet">
              Back
            </button>
          ) : (
            <Link href="/projects" className="button-quiet">
              Cancel
            </Link>
          )}
          <button disabled={busy || sorting || !lesson} className="button-main">
            {step < 3 ? "Continue" : busy ? "Creating…" : begin ? (videos > 1 ? `Create ${videos} videos and start planning` : "Create and start planning") : videos > 1 ? `Create ${videos} projects` : "Create project"}
          </button>
        </div>
      </form>
    </div>
  );
}

/** The server cuts the lesson, so the number shown here is the number of videos it will make. */
function useParts(lesson: Lesson | null): number[] | null {
  const [found, setFound] = useState<{ lesson: Lesson; parts: number[] } | null>(null);
  useEffect(() => {
    if (!lesson) return;
    let current = true;
    const timer = setTimeout(async () => {
      const text = await lesson.file.text();
      const { parts } = await api<{ parts: number[] }>("/lessons/parts", send("POST", { text })).catch(() => ({ parts: [] }));
      // Without an answer the page names no number. Creating the videos then shows the real problem.
      if (current && parts.length > 0) setFound({ lesson, parts });
    }, 300);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [lesson]);
  return found?.lesson === lesson ? found!.parts : null;
}

function Title({ of, children }: { of: React.Ref<HTMLHeadingElement>; children: string }) {
  return (
    <h2 ref={of} tabIndex={-1} className="title outline-none">
      {children}
    </h2>
  );
}

function Options({ legend, options }: { legend: string; options: { name: string; detail: string; ready: boolean }[] }) {
  return (
    <fieldset>
      <legend className="mb-2 font-medium">{legend}</legend>
      <div className="grid gap-3 sm:grid-cols-2">
        {options.map((o) => (
          <label key={o.name} className={`flex items-start gap-3 rounded-2xl border p-4 ${o.ready ? "border-ember bg-raised" : "border-line text-soft"}`}>
            <input type="radio" name={legend} defaultChecked={o.ready} disabled={!o.ready} className="mt-1 size-4 accent-ember" />
            <span>
              <span className="block font-medium">{o.name}</span>
              <span className="block text-sm text-soft">{o.detail}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
