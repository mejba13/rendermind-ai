import type { Project } from "@/lib/api";
import { isStopped, reached, STEPS } from "@/lib/pipeline";

export function Pipeline({ project }: { project: Project }) {
  const now = reached(project);
  const stopped = isStopped(project);
  const idle = project.stage === "created" || project.paused;
  return (
    <ol aria-label="Production steps" className="grid grid-cols-3 gap-x-1 gap-y-3 sm:grid-cols-6">
      {STEPS.map((step, i) => {
        const current = i === now;
        const yours = step.stages[0].startsWith("awaiting");
        const bar = i < now ? "bg-clay" : !current ? "bg-line" : stopped ? "bg-rose" : yours ? "bg-amber" : idle ? "bg-soft" : "beam";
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
