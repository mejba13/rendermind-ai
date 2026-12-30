import type { Attempt, Project } from "@/lib/api";

export type State = "done" | "working" | "paused" | "waiting" | "yours" | "stopped" | "planned" | "unknown";

export const STATE_WORDS: Record<State, string> = {
  done: "Done",
  working: "Working",
  paused: "Paused",
  waiting: "Not started",
  yours: "Not approved",
  stopped: "Stopped",
  planned: "Not built",
  unknown: "Not recorded",
};

export const STEPS = [
  { name: "Plan", stages: ["created", "planning"] },
  { name: "Draw", stages: ["storyboarding"] },
  { name: "Approval", stages: ["awaiting_plan_approval"] },
  { name: "Render", stages: ["rendering"] },
  { name: "Check", stages: ["assembling"] },
  { name: "Final approval", stages: ["awaiting_final_approval"] },
];

/** A stopped production has no stage of its own, so the saved work shows how far it came. */
export function reached(p: Project): number {
  const at = STEPS.findIndex((s) => s.stages.includes(p.stage));
  if (at >= 0) return at;
  if (p.stage === "approved") return STEPS.length;
  if (p.gates.final.digest) return 5;
  if (p.renders.length > 0) return 3;
  return p.storyboard ? 2 : 0;
}

export const isStopped = (p: Project) => p.stage === "failed" || p.stage === "cancelled";

function stepState(p: Project, step: number): State {
  const now = reached(p);
  if (step < now) return "done";
  if (step > now || p.stage === "created") return "waiting";
  if (isStopped(p)) return "stopped";
  if (p.stage.startsWith("awaiting")) return "yours";
  return p.paused ? "paused" : "working";
}

/** A demo has results but no record of who made or approved them, so those steps never claim to be done. */
function onRecord(state: State, record: boolean): State {
  return state === "done" && !record ? "unknown" : state;
}
const hasRuns = (p: Project, role: string) => p.attempts.some((a) => a.role === role);
const planApproved = (p: Project) => (p.gates.screenplay.approved && p.gates.storyboard.approved) || p.approvals.some((a) => a.kind !== "final" && a.decision === "approved");

/** The frame count tells the voice and the picture apart. A pause lets scenes that already started finish. */
function sceneState(p: Project, part: "voice" | "picture"): State {
  const state = stepState(p, 3);
  if (state !== "working" && state !== "paused") return state;
  const busy = p.renders.some((r) => r.status === "rendering" && (part === "voice" ? r.total === 0 : r.total > 0));
  if (busy) return "working";
  return state === "paused" ? "paused" : "waiting";
}

export type Runner = "claude_cli" | "codex_cli" | "local" | "person" | "none";

export const RUNNERS: Record<Runner, string> = {
  claude_cli: "Claude Code",
  codex_cli: "Codex",
  local: "This Mac",
  person: "You",
  none: "Not built",
};

export interface Role {
  id: string;
  name: string;
  runner: Runner;
  job: string;
  /** What really does the work, in one phrase. */
  tool: string;
  needs: string[];
  /** Role name in the stored agent attempts. */
  attempts?: string;
  state: (p: Project) => State;
  output: (p: Project) => string | null;
}

const scenes = (p: Project) => p.storyboard?.content.scenes ?? [];
const finished = (p: Project) => p.renders.filter((r) => r.status === "done").length;
const recorded = (p: Project) => p.renders.filter((r) => r.total > 0).length;
const board = (p: Project) => (p.storyboard ? `Version ${p.storyboard.revision}, ${scenes(p).length} scenes` : null);
const drawn = (p: Project) => (finished(p) ? `${finished(p)} of ${scenes(p).length} scenes finished` : null);

