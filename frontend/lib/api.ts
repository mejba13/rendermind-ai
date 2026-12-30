type Severity = "blocking" | "warning" | "info";
export type Gate = "screenplay" | "storyboard" | "final";

export interface Finding {
  rule: string;
  severity: Severity;
  message: string;
  scene_id: string | null;
  timecode: number | null;
}

export interface Scene {
  id: string;
  kind: "title" | "chapter" | "card" | "outro";
  kicker: string;
  title: string;
  body: string;
  narration: string;
  explanation?: string;
  host?: { name: string; role: string } | null;
  visual: { type: string } & Record<string, unknown>;
  evidence: { line: number; quote: string; origin: "source" | "supplementary" }[];
}

interface ProjectSummary {
  id: string;
  title: string;
  audience: string;
  stage: string;
  error: string | null;
  created_at: string;
  demo: boolean;
  cover: string | null;
  /** What a person recorded. The studio does not ask YouTube. Missing in lists that do not show it. */
  youtube?: { url: string; at: string; outdated: boolean } | null;
}

/** A project in a list. `scenes`, `rendered` and `pending` describe the newest storyboard. */
export interface ProjectRow extends ProjectSummary {
  updated_at: string;
  revision: number | null;
  digest: string | null;
  /** The words on the thumbnail, once an agent has written them. */
  thumbnail: string | null;
  /** null means the workflow did not answer. */
  paused?: boolean | null;
  scenes: number;
  rendered: number;
  failed_scenes: number;
  has_video: boolean;
  pending: Gate[];
  source: string | null;
}

export type VideoStatus = "in_progress" | "needs_review" | "approved" | "failed" | "stopped";

export interface VideoRow extends ProjectRow {
  status: VideoStatus;
  file: {
    digest: string;
    revision: number;
    made_at: string;
    seconds: number | null;
    width: number | null;
    height: number | null;
    bytes: number | null;
    blocking: number;
    outdated: boolean;
    preview: boolean;
  } | null;
}

export interface Session {
  user: string | null;
  admin_ready: boolean;
}

/** What earlier checks taught the agents. The advice is written in code, never copied from an agent. */
export interface Learned {
  checks: number;
  clean: number;
  notes: { kind: string; title: string; advice: string; count: number }[];
}

/** The words that sell and close a video, and the listing for YouTube. */
export interface VideoPackage {
  hook: string;
  promise: string;
  takeaway: string;
  thumbnail: string;
  title: string;
  description: string;
  tags: string[];
}

export interface Overview {
  auto_approve: boolean;
  counts: Record<"projects" | "active" | "queued" | "videos" | "stopped" | "pending", number>;
  queue: { project_id: string; title: string; total: number; done: number; failed: number; waiting: number; active: { scene_id: string; done: number; total: number }[] }[];
  events: { id: number; kind: string; message: string; at: string; project_id: string; title: string }[];
}

export type Health = Record<"blender" | "voice_model" | "ffmpeg" | "database" | "temporal" | "worker", boolean> & { free_gb: number };

export interface SceneRender {
  scene_id: string;
  status: string;
  done: number;
  total: number;
  at: string;
}

export interface Attempt {
  role: string;
  provider: string;
  model: string | null;
  seconds: number;
  outcome: string;
  usage: Record<string, unknown> | null;
  at: string;
}

export interface Project extends ProjectSummary {
  /** null means the workflow did not answer. */
  paused: boolean | null;
  source: { filename: string; sha256: string; rights: string } | null;
  storyboard: {
    revision: number;
    digest: string;
    content: { scenes: Scene[]; package?: VideoPackage };
    findings: Finding[];
  } | null;
  renders: SceneRender[];
  export: {
    digest: string;
    revision: number;
    files: string[];
    report: { measured: Record<string, string | number>; findings: Finding[]; blocking: number };
  } | null;
  gates: Record<Gate, { digest: string | null; approved: boolean }>;
  approvals: { kind: Gate; decision: string; digest: string; reviewer: string; note: string; at: string }[];
  attempts: Attempt[];
  events: { id: number; kind: string; message: string; at: string }[];
}

