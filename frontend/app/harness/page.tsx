"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { AgentRuns } from "@/components/agent-runs";
import { Artifacts } from "@/components/artifacts";
import { HarnessGraph } from "@/components/harness-graph";
import { RenderProgress } from "@/components/render-progress";
import { useStudio } from "@/components/shell";
import { DemoBadge, Loading, PageHead, Panel, Problem, Segmented, StageLabel, StateLabel } from "@/components/ui";
import { duration, type Learned, type Project, sentence } from "@/lib/api";
import { lifecycle, nextStep, ROLES, RUNNERS, runsOf, type State } from "@/lib/pipeline";
import { useApi } from "@/lib/use-api";
import { featured, useProject } from "@/lib/use-project";

/** Opens on the role that is working, or on the one that waits for a person. */
function busiest(p: Project): string {
  const order: State[] = ["working", "stopped", "yours", "paused"];
  for (const state of order) {
    const found = ROLES.find((r) => r.state(p) === state);
    if (found) return found.id;
  }
  return "knowledge";
}

export default function Harness() {
  const { projects, error: listError } = useStudio();
  const router = useRouter();
  const asked = useSearchParams().get("project");
  const id = asked ?? (projects ? featured(projects)?.id : undefined) ?? null;
  const { project, error } = useProject(id);
  const [picked, setPicked] = useState<string | null>(null);

  const problem = error || listError;
  return (
    <div className="space-y-5">
      <PageHead
        title="Harness"
        actions={
          projects &&
          projects.length > 0 && (
            <label className="block">
              <span className="sr-only">Production</span>
              <select
                value={id ?? ""}
                onChange={(e) => {
                  setPicked(null);
                  router.replace(`/harness?project=${e.target.value}`, { scroll: false });
                }}
                className="field max-w-80"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                    {p.demo ? " (demo)" : ""}
                  </option>
                ))}
              </select>
            </label>
          )
        }
      >
        Inspect the production pipeline, agent tasks and generated outputs.
      </PageHead>
      {problem && <Problem>{problem}</Problem>}
      {projects?.length === 0 && (
        <div className="panel p-8 text-soft">
          Nothing to show yet.{" "}
          <Link href="/new" className="text-text underline underline-offset-4">
            Start a production
          </Link>{" "}
          to see the agents at work.
        </div>
      )}
      {!project && !problem && projects?.length !== 0 && <Loading label="the harness" className="h-[34rem]" />}
      {project && <Board project={project} picked={picked ?? busiest(project)} onPick={setPicked} />}
    </div>
  );
}

function Board({ project, picked, onPick }: { project: Project; picked: string; onPick: (id: string) => void }) {
  const stages = lifecycle(project);
  const done = stages.filter((s) => s.state === "done").length;
  return (
    <>
      <section aria-label="Orchestration" className="panel p-4 md:p-6">
        <div className="mb-6 flex flex-col justify-between gap-x-10 gap-y-3 lg:flex-row lg:items-end">
          <div className="min-w-0">
            <h2 className="title">
              <Link href={`/projects/${project.id}`} className="hover:underline hover:underline-offset-4">
                {project.title}
              </Link>{" "}
              {project.demo && <DemoBadge />}
            </h2>
            <p className="mt-1">
              <StageLabel stage={project.stage} paused={project.paused} />
              <span className="text-soft">. {nextStep(project)}</span>
            </p>
          </div>
          <div className="w-full shrink-0 rounded-xl bg-ink/70 p-4 lg:w-56">
            <p className="text-sm text-soft">
              {done} of {stages.length} steps done
            </p>
            <progress value={done} max={stages.length} aria-label="Steps done" className="meter mt-2 h-1.5 w-full" />
          </div>
        </div>
        {project.error && <p className="mb-6 break-words text-rose">{project.error}</p>}
        <HarnessGraph project={project} picked={picked} onPick={onPick} />
        <RoleDetail project={project} id={picked} />
      </section>
      {project.stage === "rendering" && <RenderProgress project={project} />}
      <SignIns />
      <Lessons />
      <div className="grid items-start gap-5 xl:grid-cols-2">
        <div className="space-y-5">
          <Panel title="Agent runs">
            <AgentRuns attempts={project.attempts} />
          </Panel>
          <Panel title="Outputs">
            <Artifacts project={project} />
          </Panel>
        </div>
        <Log project={project} />
      </div>
    </>
  );
}

