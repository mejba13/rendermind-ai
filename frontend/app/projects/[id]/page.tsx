"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Activity } from "@/components/activity";
import { Artifacts } from "@/components/artifacts";
import { CancelButton } from "@/components/cancel";
import { DecisionPanel } from "@/components/decision";
import { DeleteButton } from "@/components/delete";
import { Lifecycle } from "@/components/lifecycle";
import { Pipeline } from "@/components/pipeline";
import { RenderProgress } from "@/components/render-progress";
import { Revisions } from "@/components/revisions";
import { Screenplay } from "@/components/screenplay";
import { useStudio } from "@/components/shell";
import { Storyboard } from "@/components/storyboard";
import { DemoBadge, Loading, Panel, StageLabel } from "@/components/ui";
import { Video } from "@/components/video";
import { Voice } from "@/components/voice";
import { api, chaptersOf, message, type Project, send, sentence } from "@/lib/api";
import { nextStep } from "@/lib/pipeline";
import { useProject } from "@/lib/use-project";

const VIEWS = ["overview", "screenplay", "storyboard", "voice", "video", "versions", "activity"] as const;
type View = (typeof VIEWS)[number];

const RUNNING = ["planning", "storyboarding", "awaiting_plan_approval", "rendering", "assembling", "awaiting_final_approval"];
const blockingCount = (items: { severity: string }[] = []) => items.filter((f) => f.severity === "blocking").length;