export interface StudioSettings {
  providers: { id: string; allowed: boolean }[];
  voice: { name: string; speed: number };
  host: { name: string; role: string };
  render: { width: number; height: number; fps: number; samples: number; parallel: number; timeout_s: number };
  agents: { timeout_s: number };
  auto_approve: boolean;
  storage: { folder: string; min_free_gb: number; free_bytes: number; folders: Record<string, number> };
  source_limit_bytes: number;
  paste_limit: number;
  standard: { min_s: number; max_s: number; sentence_words: number; thumbnail_words: number };
}

/** Pasted text while the lesson editor and the fact checker work on it. */
export interface LessonDraft {
  state: "working" | "ready" | "failed";
  step: string;
  error: string | null;
  result: { title: string; audience: string; text: string; notes: string[] } | null;
}

/** The reviewer the server writes when RENDERMIND_AUTO_APPROVE is on. */
export const AUTOMATIC = "Automatic approval";

/** Sent when the token is missing or old, so the shell can ask for it on any screen. */
export const SIGNED_OUT = "rendermind:signed-out";

class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Validation errors arrive as a list; the last part of each path names the field. */
function explain(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return null;
  const lines = detail.slice(0, 3).map((d: { loc?: unknown[]; msg?: string }) => {
    const field = String(d.loc?.findLast((part) => typeof part === "string") ?? "").replaceAll("_", " ");
    return `${field}: ${d.msg ?? "not valid"}`;
  });
  return lines.join(". ") || null;
}

export async function api<T = void>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, { cache: "no-store", ...init });
  if (response.status === 401 && path !== "/session") window.dispatchEvent(new Event(SIGNED_OUT));
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = body && typeof body === "object" && "detail" in body ? body.detail : null;
    throw new ApiError(response.status, explain(detail) ?? `The server answered with error ${response.status}.`);
  }
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

export const send = (method: "POST" | "PUT" | "DELETE", body?: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const STAGES: Record<string, string> = {
  created: "Not started",
  planning: "Planning the lesson",
  storyboarding: "Drawing the storyboard",
  awaiting_plan_approval: "Plan not approved yet",
  rendering: "Rendering in 4K",
  assembling: "Joining and checking the video",
  awaiting_final_approval: "Video not approved yet",
  approved: "Approved",
  failed: "Stopped by a problem",
  cancelled: "Cancelled",
};

export const message = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong. Try again.";

/** Event messages are stored in lower case when a command wrote them. */
export const sentence = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

const PART = /^(.+), part (\d+) of (\d+)$/i;

/** "AI Foundations, part 2 of 16" as its lesson and its place in the series. */
export function seriesPart(title: string): { lesson: string; part: number; of: number } | null {
  const found = PART.exec(title);
  return found && { lesson: found[1], part: Number(found[2]), of: Number(found[3]) };
}

/** Chapters in lesson order. The opening and the closing scene each stand alone. */
export function chaptersOf(scenes: Scene[]): Scene[][] {
  const groups: Scene[][] = [];
  for (const scene of scenes) {
    if (scene.kind !== "card" || groups.length === 0) groups.push([scene]);
    else groups[groups.length - 1].push(scene);
  }
  return groups;
}

export const termNumber = (scene: Scene) => (scene.kind === "card" ? Number(scene.id.split("-")[1]) : null);

export function duration(seconds: number): string {
  const minutes = Math.max(1, Math.round(seconds / 60));
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  return minutes % 60 && hours < 10 ? `${hours} h ${minutes % 60} min` : `${Math.round(minutes / 60)} h`;
}

/** Edits are refused in a demo, and while agents or the renderer work on this version. */
export const editable = (p: Project) => !p.demo && !["planning", "storyboarding", "rendering", "assembling"].includes(p.stage);

export const stillUrl = (project: { id: string }, scene: string, version: string | null) => `/api/projects/${project.id}/scenes/${scene}/still?v=${version ?? ""}`;

export const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;

export const size = (bytes: number) => (bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : bytes >= 1e6 ? `${Math.round(bytes / 1e6)} MB` : `${Math.max(1, Math.round(bytes / 1e3))} KB`);

export const day = (at: string) => new Date(at).toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" });

export function ago(at: string): string {
  const minutes = Math.floor((Date.now() - Date.parse(at)) / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 24 * 60) return `${Math.floor(minutes / 60)} h ago`;
  return minutes < 14 * 24 * 60 ? `${Math.floor(minutes / 1440)} d ago` : day(at);
}
