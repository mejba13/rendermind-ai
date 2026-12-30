"use client";

import { useState } from "react";
import { Loading, Problem } from "@/components/ui";
import type { Gate } from "@/lib/api";
import { useApi } from "@/lib/use-api";

interface Revision {
  revision: number;
  digest: string;
  at: string;
  scenes: number;
  decisions: Partial<Record<Gate, string>>;
  changes: { scene_id: string; title: string; kind: "added" | "removed" | "changed"; fields: { name: string; before: unknown; after: unknown }[] }[];
}

const NAMES: Record<string, string> = { visual: "Picture", explanation: "Explanation", narration: "Narration", body: "Definition", title: "Title", host: "Class host" };

/** Pictures are stored as settings, so they are written as short lines a person can compare. */
function words(value: unknown): string {
  if (value === null || value === undefined || value === "") return "Nothing";
  if (typeof value !== "object") return String(value);
  return Object.entries(value)
    .map(([k, v]) => `${k.replaceAll("_", " ")}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`)
    .join("\n");
}

export function Revisions({ projectId, version }: { projectId: string; version: string | null }) {
  // The version is part of the address, so an edit loads the list again.
  const { data, error } = useApi<Revision[]>(`/projects/${projectId}/revisions?v=${version ?? ""}`);
  const [open, setOpen] = useState<number | null>(null);
  if (error) return <Problem>{error}</Problem>;
  if (!data) return <Loading label="versions" />;
  if (data.length === 0) return <p className="text-soft">No version yet. The first one appears after planning.</p>;
  const shown = open ?? data[0].revision;
  return (
    <ol className="space-y-3">
      {data.map((r, i) => (
        <li key={r.revision} className="panel p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-semibold">
                Version {r.revision}
                {i === 0 && <span className="ml-2 font-normal text-soft">Current</span>}
              </h3>
              <p className="text-sm text-soft">
                {new Date(r.at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}, {r.scenes} scenes, hash {r.digest.slice(0, 8)}
              </p>
              {Object.entries(r.decisions).map(([kind, decision]) => (
                <p key={kind} className={`text-sm capitalize ${decision === "approved" ? "" : "text-amber"}`}>
                  {kind} {decision === "approved" ? "approved" : "sent back"}
                </p>
              ))}
            </div>
            {r.changes.length > 0 ? (
              <button aria-expanded={shown === r.revision} onClick={() => setOpen(shown === r.revision ? -1 : r.revision)} className="button-quiet">
                {r.changes.length} {r.changes.length === 1 ? "change" : "changes"}
              </button>
            ) : (
              <span className="text-sm text-soft">{r.revision === 1 ? "First version" : "No visible change"}</span>
            )}
          </div>
          {shown === r.revision && r.changes.length > 0 && (
            <ul className="mt-4 space-y-5 border-t border-line pt-4">
              {r.changes.map((c) => (
                <li key={c.scene_id}>
                  <p className="font-medium">
                    {c.title}
                    {c.kind !== "changed" && <span className="text-soft">, {c.kind}</span>}
                  </p>
                  {c.fields.map((f) => (
                    <div key={f.name} className="mt-2 grid gap-2 md:grid-cols-2">
                      <Side label={`${NAMES[f.name] ?? f.name} before`}>{words(f.before)}</Side>
                      <Side label={`${NAMES[f.name] ?? f.name} now`} now>
                        {words(f.after)}
                      </Side>
                    </div>
                  ))}
                </li>
              ))}
            </ul>
          )}
        </li>
      ))}
    </ol>
  );
}

function Side({ label, now, children }: { label: string; now?: boolean; children: string }) {
  return (
    <div className={`rounded-xl p-3 ${now ? "bg-raised" : "border border-line"}`}>
      <p className="mb-1 text-sm text-soft">{label}</p>
      <p className="break-words whitespace-pre-line">{children}</p>
    </div>
  );
}
