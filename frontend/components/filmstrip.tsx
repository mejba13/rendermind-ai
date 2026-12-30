import Link from "next/link";
import { Cover } from "@/components/cover";
import type { Project } from "@/lib/api";

/** Real frames from the lesson, in order. Long lessons show an even selection. */
export function Filmstrip({ project, frames = 10 }: { project: Project; frames?: number }) {
  const scenes = project.storyboard?.content.scenes ?? [];
  if (scenes.length === 0) return null;
  const step = Math.max(1, scenes.length / frames);
  const shown = Array.from({ length: Math.min(frames, scenes.length) }, (_, i) => scenes[Math.floor(i * step)]);
  return (
    <ul aria-label="Frames from this lesson" className="flex gap-1 relative overflow-x-auto">
      {shown.map((s) => (
        <li key={s.id} className="min-w-20 flex-1">
          <Link href={`/projects/${project.id}?view=storyboard&scene=${s.id}`} title={s.title} className="block opacity-80 transition-opacity hover:opacity-100 focus-visible:opacity-100">
            <Cover project={project} scene={s.id} version={project.storyboard!.digest} className="aspect-video w-full rounded-md" />
            <span className="sr-only">{s.title}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
