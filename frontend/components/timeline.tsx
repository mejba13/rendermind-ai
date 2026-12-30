import Link from "next/link";
import type { Overview } from "@/lib/api";
import { seriesPart } from "@/lib/api";

type Track = Overview["queue"][number];

/** Every production in render order. One clip is one scene, and a clip fills up while its frames render. */
export function Timeline({ tracks, paused }: { tracks: Track[]; paused: Set<string> }) {
  const longest = Math.max(...tracks.map((t) => t.total), 1);
  // Lessons of very different length would make the clips of the short ones unreadable, so the scale has a ceiling.
  const scale = Math.min(longest, 24);
  return (
    <ol className="border-t border-line/60">
      {tracks.map((track) => (
        <li key={track.project_id}>
          <Link href={`/projects/${track.project_id}`} className="group grid items-center gap-x-6 gap-y-2 border-b border-line/60 py-3.5 transition-colors hover:bg-panel sm:grid-cols-[13rem_1fr_8rem]">
            <Name title={track.title} />
            <Clips track={track} width={Math.min(1, track.total / scale)} />
            <span className="text-sm text-soft tabular-nums sm:text-right">
              {track.done} of {track.total} scenes
              {track.failed > 0 && <span className="text-rose">, {track.failed} failed</span>}
              {track.waiting > 0 && paused.has(track.project_id) && <span className="sr-only">, paused</span>}
            </span>
          </Link>
        </li>
      ))}
    </ol>
  );
}

function Name({ title }: { title: string }) {
  const part = seriesPart(title);
  return (
    <span className="truncate font-medium" title={title}>
      {part ? (
        <>
          {part.lesson} <span className="text-soft">{part.part}</span>
          <span className="sr-only"> of {part.of}</span>
        </>
      ) : (
        title
      )}
    </span>
  );
}

function Clips({ track, width }: { track: Track; width: number }) {
  const clips = Array.from({ length: track.total }, (_, i) => {
    if (i < track.done) return 1;
    const active = track.active[i - track.done];
    return active ? Math.max(0.08, active.total ? active.done / active.total : 0) : 0;
  });
  return (
    <span aria-hidden className={`flex h-5 ${track.total > 40 ? "gap-px" : "gap-[3px]"}`} style={{ width: `${width * 100}%` }}>
      {clips.map((part, i) => (
        <span key={i} className="relative min-w-0 flex-1 overflow-hidden rounded-[2px] bg-line/70 transition-colors group-hover:bg-line">
          {part > 0 && <span className={`absolute inset-y-0 left-0 ${part === 1 ? "bg-clay" : "beam"}`} style={{ width: `${part * 100}%` }} />}
        </span>
      ))}
    </span>
  );
}
