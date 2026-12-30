import type { Attempt } from "@/lib/api";

const NAMES: Record<string, string> = { claude_cli: "Claude Code", codex_cli: "Codex" };
const COLORS: Record<string, string> = { claude_cli: "bg-claude", codex_cli: "bg-codex" };
const JOBS: Record<string, string> = { storyboard: "Plan scenes", "fact-check": "Check facts" };
const tokens = (a: Attempt) => (typeof a.usage?.output_tokens === "number" ? `${a.usage.output_tokens.toLocaleString("en")} tokens written` : "Tokens not reported");

/** One bar for each stored run. Runs of a chapter are saved together, so only that shared time is shown. */
export function AgentRuns({ attempts }: { attempts: Attempt[] }) {
  if (attempts.length === 0) return <p className="text-soft">No agent run is recorded for this production.</p>;
  const longest = Math.max(...attempts.map((a) => a.seconds));
  const groups = new Map<string, Attempt[]>();
  // The order inside a chapter is not stored, so planning is listed before checking.
  for (const a of [...attempts].sort((x, y) => y.role.localeCompare(x.role))) groups.set(a.at, [...(groups.get(a.at) ?? []), a]);
  return (
    <div>
      <p className="mb-4 flex flex-wrap gap-x-6 gap-y-1 text-sm text-soft">
        {Object.entries(NAMES).map(([id, name]) => (
          <span key={id} className="flex items-center gap-2">
            <span aria-hidden className={`size-2.5 rounded-[3px] ${COLORS[id]}`} />
            {name}
          </span>
        ))}
        <span>Bar length shows how long a run took</span>
      </p>
      <ol tabIndex={0} aria-label="Agent runs" className="max-h-[40rem] space-y-5 relative overflow-y-auto pr-1">
        {[...groups].sort(([x], [y]) => Date.parse(y) - Date.parse(x)).map(([at, runs]) => (
          <li key={at}>
            <h3 className="mb-1 text-sm text-soft">Chapter saved at {new Date(at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}</h3>
            <ul>
              {runs.map((a, i) => (
                <li key={i} title={`${NAMES[a.provider] ?? a.provider}, ${a.model ?? "model not reported"}, ${tokens(a)}`} className="grid grid-cols-[6.5rem_1fr_3rem] items-center gap-3 rounded-md py-1 hover:bg-raised/60">
                  <span className="text-sm">{JOBS[a.role] ?? a.role}</span>
                  <span className="min-w-0">
                    <span className={`block h-2.5 min-w-1 rounded-r-[4px] ${COLORS[a.provider] ?? "bg-soft"}`} style={{ width: `${(a.seconds / longest) * 100}%` }} />
                    {a.outcome !== "valid" && <span className="mt-1 block text-sm break-words text-amber">{a.outcome}</span>}
                  </span>
                  <span className="text-right text-sm text-soft tabular-nums">{a.seconds.toFixed(1)} s</span>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </div>
  );
}
