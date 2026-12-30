"use client";

import { Clapperboard } from "lucide-react";
import { useState } from "react";
import { stillUrl } from "@/lib/api";

export function Cover({ project, scene, version, eager, className = "" }: { project: { id: string }; scene: string | null; version: string | null; eager?: boolean; className?: string }) {
  const url = scene && stillUrl(project, scene, version);
  const [broken, setBroken] = useState<string | null>(null);
  if (!url || broken === url) {
    return (
      <span className={`grid place-items-center bg-raised text-soft/40 ${className}`}>
        <Clapperboard aria-hidden className="size-7" />
      </span>
    );
  }
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={url} alt="" loading={eager ? "eager" : "lazy"} fetchPriority={eager ? "high" : "auto"} decoding="async" onError={() => setBroken(url)} className={`object-cover ${className}`} />;
}
