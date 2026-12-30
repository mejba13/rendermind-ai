export type Severity = "blocking" | "warning" | "info";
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
  visual: { type: string } & Record<string, unknown>;
  evidence: { line: number; quote: string; origin: "source" | "supplementary" }[];
}

export interface ProjectSummary {
  id: string;
  title: string;
  audience: string;
  stage: string;
  error: string | null;
  created_at: string;
}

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
    content: { scenes: Scene[] };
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

export class ApiError extends Error {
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
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = body && typeof body === "object" && "detail" in body ? body.detail : null;
    throw new ApiError(response.status, explain(detail) ?? `The server answered with error ${response.status}.`);
  }
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

export const send = (method: "POST" | "PUT", body?: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const STAGES: Record<string, string> = {
  created: "Not started",
  planning: "Planning the lesson",
  storyboarding: "Drawing the storyboard",
  awaiting_plan_approval: "Waiting for your review",
  rendering: "Rendering in 4K",
  assembling: "Joining and checking the video",
  awaiting_final_approval: "Video waiting for your approval",
  approved: "Approved",
  failed: "Stopped by a problem",
  cancelled: "Cancelled",
};

export const message = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong. Try again.";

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

/** Edits are refused while agents or the renderer work on this version. */
export const editable = (p: Project) => !["planning", "storyboarding", "rendering", "assembling"].includes(p.stage);
