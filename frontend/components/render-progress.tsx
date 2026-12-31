import { duration, type Project, type SceneRender } from "@/lib/api";

const SAMPLE = 8;

/** Uses the last finished scenes only, so scenes taken from the cache stop counting after a while. */
function secondsPerFrame(done: SceneRender[]): number | null {
  const recent = [...done].sort((a, b) => Date.parse(a.at) - Date.parse(b.at)).slice(-SAMPLE);
  if (recent.length < 4) return null;
  const window = (Date.parse(recent[recent.length - 1].at) - Date.parse(recent[0].at)) / 1000;
  const frames = recent.slice(1).reduce((n, r) => n + r.total, 0);
  return window > 0 && frames > 0 ? window / frames : null;
}

export function RenderProgress({ project }: { project: Project }) {
  const scenes = project.storyboard?.content.scenes ?? [];
  const known = project.renders.filter((r) => r.total > 0);
  const done = project.renders.filter((r) => r.status === "done");
  const active = project.renders.filter((r) => r.status === "rendering");
  const failed = project.renders.filter((r) => r.status === "failed");
  const average = known.length ? known.reduce((n, r) => n + r.total, 0) / known.length : 0;
  const total = known.reduce((n, r) => n + r.total, 0) + average * (scenes.length - known.length);
  const made = known.reduce((n, r) => n + (r.status === "done" ? r.total : r.done), 0);
  const percent = total ? Math.min(100, (made / total) * 100) : 0;
  const pace = secondsPerFrame(done);
  const name = (id: string) => scenes.find((s) => s.id === id)?.title ?? id;

  return (
    <section aria-label="Render progress" className="panel p-5 md:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 className="section-title">
          {done.length} of {scenes.length} scenes finished
        </h2>
        <p className="text-soft">
          {project.paused
            ? "Paused. Scenes that already started will finish."
            : pace
              ? `About ${duration((total - made) * pace)} left at the current speed`
              : "Time left appears after four scenes"}
        </p>
      </div>
      <progress value={percent} max={100} aria-label="Whole video" className="meter mt-3 h-2 w-full" />
      <ul className="mt-4 grid gap-x-8 gap-y-3 md:grid-cols-2">
        {active.map((r) => (
          <li key={r.scene_id}>
            <span className="flex flex-wrap justify-between gap-x-4 gap-y-1 text-sm">
              <span className="font-medium wrap-anywhere">{name(r.scene_id)}</span>
              <span className="shrink-0 text-soft tabular-nums">{r.total ? `${r.done} of ${r.total} frames` : "Recording the voice"}</span>
            </span>
            <progress value={r.done} max={r.total || 1} aria-label={name(r.scene_id)} className="meter mt-1 h-1 w-full" />
          </li>
        ))}
      </ul>
      {failed.length > 0 && <p className="mt-4 text-rose">Failed and may be tried again: {failed.map((r) => name(r.scene_id)).join(", ")}</p>}
      <p className="mt-4 text-sm text-soft">Keep the Mac plugged in and awake. Finished scenes are saved, so a stop never loses them.</p>
    </section>
  );
}
