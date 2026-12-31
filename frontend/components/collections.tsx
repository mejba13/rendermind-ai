import { ChevronDown, Layers } from "lucide-react";
import type { ReactNode } from "react";
import { type ProjectRow, seriesPart } from "@/lib/api";

export function Collections<T extends ProjectRow>({ rows, children }: { rows: T[]; children: (items: T[]) => ReactNode }) {
  const groups = new Map<string, { title: string; items: T[] }>();
  const singles: T[] = [];
  for (const row of rows) {
    const part = seriesPart(row.title);
    if (!part) {
      singles.push(row);
      continue;
    }
    // The upload endpoint timestamps successive parts one millisecond apart.
    // Recover the batch even when a filter hides part 1 or the title is reused.
    const batch = Date.parse(row.created_at) + part.part - 1;
    const key = JSON.stringify([part.lesson, batch]);
    const group = groups.get(key) ?? { title: part.lesson, items: [] };
    group.items.push(row);
    groups.set(key, group);
  }

  return (
    <>
      {Array.from(groups, ([key, { title, items }]) => (
        <details key={key} className="group/series space-y-4">
          <summary className="panel flex cursor-pointer list-none items-center gap-4 p-4 hover:bg-raised [&::-webkit-details-marker]:hidden">
            <span className="rounded-xl bg-violet-400/10 p-3 text-violet-300">
              <Layers aria-hidden className="size-5" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block card-title wrap-anywhere">{title}</span>
              <span className="text-sm text-soft">
                {items.length} {items.length === 1 ? "video" : "videos"}
                {items.some((p) => p.pending.length > 0) && `, ${items.filter((p) => p.pending.length > 0).length} awaiting review`}
                {items.some((p) => p.youtube) && `, ${items.filter((p) => p.youtube).length} on YouTube`}
              </span>
            </span>
            <span className="hidden gap-2 text-sm sm:flex">
              {items.some((p) => p.stage === "rendering" && !p.paused) && (
                <span className="rounded-full bg-ember/10 px-3 py-1 text-ember">
                  {items.filter((p) => p.stage === "rendering" && !p.paused).length} rendering
                </span>
              )}
              {items.some((p) => p.paused) && (
                <span className="rounded-full bg-white/5 px-3 py-1 text-soft">{items.filter((p) => p.paused).length} paused</span>
              )}
              {items.some((p) => p.stage === "failed") && (
                <span className="rounded-full bg-rose/10 px-3 py-1 text-rose">{items.filter((p) => p.stage === "failed").length} stopped</span>
              )}
            </span>
            <ChevronDown aria-hidden className="size-5 shrink-0 text-soft transition-transform group-open/series:rotate-180" />
          </summary>
          {children(items)}
        </details>
      ))}
      {singles.length > 0 && (
        <section className="space-y-4">
          {groups.size > 0 && <h2 className="section-title">Standalone videos</h2>}
          {children(singles)}
        </section>
      )}
    </>
  );
}
