import type { Finding, Scene } from "@/lib/api";

export function Findings({ items, scenes = [], onPick }: { items: Finding[]; scenes?: Scene[]; onPick?: (id: string) => void }) {
  if (items.length === 0) return <p className="text-soft">No problems found.</p>;
  return (
    <ul className="space-y-3">
      {items.map((f, i) => (
        <li key={i} className="grid max-w-4xl grid-cols-[5rem_1fr]">
          <span className={f.severity === "blocking" ? "font-semibold text-rose" : "font-semibold text-amber"}>{f.severity === "blocking" ? "Must fix" : "Check"}</span>
          <div>
            {f.scene_id && onPick && (
              <button className="cursor-pointer underline underline-offset-4" onClick={() => onPick(f.scene_id!)}>
                {scenes.find((s) => s.id === f.scene_id)?.title ?? f.scene_id}
              </button>
            )}
            <p className="text-soft">{f.message}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}
