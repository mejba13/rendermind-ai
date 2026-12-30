"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Activity } from "@/components/activity";
import { CancelButton } from "@/components/cancel";
import { DecisionPanel } from "@/components/decision";
import { Pipeline } from "@/components/pipeline";
import { RenderProgress } from "@/components/render-progress";
import { Screenplay } from "@/components/screenplay";
import { SignIn } from "@/components/sign-in";
import { Storyboard } from "@/components/storyboard";
import { Video } from "@/components/video";
import { api, ApiError, chaptersOf, message, type Project, send, STAGES } from "@/lib/api";

const VIEWS = ["screenplay", "storyboard", "video", "activity"] as const;
type View = (typeof VIEWS)[number];

const RUNNING = ["planning", "storyboarding", "awaiting_plan_approval", "rendering", "assembling", "awaiting_final_approval"];
const blockingCount = (items: { severity: string }[] = []) => items.filter((f) => f.severity === "blocking").length;

/** Opens the page on the thing that needs a person. */
function firstView(p: Project): View {
  if (p.stage === "awaiting_plan_approval") return p.gates.screenplay.approved ? "storyboard" : "screenplay";
  if (p.stage === "awaiting_final_approval" || p.stage === "approved") return "video";
  return p.storyboard ? "storyboard" : "activity";
}

function nextStep(p: Project): string | null {
  const { screenplay, storyboard } = p.gates;
  switch (p.stage) {
    case "created":
      return "Start production. The agents plan the pictures and write the explanations first.";
    case "planning":
      return "The agents are working. This page updates by itself.";
    case "storyboarding":
      return "The pictures are being drawn. You can start reading the screenplay now.";
    case "awaiting_plan_approval":
      if (screenplay.approved && storyboard.approved) return "Both parts are approved. Rendering starts in a moment.";
      if (screenplay.approved) return "One left: look at the pictures, then approve the storyboard. Rendering starts right after.";
      if (storyboard.approved) return "One left: read the screenplay, then approve it. Rendering starts right after.";
      return "Read the screenplay, then look at the storyboard. The 4K render starts after you approve both.";
    case "assembling":
      return "The scenes are being joined, and the real file is being checked.";
    case "awaiting_final_approval":
      return p.gates.final.digest
        ? "Watch the whole video, then approve it."
        : "The storyboard changed after this video was made. Approve the new version, then cancel and continue production.";
    case "approved":
      return "Your video is ready to download.";
    case "failed":
      return "Fix the problem below, then continue. Finished work is kept.";
    case "cancelled":
      return "Continue when you want. Finished work is kept.";
    default:
      return null;
  }
}

function useReadMarks(id: string): [string[], (ids: string[]) => void] {
  const key = `rendermind-read-${id}`;
  const [read, setRead] = useState<string[]>(() => {
    try {
      return typeof window === "undefined" ? [] : (JSON.parse(localStorage.getItem(key) ?? "[]") as string[]);
    } catch {
      return [];
    }
  });
  return [
    read,
    (ids) => {
      setRead(ids);
      localStorage.setItem(key, JSON.stringify(ids));
    },
  ];
}