/** Opens the page on the thing that needs a person. */
function firstView(p: Project): View {
  if (p.stage === "awaiting_plan_approval") return p.gates.screenplay.approved ? "storyboard" : "screenplay";
  if (p.stage === "awaiting_final_approval" || p.stage === "approved") return "video";
  return "overview";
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

/** On a phone the tabs scroll sideways, so the open one must be moved into sight. */
const showTab = (tab: HTMLAnchorElement | null) => {
  if (tab?.parentElement) tab.parentElement.scrollLeft = tab.offsetLeft - 16;
};

export default function ProjectPage() {
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const router = useRouter();
  const { reload: reloadStudio } = useStudio();
  const asked = params.get("view");
  const { project, error: loadError, reload: load } = useProject(id);
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false);
  const [read, setRead] = useReadMarks(id);
  const error = actionError || loadError;

  async function control(action: "start" | "pause" | "resume" | "cancel") {
    setBusy(true);
    setActionError("");
    try {
      await api(`/projects/${id}/${action}`, send("POST"));
      await load();
    } catch (e) {
      setActionError(message(e));
    } finally {
      setBusy(false);
    }
  }

  if (!project) {
    if (!error) return <Loading label="production" className="h-[36rem]" />;
    return (
      <p role="alert" className="text-rose">
        {error}{" "}
        <Link href="/projects" className="underline underline-offset-4">
          Back to all projects
        </Link>
      </p>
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
    <div className="space-y-6">
      <div className="studio-head panel space-y-6 p-5 md:p-6">
        <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
          <div className="min-w-0 max-w-[70ch]">
            <Link href="/projects" className="mb-3 inline-block text-sm font-medium text-ember hover:underline">← Projects</Link>
            <h1 className="title">
              {project.title} {project.demo && <DemoBadge />}
            </h1>
            <p role="status" className="mt-2">
              <StageLabel stage={project.stage} paused={project.paused} />
              <span className="text-soft">. {nextStep(project)}</span>
            </p>
            {project.demo && <p className="mt-1 text-soft">A real sample video from development. You can watch and download it, but not run it again.</p>}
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
            {project.demo ? null : RUNNING.includes(project.stage) ? (
              <CancelButton onCancel={() => control("cancel")} />
            ) : (
              project.stage !== "approved" && (
                <button className="button-main" disabled={busy} onClick={() => control("start")}>
                  {project.stage === "created" ? "Start production" : "Continue production"}
                </button>
              )
            )}
            <DeleteButton
              project={project}
              className="button gap-2 text-soft hover:bg-raised hover:text-rose"
              onDeleted={() => {
                router.replace("/videos");
                void reloadStudio();
              }}
            />
          </div>
        </div>
        <Pipeline project={project} />
      </div>

      {params.get("start") === "failed" && project.stage === "created" && !error && (
        <p role="alert" className="rounded-xl border border-amber/50 p-4 text-amber">
          The project is saved, but planning did not start. Select “Start production” to try again and see the reason.
        </p>
      )}

      {(error || project.error) && (
        <p role="alert" className="rounded-md border border-rose/50 p-4 break-words text-rose">
          {error || project.error}
        </p>
      )}

      {project.stage === "rendering" && <RenderProgress project={project} />}

      <nav aria-label="Views" className="flex gap-1 relative overflow-x-auto rounded-xl border border-line/60 bg-panel p-1.5 [scrollbar-width:thin]">
        {VIEWS.map((v) => (
          <Link
            key={v}
            ref={v === view ? showTab : undefined}
            href={`?view=${v}`}
            scroll={false}
            aria-current={v === view ? "page" : undefined}
            className="flex min-h-10 shrink-0 items-center gap-2 rounded-lg px-3.5 font-medium text-soft capitalize transition-colors hover:text-text aria-[current=page]:bg-ember/15 aria-[current=page]:text-ember"
          >
            {v}
            {waiting[v] && (
              <>
                <span aria-hidden className="size-2 rounded-full bg-amber" />
                <span className="sr-only normal-case">, not approved yet</span>
              </>
            )}
          </Link>
        ))}
      </nav>

      {view === "overview" && (
        <>
          <Panel title="Production pipeline">
            <div className="mt-6">
              <Lifecycle project={project} />
            </div>
          </Panel>
          <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
            <Panel title="Outputs">
              <Artifacts project={project} />
            </Panel>
            <Panel title="Latest activity" more={{ href: "?view=activity", label: "Everything" }}>
              <ol className="space-y-3">
                {project.events.slice(0, 5).map((e) => (
                  <li key={e.id}>
                    <span className="block break-words">{sentence(e.message)}</span>
                    <time dateTime={e.at} className="text-sm text-soft">
                      {new Date(e.at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}
                    </time>
                  </li>
                ))}
              </ol>
              <Link href={`/harness?project=${project.id}`} className="button-quiet mt-5 w-full">
                View in the harness
              </Link>
            </Panel>
          </div>
        </>
      )}

      {view === "voice" && <Voice project={project} />}
      {view === "versions" && <Revisions projectId={project.id} version={project.storyboard?.digest ?? null} />}

      {(view === "screenplay" || view === "storyboard") && !project.storyboard && (
        <p className="text-soft">{project.stage === "created" ? "Nothing here yet. Start production first." : "The agents have not finished a storyboard yet. This page updates by itself."}</p>
      )}

      {view === "screenplay" && project.storyboard && (
        <>
          <Screenplay project={project} read={read} onRead={setRead} onSaved={load} />
          {!drawing && !project.demo && <DecisionPanel key="screenplay" project={project} gate="screenplay" blocking={planBlocking} progress={`${readParts} of ${parts.length} parts read`} onDone={load} />}
        </>
      )}

      {view === "storyboard" && project.storyboard && (
        <>
          <Storyboard key={params.get("scene")} project={project} start={params.get("scene")} onSaved={load} />
          {!drawing && !project.demo && <DecisionPanel key="storyboard" project={project} gate="storyboard" blocking={planBlocking} onDone={load} />}
        </>
      )}

      {view === "video" && (
        <>
          <Video project={project} onChanged={load} />
          {project.export && <DecisionPanel key="final" project={project} gate="final" blocking={project.export.report.blocking} onDone={load} />}
        </>
      )}

      {view === "activity" && <Activity project={project} />}
    </div>
  );
}
