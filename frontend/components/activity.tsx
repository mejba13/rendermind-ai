"use client";

import { useEffect, useState } from "react";
import { api, type Attempt, duration, message, type Project } from "@/lib/api";

const CLIS = { claude_cli: { name: "Claude Code", job: "Plans the pictures and writes explanations" }, codex_cli: { name: "Codex", job: "Checks the facts" } };
type Cli = keyof typeof CLIS;

const count = (usage: Attempt["usage"], key: string) => (typeof usage?.[key] === "number" ? (usage[key] as number) : 0);

/** The CLIs report tokens in different shapes. A run without a report stays unknown and is not guessed. */
function written(runs: Attempt[]) {
  const known = runs.filter((r) => typeof r.usage?.output_tokens === "number");
  if (known.length === 0) return "Not reported";
  const total = known.reduce((n, r) => n + count(r.usage, "output_tokens"), 0).toLocaleString("en");
  return known.length === runs.length ? total : `${total}, from ${known.length} of ${runs.length} runs`;
}

export function Activity({ project }: { project: Project }) {
  const [ready, setReady] = useState<Record<string, string | null> | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Record<string, string | null>>("/agents").then(setReady, (e: unknown) => setError(message(e)));
  }, []);

  return (
    <div className="space-y-12">
      <section>
        <h2 className="mb-3 text-lg font-semibold">Agents</h2>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[44rem] text-left">
            <thead className="text-sm text-soft">
              <tr className="border-b border-line">
                {["Agent", "Sign-in", "Runs", "Failed or rejected", "Total time", "Tokens written"].map((h) => (
                  <th key={h} className="py-2 pr-6 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(Object.keys(CLIS) as Cli[]).map((id) => {
                const runs = project.attempts.filter((a) => a.provider === id);
                const problem = ready?.[id];
                return (
                  <tr key={id} className="border-b border-line/60 align-top tabular-nums">
                    <th scope="row" className="py-3 pr-6 font-medium">
                      {CLIS[id].name}
                      <span className="block text-sm font-normal text-soft">{CLIS[id].job}</span>
                    </th>
                    <td className={`py-3 pr-6 ${problem ? "text-rose" : ready ? "text-cyan" : "text-soft"}`}>{error || (ready ? (problem ?? "Ready") : "Checking…")}</td>
                    <td className="py-3 pr-6">{runs.length}</td>
                    <td className="py-3 pr-6">{runs.filter((a) => a.outcome !== "valid").length}</td>
                    <td className="py-3 pr-6">{runs.length ? duration(runs.reduce((n, a) => n + a.seconds, 0)) : "None yet"}</td>
                    <td className="py-3 pr-6">{runs.length ? written(runs) : "None yet"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-sm text-soft">Both run on your own subscriptions. Paid API calls are switched off.</p>
      </section>

      <div className="grid gap-10 lg:grid-cols-2">
        <section>
          <h2 className="mb-3 text-lg font-semibold">What happened</h2>
          <ul className="space-y-2">
            {project.events.map((e) => (
              <li key={e.id} className="grid grid-cols-[8.5rem_1fr] gap-3">
                <time dateTime={e.at} className="text-sm leading-6 text-soft tabular-nums">
                  {new Date(e.at).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
                </time>
                <span className="break-words">{e.message}</span>
              </li>
            ))}
          </ul>
        </section>
        <section>
          <h2 className="mb-3 text-lg font-semibold">Agent runs</h2>
          {project.attempts.length === 0 && <p className="text-soft">No agent has run yet.</p>}
          <ul className="space-y-2">
            {project.attempts.map((a, i) => (
              <li key={i} className="grid grid-cols-[6rem_1fr_auto] gap-3">
                <span>{a.role}</span>
                <span className="min-w-0 break-words text-soft">
                  {CLIS[a.provider as Cli]?.name ?? a.provider}, {a.model ?? "model not reported"}
                  {a.outcome !== "valid" && <span className="block text-amber">{a.outcome}</span>}
                </span>
                <span className="text-soft tabular-nums">{Math.round(a.seconds)} s</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