export default function ProjectPage() {
  const { id } = useParams<{ id: string }>();
  const asked = useSearchParams().get("view");
  const [project, setProject] = useState<Project | null>(null);
  const [signedOut, setSignedOut] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [read, setRead] = useReadMarks(id);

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
    setBusy(true);
    try {
      await api(`/projects/${id}/${action}`, send("POST"));
      await load();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  if (signedOut) return <SignIn onDone={() => setSignedOut(false)} />;
  if (!project) {
    return (
      <main className="mx-auto max-w-[90rem] px-4 py-8 md:px-8">
        {error ? (
          <p role="alert" className="text-rose">
            {error} <Link href="/" className="underline underline-offset-4">Back to all productions</Link>
          </p>
        ) : (
          <div role="status" className="space-y-6">
            <span className="sr-only">Loading production</span>
            <div className="h-10 w-72 rounded-md bg-panel" />
            <div className="h-12 rounded-md bg-panel" />
            <div className="h-96 rounded-lg bg-panel" />
          </div>
        )}
      </main>
    );
  }

  const view = VIEWS.find((v) => v === asked) ?? firstView(project);
  const drawing = project.stage === "planning" || project.stage === "storyboarding";
  const planBlocking = blockingCount(project.storyboard?.findings);
  const parts = chaptersOf(project.storyboard?.content.scenes ?? []);
  const readParts = parts.filter(([head]) => read.includes(head.id)).length;
  const waiting: Partial<Record<View, boolean>> = {
    screenplay: project.stage === "awaiting_plan_approval" && !project.gates.screenplay.approved,
    storyboard: project.stage === "awaiting_plan_approval" && !project.gates.storyboard.approved,
    video: project.stage === "awaiting_final_approval",
  };

  return (
    <main className="mx-auto max-w-[90rem] space-y-8 px-4 py-6 md:px-8">
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
          <div className="max-w-[70ch]">
            <h1 className="font-display text-3xl font-semibold">{project.title}</h1>
            <p role="status" className="mt-1">
              <span className={project.stage.startsWith("awaiting") ? "font-semibold text-amber" : project.stage === "failed" ? "font-semibold text-rose" : "font-semibold"}>
                {STAGES[project.stage] ?? project.stage}.
              </span>{" "}
              <span className="text-soft">{nextStep(project)}</span>
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {project.stage === "rendering" && project.paused !== true && (
              <button className="button-quiet" disabled={busy} onClick={() => control("pause")}>
                Pause after current scenes
              </button>
            )}
            {project.stage === "rendering" && project.paused !== false && (
              <button className={project.paused ? "button-main" : "button-quiet"} disabled={busy} onClick={() => control("resume")}>
                Resume
              </button>
            )}
            {RUNNING.includes(project.stage) ? (
              <CancelButton onCancel={() => control("cancel")} />
            ) : (
              project.stage !== "approved" && (
                <button className="button-main" disabled={busy} onClick={() => control("start")}>
                  {project.stage === "created" ? "Start production" : "Continue production"}
                </button>
              )
            )}
          </div>
        </div>
        <Pipeline project={project} />
      </div>

      {(error || project.error) && (
        <p role="alert" className="rounded-md border border-rose/50 p-4 break-words text-rose">
          {error || project.error}
        </p>
      )}

      {project.stage === "rendering" && <RenderProgress project={project} />}

      <nav aria-label="Views" className="flex gap-4 overflow-x-auto sm:gap-6 border-b border-line">
        {VIEWS.map((v) => (
          <Link
            key={v}
            href={`?view=${v}`}
            scroll={false}
            aria-current={v === view ? "page" : undefined}
            className="flex min-h-11 shrink-0 items-center gap-2 border-b-2 border-transparent text-soft capitalize hover:text-text aria-[current=page]:border-violet aria-[current=page]:text-text"
          >
            {v}
            {waiting[v] && (
              <>
                <span aria-hidden className="size-2 rounded-full bg-amber" />
                <span className="sr-only normal-case">, needs your approval</span>
              </>
            )}
          </Link>
        ))}
      </nav>

      {(view === "screenplay" || view === "storyboard") && !project.storyboard && (
        <p className="text-soft">{project.stage === "created" ? "Nothing here yet. Start production first." : "The agents have not finished a storyboard yet. This page updates by itself."}</p>
      )}

      {view === "screenplay" && project.storyboard && (
        <>
          <Screenplay project={project} read={read} onRead={setRead} onSaved={load} />
          {!drawing && <DecisionPanel key="screenplay" project={project} gate="screenplay" blocking={planBlocking} progress={`${readParts} of ${parts.length} parts read`} onDone={load} />}
        </>
      )}

      {view === "storyboard" && project.storyboard && (
        <>
          <Storyboard project={project} onSaved={load} />
          {!drawing && <DecisionPanel key="storyboard" project={project} gate="storyboard" blocking={planBlocking} onDone={load} />}
        </>
      )}

      {view === "video" && (
        <>
          <Video project={project} />
          {project.export && <DecisionPanel key="final" project={project} gate="final" blocking={project.export.report.blocking} onDone={load} />}
        </>
      )}

      {view === "activity" && <Activity project={project} />}
    </main>
  );
}
