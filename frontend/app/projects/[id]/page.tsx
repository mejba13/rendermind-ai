"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { DecisionPanel } from "@/components/decision";
import { SignIn } from "@/components/sign-in";
import { Findings, Storyboard } from "@/components/storyboard";
import { api, ApiError, message, type Project, send, STAGES } from "@/lib/api";

const VIEWS = ["Screenplay", "Storyboard", "Video", "Activity"] as const;
type View = (typeof VIEWS)[number];

const RUNNING = ["planning", "storyboarding", "awaiting_plan_approval", "rendering", "assembling", "awaiting_final_approval"];
const blockingCount = (items: { severity: string }[] = []) => items.filter((f) => f.severity === "blocking").length;

export default function ProjectPage() {
  const { id } = useParams<{ id: string }>();
  const [project, setProject] = useState<Project | null>(null);
  const [signedOut, setSignedOut] = useState(false);
  const [error, setError] = useState("");
  const [view, setView] = useState<View>("Storyboard");

  const load = useCallback(
    () =>
      api<Project>(`/projects/${id}`).then(
        (p) => {
          setProject(p);
          setSignedOut(false);
          setError("");
        },
        (e: unknown) => (e instanceof ApiError && e.status === 401 ? setSignedOut(true) : setError(message(e))),
      ),
    [id],
  );

  useEffect(() => {
    if (signedOut) return;
    void load();
    const events = new EventSource(`/api/projects/${id}/events`);
    events.onmessage = () => void load();
    return () => events.close();
  }, [id, load, signedOut]);

  async function control(action: "start" | "pause" | "resume" | "cancel") {
    try {
      await api(`/projects/${id}/${action}`, send("POST"));
      await load();
    } catch (e) {
      setError(message(e));
    }
  }

  if (signedOut) return <SignIn onDone={() => setSignedOut(false)} />;
  if (!project) {
    return (
      <main className="px-4 py-10 text-soft md:px-8" role={error ? "alert" : undefined}>
        {error || "Loading production…"}
      </main>
    );
  }

  const scenes = project.storyboard?.content.scenes ?? [];
  const done = project.renders.filter((r) => r.status === "done").length;
  const drawing = project.stage === "planning" || project.stage === "storyboarding";
  const planBlocking = blockingCount(project.storyboard?.findings);

  return (
    <main className="mx-auto max-w-[96rem] space-y-8 px-4 py-8 md:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl font-semibold">{project.title}</h1>
          <p role="status" className="mt-1 text-soft">
            {STAGES[project.stage] ?? project.stage}
            {project.stage === "rendering" && `, ${done} of ${scenes.length} scenes finished`}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {project.stage === "rendering" && (
            <>
              <button className="button-quiet" onClick={() => control("pause")}>
                Pause after current scenes
              </button>
              <button className="button-quiet" onClick={() => control("resume")}>
                Resume
              </button>
            </>
          )}
          {RUNNING.includes(project.stage) ? (
            <button className="button-quiet" onClick={() => control("cancel")}>
              Cancel production
            </button>
          ) : (
            project.stage !== "approved" && (
              <button className="button-main" onClick={() => control("start")}>
                {project.stage === "created" ? "Start production" : "Continue production"}
              </button>
            )
          )}
        </div>
      </div>
      {(error || project.error) && (
        <p role="alert" className="rounded-md border border-rose/50 p-4 text-rose">
          {error || project.error}
        </p>
      )}

      {project.stage === "awaiting_plan_approval" && (
        <section aria-label="Your next step" className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-lg bg-panel p-5">
          <p className="mr-auto">
            <strong className="font-semibold text-amber">Your turn.</strong> The 4K render starts after you approve both parts.
          </p>
          {(["screenplay", "storyboard"] as const).map((gate) =>
            project.gates[gate].approved ? (
              <span key={gate} className="text-soft">
                {gate === "screenplay" ? "Screenplay" : "Storyboard"} approved
              </span>
            ) : (
              <button key={gate} className="button-quiet" onClick={() => setView(gate === "screenplay" ? "Screenplay" : "Storyboard")}>
                Review the {gate}
              </button>
            ),
          )}
        </section>
      )}

      <nav aria-label="Views" className="flex gap-6 overflow-x-auto border-b border-line">
        {VIEWS.map((v) => (
          <button key={v} onClick={() => setView(v)} aria-current={v === view ? "page" : undefined} className="min-h-11 cursor-pointer border-b-2 border-transparent text-soft aria-[current=page]:border-violet aria-[current=page]:text-text">
            {v}
          </button>
        ))}
      </nav>

      {view !== "Activity" && view !== "Video" && !project.storyboard && (
        <p className="text-soft">The agents have not finished a storyboard yet. This page updates by itself.</p>
      )}

      {view === "Screenplay" && project.storyboard && (
        <>
          {!drawing && <DecisionPanel project={project} gate="screenplay" blocking={planBlocking} onDone={load} />}
          <ol className="max-w-3xl space-y-6">
            {scenes.map((s) => (
              <li key={s.id} className={s.kind === "card" ? "" : "pt-6"}>
                <h2 className={s.kind === "card" ? "font-semibold" : "font-display text-2xl font-semibold"}>{s.title}</h2>
                <p className="mt-1 leading-relaxed text-soft">{s.kind === "card" ? s.body : s.narration}</p>
                {s.explanation && <p className="mt-2 border-l-2 border-violet pl-4 leading-relaxed">{s.explanation}</p>}
              </li>
            ))}
          </ol>
        </>
      )}

      {view === "Storyboard" && project.storyboard && (
        <>
          {!drawing && <DecisionPanel project={project} gate="storyboard" blocking={planBlocking} onDone={load} />}
          <Storyboard project={project} onSaved={load} />
        </>
      )}

      {view === "Video" &&
        (project.export ? (
          <div className="space-y-8">
            {project.export.revision !== project.storyboard?.revision && (
              <p className="text-amber">This video was made from version {project.export.revision}. The storyboard has changed since then.</p>
            )}
            <video controls preload="metadata" className="aspect-video w-full rounded-lg bg-black" src={`/api/projects/${id}/files/preview-1080p.mp4?v=${project.export.digest}`}>
              <track kind="captions" srcLang="en" label="English" src={`/api/projects/${id}/files/captions.vtt?v=${project.export.digest}`} />
            </video>
            <DecisionPanel project={project} gate="final" blocking={project.export.report.blocking} onDone={load} />
            <div className="grid gap-8 md:grid-cols-2">
              <section>
                <h2 className="mb-3 font-display text-xl font-semibold">Quality checks</h2>
                <Findings items={project.export.report.findings} />
                <h2 className="mt-6 mb-3 font-display text-xl font-semibold">Measured from the file</h2>
                <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1">
                  {Object.entries(project.export.report.measured).map(([k, v]) => (
                    <div key={k} className="contents">
                      <dt className="text-soft">{k.replaceAll("_", " ")}</dt>
                      <dd>{v}</dd>
                    </div>
                  ))}
                </dl>
              </section>
              <section>
                <h2 className="mb-3 font-display text-xl font-semibold">Download</h2>
                {!project.gates.final.approved && <p className="mb-3 text-amber">Not approved yet. Treat these files as drafts.</p>}
                <ul className="space-y-1">
                  {project.export.files.map((f) => (
                    <li key={f}>
                      <a href={`/api/projects/${id}/files/${f}`} download className="inline-flex min-h-11 items-center underline underline-offset-4">
                        {f}
                      </a>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          </div>
        ) : (
          <p className="text-soft">No video yet. Rendering starts after you approve the screenplay and the storyboard.</p>
        ))}

      {view === "Activity" && (
        <div className="grid gap-10 lg:grid-cols-2">
          <section>
            <h2 className="mb-3 font-display text-xl font-semibold">Events</h2>
            <ul className="space-y-2">
              {project.events.map((e) => (
                <li key={e.id} className="grid grid-cols-[6rem_1fr] gap-3">
                  <time className="text-soft">{new Date(e.at).toLocaleTimeString()}</time>
                  <span className="break-words">{e.message}</span>
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2 className="mb-3 font-display text-xl font-semibold">Agent runs</h2>
            <ul className="space-y-2">
              {project.attempts.map((a, i) => (
                <li key={i} className="grid grid-cols-[6rem_1fr_auto] gap-3">
                  <span>{a.role}</span>
                  <span className="break-words text-soft">
                    {a.provider === "claude_cli" ? "Claude Code" : "Codex"}, {a.model ?? "model not reported"}
                    {a.outcome !== "valid" && `, ${a.outcome}`}
                  </span>
                  <span className="text-soft">{Math.round(a.seconds)} s</span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </main>
  );
}
