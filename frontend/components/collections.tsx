import { ChevronDown, Layers } from "lucide-react";
import type { ReactNode } from "react";
import type { ProjectRow } from "@/lib/api";

const partPattern = /^(.+), part (\d+) of (\d+)$/i;

export function Collections<T extends ProjectRow>({ rows, children }: {
  rows: T[];
  children: (items: T[]) => ReactNode;
}) {
  const groups = new Map<string, { title: string; items: T[] }>();
  const singles: T[] = [];
  for (const row of rows) {
    const part = row.title.match(partPattern);
    if (!part) {
      singles.push(row);
      continue;
    }
    // The upload endpoint timestamps successive parts one millisecond apart.
    // Recover the batch even when a filter hides part 1 or the title is reused.
    const batch = Date.parse(row.created_at) + Number(part[2]) - 1;
    const key = JSON.stringify([part[1], batch]);
    const group = groups.get(key) ?? { title: part[1], items: [] };
    group.items.push(row);
    groups.set(key, group);
  }

  return (
    <>
      {Array.from(groups, ([key, { title, items }]) => (
        <details key={key} className="group/series space-y-4">
          <summary className="panel flex cursor-pointer list-none items-center gap-4 p-4 hover:bg-raised [&::-webkit-details-marker]:hidden">
            <span className="rounded-xl bg-violet-400/15 p-3 text-violet-300"><Layers aria-hidden className="size-5" /></span>
            <span className="min-w-0 flex-1">
              <span className="block text-xl font-semibold wrap-anywhere">{title}</span>
              <span className="text-sm text-soft">{items.length} {items.length === 1 ? "video" : "videos"} · {items.filter(p => p.pending.length).length} not approved yet</span>
            </span>
            <ChevronDown aria-hidden className="size-5 group-open/series:rotate-180" />
          </summary>
          {children(items)}
        </details>
      ))}
      {singles.length > 0 && (
        <section className="space-y-4">
          {groups.size > 0 && <h2 className="text-lg font-semibold">Standalone videos</h2>}
          {children(singles)}
        </section>
      )}
    </>
  );
}