export const ROLES: Role[] = [
  {
    id: "knowledge",
    name: "Knowledge",
    runner: "local",
    job: "Reads the lesson file and keeps the line number of every definition.",
    tool: "Text parser, no AI",
    needs: [],
    state: () => "done",
    output: (p) => p.source?.filename ?? null,
  },
  {
    id: "research",
    name: "Research",
    runner: "none",
    job: "Would look for facts outside your lesson. Today every fact comes from your own file.",
    tool: "Nothing yet",
    needs: [],
    state: () => "planned",
    output: () => null,
  },
  {
    id: "screenplay",
    name: "Screenplay",
    runner: "claude_cli",
    job: "Writes the teacher’s explanation for each term. The definition itself is copied from your source.",
    tool: "Shares one Claude Code run with Storyboard",
    needs: ["knowledge"],
    attempts: "storyboard",
    state: (p) => onRecord(stepState(p, 0), hasRuns(p, "storyboard")),
    output: board,
  },
  {
    id: "storyboard",
    name: "Storyboard",
    runner: "claude_cli",
    job: "Picks one of 12 picture types for each term and fills in its labels.",
    tool: "Shares one Claude Code run with Screenplay",
    needs: ["knowledge"],
    attempts: "storyboard",
    state: (p) => onRecord(stepState(p, 0), hasRuns(p, "storyboard")),
    output: board,
  },
  {
    id: "packaging",
    name: "Title",
    runner: "claude_cli",
    job: "Writes the opening line, the closing line, the thumbnail words and the YouTube text.",
    tool: "Claude Code, once for each video",
    needs: ["knowledge"],
    attempts: "packaging",
    state: (p) => onRecord(stepState(p, 0), hasRuns(p, "packaging")),
    output: (p) => p.storyboard?.content.package?.thumbnail ?? null,
  },
  {
    id: "fact-check",
    name: "Fact check",
    runner: "codex_cli",
    job: "Checks every explanation, picture and title. Problems go back to Claude for up to two repairs.",
    tool: "Codex, a different provider from the planner",
    needs: ["screenplay", "storyboard", "packaging"],
    attempts: "fact-check",
    state: (p) => onRecord(stepState(p, 0), hasRuns(p, "fact-check")),
    output: (p) => {
      if (!p.storyboard || !p.attempts.some((a) => a.role === "fact-check")) return null;
      const open = p.storyboard.findings.filter((f) => f.rule === "fact-check").length;
      return open === 0 ? "No open findings" : `${open} open ${open === 1 ? "finding" : "findings"}`;
    },
  },
  {
    id: "scene-planning",
    name: "Scene planning",
    runner: "local",
    job: "Puts the scenes in order, adds chapter openings, and draws a preview picture of each scene.",
    tool: "Storyboard builder and Blender stills",
    needs: ["fact-check"],
    state: (p) => onRecord(stepState(p, 1), !p.demo),
    output: (p) => p.events.find((e) => e.kind === "stills")?.message ?? null,
  },
  {
    id: "gate-plan",
    name: "Plan approval",
    runner: "person",
    job: "Approves the screenplay and the storyboard. With automatic approval on, this happens when the fact checker and the layout checks find no blocking problem. If not, you decide.",
    tool: "A decision tied to the exact version",
    needs: ["scene-planning"],
    state: (p) => onRecord(stepState(p, 2), planApproved(p)),
    output: (p) => {
      const count = Number(p.gates.screenplay.approved) + Number(p.gates.storyboard.approved);
      return p.storyboard ? `${count} of 2 approved` : null;
    },
  },
  {
    id: "character",
    name: "Character",
    runner: "local",
    job: "Builds the class host, with lips that follow the voice.",
    tool: "Blender, same job as Animation",
    needs: ["voiceover"],
    state: (p) => sceneState(p, "picture"),
    output: (p) => (scenes(p).some((s) => s.host) ? drawn(p) : p.storyboard ? "This lesson has no host" : null),
  },
  {
    id: "voiceover",
    name: "Voiceover",
    runner: "local",
    job: "Records the narration and reports when each sound is spoken.",
    tool: "Kokoro voice model on this Mac",
    needs: ["gate-plan"],
    state: (p) => sceneState(p, "voice"),
    output: (p) => (recorded(p) ? `${recorded(p)} of ${scenes(p).length} scenes recorded` : null),
  },
  {
    id: "environment",
    name: "Environment",
    runner: "local",
    job: "Builds the room, the light and the teaching picture from fixed templates.",
    tool: "Blender, same job as Animation",
    needs: ["gate-plan"],
    state: (p) => sceneState(p, "picture"),
    output: drawn,
  },
  {
    id: "animation",
    name: "Animation",
    runner: "local",
    job: "Renders the moving 4K frames and encodes each scene.",
    tool: "Blender Eevee and FFmpeg",
    needs: ["character", "environment"],
    state: (p) => sceneState(p, "picture"),
    output: drawn,
  },
  {
    id: "subtitle",
    name: "Subtitle",
    runner: "local",
    job: "Times the captions from the voice model and writes SRT and VTT files.",
    tool: "Caption timer, no AI",
    needs: ["voiceover"],
    state: (p) => sceneState(p, "voice"),
    output: (p) => p.export?.files.filter((f) => f.startsWith("captions")).join(", ") || null,
  },
  {
    id: "qa",
    name: "Quality check",
    runner: "local",
    job: "Joins the scenes, then measures the finished file: size, length, sound, black frames and captions.",
    tool: "FFprobe and FFmpeg",
    needs: ["animation", "subtitle"],
    state: (p) => stepState(p, 4),
    output: (p) => (p.export ? `${p.export.report.blocking} blocking problems, ${p.export.report.findings.length} findings` : null),
  },
  {
    id: "gate-final",
    name: "Video approval",
    runner: "person",
    job: "Approves the finished file. With automatic approval on, this happens when the quality checks on the real file find no blocking problem. If not, you decide.",
    tool: "A decision tied to the file hash",
    needs: ["qa"],
    state: (p) => stepState(p, 5),
    output: (p) => (p.export ? (p.gates.final.approved ? "Approved" : "Not approved yet") : null),
  },
  {
    id: "publishing",
    name: "Publishing",
    runner: "none",
    job: "Would send an approved video to YouTube. Today you download the files and upload them yourself.",
    tool: "Nothing yet",
    needs: ["gate-final"],
    state: () => "planned",
    output: () => null,
  },
];

