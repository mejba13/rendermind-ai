"use client";

import { useState } from "react";
import type { Project, Scene } from "@/lib/api";

export function Still({ project, scene, className }: { project: Project; scene: Scene; className: string }) {
  const [missing, setMissing] = useState("");
  // The last drawing event is part of the key, so a missing picture is requested again once it exists.
  const drawn = project.events.find((e) => e.kind === "stills")?.id ?? 0;
  const key = `${project.storyboard!.digest}-${drawn}`;
  if (missing === key) {
    return <span className={`${className} grid place-items-center bg-raised p-2 text-center text-xs text-soft`}>Drawing</span>;
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={`/api/projects/${project.id}/scenes/${scene.id}/still?v=${key}`} alt="" loading="lazy" onError={() => setMissing(key)} className={className} />
  );
}
