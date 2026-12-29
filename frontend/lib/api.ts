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

export interface Project extends ProjectSummary {
  source: { filename: string; sha256: string; rights: string } | null;
  storyboard: {
    revision: number;
    digest: string;
    content: { scenes: Scene[] };
    findings: Finding[];
  } | null;
  renders: { scene_id: string; status: string; done: number; total: number }[];
  export: {
    digest: string;
    revision: number;
    files: string[];
    report: { measured: Record<string, string | number>; findings: Finding[]; blocking: number };
  } | null;
  gates: Record<Gate, { digest: string | null; approved: boolean }>;
  approvals: { kind: Gate; decision: string; digest: string; reviewer: string; note: string; at: string }[];
  attempts: { role: string; provider: string; model: string | null; seconds: number; outcome: string; at: string }[];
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

export async function api<T = void>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, { cache: "no-store", ...init });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = body && typeof body === "object" && "detail" in body ? body.detail : null;
    throw new ApiError(
      response.status,
      typeof detail === "string" ? detail : `The server answered with error ${response.status}.`,
    );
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