export const runsOf = (p: Project, role: Role): Attempt[] => (role.attempts ? p.attempts.filter((a) => a.role === role.attempts) : []);

export interface Stage {
  name: string;
  detail: string;
  state: State;
  view: string;
}

/** The whole life of a production in the order it really happens. */
export function lifecycle(p: Project): Stage[] {
  const total = scenes(p).length;
  const terms = scenes(p).filter((s) => s.kind === "card").length;
  const count = (n: number) => (total ? `${n} of ${total} scenes` : "After planning");
  const checks = p.attempts.filter((a) => a.role === "fact-check").length;
  return [
    { name: "Read the source", detail: p.source?.filename ?? "No source", state: "done", view: "activity" },
    { name: "Extract concepts", detail: terms ? `${terms} ${terms === 1 ? "term" : "terms"} with source lines` : "Terms saved with their lines", state: "done", view: "screenplay" },
    { name: "Write the screenplay", detail: p.storyboard ? `Version ${p.storyboard.revision}` : "Explanations by Claude", state: stepState(p, 0), view: "screenplay" },
    { name: "Plan the storyboard", detail: total ? `${total} scenes` : "A picture for every term", state: stepState(p, 0), view: "storyboard" },
    { name: "Check the facts", detail: checks ? `${checks} Codex runs` : p.storyboard ? "No agent runs recorded" : "By Codex", state: onRecord(stepState(p, 0), checks > 0), view: "activity" },
    { name: "Draw the previews", detail: "One still for each scene", state: onRecord(stepState(p, 1), !p.demo), view: "storyboard" },
    { name: "Approve the plan", detail: "Screenplay and storyboard", state: onRecord(stepState(p, 2), planApproved(p)), view: p.gates.screenplay.approved ? "storyboard" : "screenplay" },
    { name: "Record the voice", detail: count(recorded(p)), state: sceneState(p, "voice"), view: "voice" },
    { name: "Render the scenes", detail: count(finished(p)), state: sceneState(p, "picture"), view: "storyboard" },
    { name: "Join and check", detail: p.export ? `${p.export.report.blocking} blocking problems` : "Measures the real file", state: stepState(p, 4), view: "video" },
    { name: "Approve the video", detail: p.gates.final.approved ? "Approved" : "The exact file", state: stepState(p, 5), view: "video" },
    { name: "Download", detail: p.export ? `${p.export.files.length} files` : "Video, captions and reports", state: p.stage === "approved" ? "done" : "waiting", view: "video" },
  ];
}

export function nextStep(p: Project): string | null {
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
      return "The 4K render starts once the screenplay and the storyboard are both approved.";
    case "rendering":
      return `${finished(p)} of ${scenes(p).length} scenes are finished.`;
    case "assembling":
      return "The scenes are being joined, and the real file is being checked.";
    case "awaiting_final_approval":
      return p.gates.final.digest
        ? "The video is finished. It can be downloaded once it is approved."
        : "The storyboard changed after this video was made. Approve the new version, then cancel and continue production.";
    case "approved":
      return "Your video is ready to download.";
    case "failed":
      return "Fix the problem, then continue. Finished work is kept.";
    case "cancelled":
      return "Continue when you want. Finished work is kept.";
    default:
      return null;
  }
}
