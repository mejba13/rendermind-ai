import { Check } from "lucide-react";
import Link from "next/link";
import type { Project } from "@/lib/api";
import { lifecycle, type State, STATE_WORDS } from "@/lib/pipeline";

const RING: Record<State, string> = {
  done: "bg-clay text-ink",
  working: "beam text-ink",
  paused: "border-2 border-clay text-text",
  waiting: "border-2 border-line text-soft",
  yours: "bg-amber text-ink ring-4 ring-amber/20",
  stopped: "bg-rose text-ink",
  planned: "border-2 border-dashed border-line text-soft",
  unknown: "border-2 border-dashed border-soft/60 text-soft",
};
const WORD: Partial<Record<State, string>> = { working: "text-ember", yours: "text-amber", stopped: "text-rose", unknown: "text-soft" };

export function Lifecycle({ project }: { project: Project }) {
  const stages = lifecycle(project);
  return (
    <ol aria-label="Production steps" className="grid gap-x-3 sm:grid-cols-3 sm:gap-y-8 lg:grid-cols-6">
      {stages.map((s, i) => (
        <li key={s.name} aria-current={["working", "paused", "yours"].includes(s.state) ? "step" : undefined} className="relative pb-5 sm:pb-0">
          {i < stages.length - 1 && <span aria-hidden className={`absolute top-9 bottom-0 left-4 w-0.5 sm:top-4 sm:right-[-0.75rem] sm:bottom-auto sm:left-9 sm:h-0.5 sm:w-auto ${i % 3 === 2 ? "sm:max-lg:hidden" : ""} ${i % 6 === 5 ? "lg:hidden" : ""} ${s.state === "done" ? "bg-clay/50" : "bg-line"}`} />}
          <Link href={`/projects/${project.id}?view=${s.view}`} scroll={false} className="group flex gap-3 rounded-lg sm:block">
            <span aria-hidden className={`relative grid size-8 shrink-0 place-items-center rounded-full text-sm font-semibold tabular-nums ${RING[s.state]}`}>
              {s.state === "done" ? <Check className="size-4" /> : i + 1}
            </span>
            <span className="block min-w-0 sm:mt-3 sm:pr-2">
              <span className="block font-semibold group-hover:underline group-hover:underline-offset-4">{s.name}</span>
              <span className="block text-sm break-words text-soft">{s.detail}</span>
              <span className={`block text-sm ${WORD[s.state] ?? "sr-only"}`}>{STATE_WORDS[s.state]}</span>
            </span>
          </Link>
        </li>
      ))}
    </ol>
  );
}
