"use client";

import { useEffect } from "react";
import { type Project, type ProjectRow, seriesPart } from "@/lib/api";
import { useApi } from "@/lib/use-api";

/** One project that reads itself again each time the server says something changed. */
export function useProject(id: string | null) {
  const result = useApi<Project>(id ? `/projects/${id}` : null);
  const { reload } = result;
  useEffect(() => {
    if (!id) return;
    const events = new EventSource(`/api/projects/${id}/events`);
    events.onmessage = () => void reload();
    return () => events.close();
  }, [id, reload]);
  return { project: result.data, error: result.error, reload };
}

const RANK = ["rendering", "assembling", "planning", "storyboarding", "awaiting_final_approval", "awaiting_plan_approval", "failed", "created", "cancelled", "approved"];

/** The production to show first: running work, then work that waits for a person. Demos come last. */
export function featured(projects: ProjectRow[]): ProjectRow | undefined {
  const rank = (p: ProjectRow) => RANK.indexOf(p.stage) + (p.demo ? RANK.length : 0);
  // Parts of one series render in order, so the furthest and then the earliest part is the one to watch.
  const turn = (a: ProjectRow, b: ProjectRow) => b.rendered - a.rendered || (seriesPart(a.title)?.part ?? 1) - (seriesPart(b.title)?.part ?? 1);
  return [...projects].sort((a, b) => rank(a) - rank(b) || (a.stage === "rendering" ? turn(a, b) : Date.parse(b.updated_at) - Date.parse(a.updated_at)))[0];
}
