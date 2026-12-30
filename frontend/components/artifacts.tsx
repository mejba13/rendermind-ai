import Link from "next/link";
import { StateLabel } from "@/components/ui";
import { clock, type Project } from "@/lib/api";
import type { State } from "@/lib/pipeline";

interface Row {
  name: string;
  detail: string;
  state: State;
  words: string;
  view: string;
}

/** Everything this production has made so far, with the version that a person approves. */
function rows(p: Project): Row[] {
  const { storyboard: board, export: made, gates } = p;
  const scenes = board?.content.scenes ?? [];
  const finished = p.renders.filter((r) => r.status === "done").length;
  const none = { state: "waiting" as State, words: "Not made yet" };
  const review = (approved: boolean) => {
    if (approved) return { state: "done" as State, words: "Approved" };
    return p.demo ? { state: "done" as State, words: "Sample" } : { state: "yours" as State, words: "Needs review" };
  };
  const short = (digest: string) => digest.slice(0, 8);
  const seconds = Number(made?.report.measured.seconds ?? 0);
  return [
    { name: "Source", detail: p.source ? `${p.source.filename}, hash ${short(p.source.sha256)}` : "None", state: "done", words: "Saved", view: "activity" },
    { name: "Screenplay", detail: board ? `Version ${board.revision}, hash ${short(board.digest)}` : "Written during planning", ...(board ? review(gates.screenplay.approved) : none), view: "screenplay" },
    { name: "Storyboard", detail: board ? `${scenes.length} scenes, ${board.findings.length} open findings` : "Drawn after planning", ...(board ? review(gates.storyboard.approved) : none), view: "storyboard" },
    { name: "Voice and captions", detail: finished ? `${finished} of ${scenes.length} scenes recorded` : "Recorded during the render", ...(finished ? (finished === scenes.length ? { state: "done" as State, words: "Ready" } : { state: "working" as State, words: "In progress" }) : none), view: "voice" },
    {
      name: "Video",
      detail: made ? `${clock(seconds)} long, hash ${short(made.digest)}` : "Joined after every scene is finished",
      ...(made ? (gates.final.approved ? review(true) : { state: "yours" as State, words: gates.final.digest ? "Needs review" : "Older version" }) : none),
      view: "video",
    },
  ];
}

export function Artifacts({ project }: { project: Project }) {
  return (
    <ul className="divide-y divide-line/60">
      {rows(project).map((r) => (
        <li key={r.name}>
          <Link href={`/projects/${project.id}?view=${r.view}`} scroll={false} className="group flex flex-wrap items-center justify-between gap-x-6 gap-y-1 py-3">
            <span className="min-w-0">
              <span className="block font-medium group-hover:underline group-hover:underline-offset-4">{r.name}</span>
              <span className="block text-sm break-words text-soft">{r.detail}</span>
            </span>
            <span className="text-sm">
              <StateLabel state={r.state}>{r.words}</StateLabel>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