function RoleDetail({ project, id }: { project: Project; id: string }) {
  const role = ROLES.find((r) => r.id === id)!;
  const runs = runsOf(project, role);
  const rejected = runs.filter((r) => r.outcome !== "valid").length;
  const names = (ids: string[]) => ids.map((n) => ROLES.find((r) => r.id === n)!.name).join(", ");
  const next = ROLES.filter((r) => r.needs.includes(id)).map((r) => r.id);
  const facts: [string, string][] = [
    ["Runs on", role.runner === "none" ? "Nothing yet" : `${RUNNERS[role.runner]}. ${role.tool}`],
    ["Waits for", names(role.needs) || "Nothing"],
    ["Hands over to", names(next) || "Nothing"],
    ["Latest output", role.output(project) ?? "None yet"],
  ];
  if (role.attempts) {
    const seconds = runs.reduce((n, r) => n + r.seconds, 0);
    facts.push(["Runs", runs.length ? `${runs.length}, ${rejected} failed or rejected, ${duration(seconds)} in total` : "None recorded"]);
  }
  return (
    <div aria-live="polite" className="mt-6 grid gap-x-10 gap-y-4 border-t border-line pt-5 lg:grid-cols-[20rem_1fr]">
      <div>
        <h3 className="section-title">{role.name}</h3>
        <p className="mt-1">
          <StateLabel state={role.state(project)} />
        </p>
        <p className="mt-2 text-soft">{role.job}</p>
      </div>
      <dl className="grid content-start gap-x-6 gap-y-2 sm:grid-cols-[8rem_1fr]">
        {facts.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-soft">{k}</dt>
            <dd className="mb-1 break-words sm:mb-0">{v}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/** Feedback from earlier checks. It changes the next prompt, and nothing else. */
function Lessons() {
  const { data } = useApi<Learned>("/learning", 60000);
  if (!data) return null;
  return (
    <Panel title="What the agents learned">
      <p className="max-w-[70ch] text-soft">
        {data.checks === 0
          ? "No fact check has run yet."
          : `${data.clean} of the last ${data.checks} fact checks found no problem. When the same kind of mistake comes back, its advice goes into the next plan. No model is trained.`}
      </p>
      {data.checks > 0 && data.notes.length === 0 && <p className="mt-3">No repeated mistake is recorded yet. Notes appear here after new videos are planned.</p>}
      {data.notes.length > 0 && (
        <dl className="mt-5 grid gap-x-10 gap-y-5 md:grid-cols-2">
          {data.notes.map((n) => (
            <div key={n.kind} className="border-t border-line/60 pt-4">
              <dt className="flex justify-between gap-4 font-medium">
                {n.title}
                <span className="shrink-0 font-normal text-soft tabular-nums">{n.count} times</span>
              </dt>
              <dd className="mt-1 max-w-[60ch] text-soft">{n.advice}</dd>
            </div>
          ))}
        </dl>
      )}
    </Panel>
  );
}

function SignIns() {
  const { data, error } = useApi<Record<string, string | null>>("/agents", 60000);
  return (
    <ul className="grid gap-5 sm:grid-cols-2">
      {(["claude_cli", "codex_cli"] as const).map((id) => {
        const problem = error || data?.[id];
        return (
          <li key={id} className="panel flex flex-wrap items-center justify-between gap-x-6 gap-y-1 p-5">
            <span className="flex items-center gap-3 font-semibold">
              <span aria-hidden className={`h-5 w-1.5 rounded-full ${id === "claude_cli" ? "bg-claude" : "bg-codex"}`} />
              {RUNNERS[id]}
            </span>
            <span className={problem ? "text-rose" : "text-soft"}>{problem || (data ? "Signed in with your subscription" : "Checking sign-in…")}</span>
          </li>
        );
      })}
    </ul>
  );
}

const PROBLEM_KINDS = ["failure", "control"];

function Log({ project }: { project: Project }) {
  const [show, setShow] = useState<"all" | "problems">("all");
  const events = project.events.filter((e) => show === "all" || PROBLEM_KINDS.includes(e.kind));
  const findings = project.storyboard?.findings ?? [];
  return (
    <Panel title="Event log">
      <Segmented
        label="Show events"
        value={show}
        onChange={setShow}
        options={[
          { value: "all", label: "Everything" },
          { value: "problems", label: "Problems and controls", count: project.events.filter((e) => PROBLEM_KINDS.includes(e.kind)).length },
        ]}
      />
      {findings.length > 0 && (
        <p className="mt-4 text-amber">
          {findings.length} open {findings.length === 1 ? "finding" : "findings"} in the storyboard.{" "}
          <Link href={`/projects/${project.id}?view=screenplay`} className="underline underline-offset-4">
            Read them
          </Link>
        </p>
      )}
      {events.length === 0 && <p className="mt-4 text-soft">No failure, pause or cancel in the last 60 events.</p>}
      <ol tabIndex={0} aria-label="Events" className="mt-4 max-h-96 space-y-2 relative overflow-y-auto">
        {events.map((e) => (
          <li key={e.id} className="grid gap-x-3 sm:grid-cols-[8.5rem_1fr]">
            <time dateTime={e.at} className="text-sm leading-6 text-soft tabular-nums">
              {new Date(e.at).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
            </time>
            <span className={`break-words ${e.kind === "failure" ? "text-rose" : ""}`}>{sentence(e.message)}</span>
          </li>
        ))}
      </ol>
    </Panel>
  );
}
