"use client";

import { Bot, CircleDashed, Cpu, UserCheck } from "lucide-react";
import type { Project } from "@/lib/api";
import { type Role, ROLES, type Runner, RUNNERS, type State, STATE_WORDS } from "@/lib/pipeline";
import { StateDot, StateLabel } from "@/components/ui";

/** Column (0 to 6) and height (percent) of every role on the board. */
const PLACE: Record<string, [number, number]> = {
  knowledge: [0, 30],
  research: [0, 90],
  screenplay: [1, 10],
  storyboard: [1, 50],
  packaging: [1, 90],
  "fact-check": [2, 30],
  "scene-planning": [2, 90],
  "gate-plan": [3, 50],
  environment: [4, 10],
  character: [4, 50],
  voiceover: [4, 90],
  animation: [5, 30],
  subtitle: [5, 90],
  qa: [6, 10],
  "gate-final": [6, 50],
  publishing: [6, 90],
};
const WIDTH = 12.4;
const HEIGHT = 19;
const x = (column: number) => WIDTH / 2 + column * ((100 - WIDTH) / 6);

const LANES: { name: string; ids: string[] }[] = [
  { name: "Prepare", ids: ["knowledge", "research"] },
  { name: "Plan", ids: ["screenplay", "storyboard", "packaging", "fact-check", "scene-planning"] },
  { name: "Approval", ids: ["gate-plan"] },
  { name: "Produce", ids: ["environment", "character", "voiceover", "animation", "subtitle"] },
  { name: "Finish", ids: ["qa", "gate-final", "publishing"] },
];

const ICONS: Record<Runner, typeof Bot> = { claude_cli: Bot, codex_cli: Bot, local: Cpu, person: UserCheck, none: CircleDashed };
const role = (id: string) => ROLES.find((r) => r.id === id)!;

function path(from: string, to: string): string {
  const [[c1, y1], [c2, y2]] = [PLACE[from], PLACE[to]];
  if (c1 === c2) {
    const down = y2 > y1 ? 1 : -1;
    return `M ${x(c1)} ${y1 + (down * HEIGHT) / 2} V ${y2 - (down * HEIGHT) / 2}`;
  }
  const [a, b] = [x(c1) + WIDTH / 2, x(c2) - WIDTH / 2];
  const middle = (a + b) / 2;
  return `M ${a} ${y1} C ${middle} ${y1} ${middle} ${y2} ${b} ${y2}`;
}

function edgeClass(from: State, to: State): string {
  if (to === "planned") return "stroke-line [stroke-dasharray:3_5]";
  if (to === "working") return "stroke-ember flow";
  if (to === "yours") return "stroke-amber";
  return from === "done" && to === "done" ? "stroke-clay/60" : "stroke-line";
}

function Node({ item, state, picked, onPick }: { item: Role; state: State; picked: boolean; onPick: () => void }) {
  const Icon = ICONS[item.runner];
  const frame = state === "working" ? "beam" : picked ? "bg-text" : state === "yours" ? "bg-amber" : "bg-line/70 hover:bg-soft/60";
  return (
    <button onClick={onPick} aria-pressed={picked} className={`h-full w-full cursor-pointer rounded-xl p-[1.5px] text-left transition-colors ${frame} ${picked ? "shadow-[0_0_0_3px_rgb(247_242_239/0.18)]" : ""}`}>
      <span className={`flex h-full flex-col justify-center gap-1 rounded-[0.4rem] px-2.5 py-2 ${item.runner === "none" ? "bg-panel" : "bg-raised"}`}>
        <span className="flex items-center justify-between gap-2">
          <Icon aria-hidden className={`size-4 shrink-0 ${item.runner === "none" ? "text-soft/60" : "text-soft"}`} />
          <StateDot state={state} />
        </span>
        <span className={`text-sm leading-tight font-semibold ${item.runner === "none" ? "text-soft" : ""}`}>{item.name}</span>
        <span className="truncate text-xs text-soft">{RUNNERS[item.runner]}</span>
      </span>
    </button>
  );
}

export function HarnessGraph({ project, picked, onPick }: { project: Project; picked: string; onPick: (id: string) => void }) {
  const states = Object.fromEntries(ROLES.map((r) => [r.id, r.state(project)]));
  return (
    <div className="@container">
      <div className="relative hidden h-[25rem] @4xl:block">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden className="absolute inset-0 size-full overflow-visible">
          {ROLES.flatMap((r) =>
            r.needs.map((n) => <path key={`${n}-${r.id}`} d={path(n, r.id)} fill="none" strokeWidth="2" vectorEffect="non-scaling-stroke" className={edgeClass(states[n], states[r.id])} />),
          )}
        </svg>
        {ROLES.map((r) => (
          <div key={r.id} className="absolute -translate-1/2" style={{ left: `${x(PLACE[r.id][0])}%`, top: `${PLACE[r.id][1]}%`, width: `${WIDTH}%`, height: `${HEIGHT}%` }}>
            <Node item={r} state={states[r.id]} picked={picked === r.id} onPick={() => onPick(r.id)} />
          </div>
        ))}
      </div>
      <ol className="space-y-5 @4xl:hidden">
        {LANES.map((lane) => (
          <li key={lane.name}>
            <h3 className="mb-2 text-sm text-soft">{lane.name}</h3>
            <div className="grid grid-cols-2 gap-2 @xl:grid-cols-4">
              {lane.ids.map((id) => (
                <div key={id} className="h-21">
                  <Node item={role(id)} state={states[id]} picked={picked === id} onPick={() => onPick(id)} />
                </div>
              ))}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** The same roles as a short list, for the dashboard. */
export function HarnessLanes({ project }: { project: Project }) {
  return (
    <ol className="grid gap-x-6 gap-y-5 sm:grid-cols-2 lg:grid-cols-4">
      {LANES.filter((l) => l.name !== "Approval").map((lane) => (
        <li key={lane.name}>
          <h3 className="mb-2 border-b border-line pb-2 text-sm text-soft">{lane.name}</h3>
          <ul className="space-y-2">
            {lane.ids.map((id) => (
              <li key={id}>
                <StateLabel state={role(id).state(project)}>
                  <span className={role(id).runner === "none" ? "" : "font-medium text-text"}>{role(id).name}</span>
                </StateLabel>
                <span className="block pl-[1.125rem] text-sm text-soft">
                  {role(id).runner === "none" ? RUNNERS.none : `${RUNNERS[role(id).runner]}, ${STATE_WORDS[role(id).state(project)].toLowerCase()}`}
                </span>
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ol>
  );
}
