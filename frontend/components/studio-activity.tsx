import { CheckCircle2, ChevronDown, CircleAlert, Film, Pause, ShieldCheck, Workflow } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ago, sentence, type Overview, type ProjectRow } from "@/lib/api";

type Event = Overview["events"][number];

function symbol(event: Event) {
  if (/failed|stopped|error|blocked/i.test(event.message)) return <CircleAlert className="text-rose" />;
  if (/pause/i.test(event.message)) return <Pause className="text-amber" />;
  if (/approved|completed|ready|finished/i.test(event.message)) return <CheckCircle2 className="text-leaf" />;
  if (/approval/i.test(event.message)) return <ShieldCheck className="text-amber" />;
  return event.kind === "stage" ? <Film className="text-ember" /> : <Workflow className="text-violet-300" />;
}

function recent(events: Event[]) {
  const groups = new Map<string, Event[]>();
  for (const event of events) {
    const key = event.project_id;
    const group = groups.get(key);
    if (!group) groups.set(key, [event]);
    else group.push(event);
  }
  return Array.from(groups.values());
}

export function Activity({ events, projects }: { events: Event[]; projects: ProjectRow[] }) {
  const [attention, setAttention] = useState(false);
  const [more, setMore] = useState(false);
  const groups = recent(events);
  const issues = projects.filter((p) => p.stage === "failed" || p.failed_scenes || (!p.demo && p.pending.length));
  const count = attention ? issues.length : groups.length;
  const limit = more ? count : 4;
  return (
    <section className="panel min-w-0 p-5">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h2 className="section-title">Activity</h2>
        <div className="flex rounded-xl bg-ink p-1 text-sm">
          {["Recent", "Needs you"].map((label, i) => (
            <button
              key={label}
              className="cursor-pointer rounded-lg px-3 py-1.5 text-soft hover:text-white aria-pressed:bg-raised aria-pressed:text-text"
              aria-pressed={attention === !!i}
              onClick={() => {
                setAttention(!!i);
                setMore(false);
              }}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {!count && <p className="py-6 text-soft">{attention ? "No outstanding issues or reviews." : "No activity yet."}</p>}
      <div className="divide-y divide-line/60">
        {attention
          ? issues.slice(0, limit).map((p) => {
              const blocked = p.stage === "failed" || p.failed_scenes > 0;
              return (
                <Link
                  href={`/projects/${p.id}${blocked ? "?view=activity" : p.pending.includes("final") ? "?view=video" : "?view=" + p.pending[0]}`}
                  key={p.id}
                  className="block py-4 text-sm hover:text-ember"
                >
                  <div className={blocked ? "text-rose" : "text-amber"}>
                    {p.stage === "failed" ? "Production stopped" : blocked ? "Scene failed" : "Review " + p.pending.join(" & ")}
                  </div>
                  {p.title}
                </Link>
              );
            })
          : groups.slice(0, limit).map(([event, ...others]) => (
              <details key={event.project_id} className="group py-4">
                <summary className="flex cursor-pointer list-none items-start gap-3 hover:text-ember">
                  <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-raised [&>svg]:size-[18px]">{symbol(event)}</span>
                  <span className="min-w-0 flex-1">
                    <span className="line-clamp-2 text-[0.9375rem] leading-snug font-semibold wrap-anywhere">{sentence(event.message)}</span>
                    <span className="mt-1 block wrap-anywhere text-sm text-soft">{event.title}</span>
                    <span className="mt-1 block text-xs text-soft">
                      {ago(event.at)} · {others.length + 1} {others.length ? "updates" : "update"}
                    </span>
                  </span>
                  <ChevronDown size={16} className="mt-1 shrink-0 text-soft transition group-open:rotate-180" />
                </summary>
                <div className="mt-3 space-y-3 rounded-xl bg-ink/60 p-3 text-sm wrap-anywhere">
                  {[event, ...others.slice(0, 3)].map((item) => (
                    <div key={item.id}>
                      <p>{sentence(item.message)}</p>
                      <time className="text-xs text-soft" dateTime={item.at}>
                        {new Date(item.at).toLocaleString()}
                      </time>
                    </div>
                  ))}
                  <Link href={`/projects/${event.project_id}?view=activity`} className="block text-ember hover:underline">
                    View project activity →
                  </Link>
                </div>
              </details>
            ))}
      </div>
      {count > 4 && (
        <button className="button-quiet mt-2 w-full text-sm" onClick={() => setMore(!more)}>
          {more ? "Show fewer" : `Show all ${count} projects`}
        </button>
      )}
    </section>
  );
}
