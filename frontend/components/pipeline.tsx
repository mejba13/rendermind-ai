import type { Project } from "@/lib/api";

const STEPS = [
  { name: "Plan", stages: ["created", "planning"] },
  { name: "Draw", stages: ["storyboarding"] },
  { name: "Your review", stages: ["awaiting_plan_approval"] },
  { name: "Render", stages: ["rendering"] },
  { name: "Check", stages: ["assembling"] },
  { name: "Final approval", stages: ["awaiting_final_approval"] },
];

/** A stopped production has no stage of its own, so the saved work shows how far it came. */
function reached(p: Project): number {
  const at = STEPS.findIndex((s) => s.stages.includes(p.stage));
  if (at >= 0) return at;
  if (p.stage === "approved") return STEPS.length;
  if (p.gates.final.digest) return 5;
  if (p.renders.length > 0) return 3;
  return p.storyboard ? 2 : 0;
}

export function Pipeline({ project }: { project: Project }) {
  const now = reached(project);
  const stopped = project.stage === "failed" || project.stage === "cancelled";
  return (
    <ol aria-label="Production steps" className="grid grid-cols-3 gap-x-1 gap-y-3 sm:grid-cols-6">
      {STEPS.map((step, i) => {
        const current = i === now;
        const yours = step.stages[0].startsWith("awaiting");
        const bar = i < now ? "bg-violet" : !current ? "bg-line" : stopped ? "bg-rose" : yours ? "bg-amber" : "bg-cyan";
        return (
          <li key={step.name} aria-current={current ? "step" : undefined}>
            <span className={`block h-1 rounded-full ${bar}`} />
            <span className={`mt-2 block text-sm ${current ? "font-semibold text-text" : "text-soft"}`}>
              {step.name}
              <span className="sr-only">{i < now ? ", done" : current ? (stopped ? ", stopped here" : ", now") : ", later"}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}
