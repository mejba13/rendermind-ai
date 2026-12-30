"use client";

import { useRef, useState } from "react";
import { Cover } from "@/components/cover";
import { Loading, Problem } from "@/components/ui";
import { clock, type Project } from "@/lib/api";
import { useApi } from "@/lib/use-api";

interface Track {
  scene_id: string;
  seconds: number;
  cues: { start: number; end: number; text: string }[];
}

export function Voice({ project }: { project: Project }) {
  const finished = project.renders.filter((r) => r.status === "done").length;
  const { data, error } = useApi<Track[]>(`/projects/${project.id}/voice?v=${project.storyboard?.digest ?? ""}-${finished}`);
  if (error) return <Problem>{error}</Problem>;
  if (!data) return <Loading label="recordings" />;
  if (data.length === 0) return <p className="text-soft">No recording yet. The voice is recorded when the scenes render, after you approve the plan.</p>;
  const total = data.reduce((n, t) => n + t.seconds, 0);
  return (
    <section>
      <p className="mb-4 text-soft">
        {data.length} recorded {data.length === 1 ? "scene" : "scenes"}, {clock(total)} in total. Select a caption to hear it from there.
      </p>
      <ul className="space-y-3">
        {data.map((t) => (
          <TrackRow key={t.scene_id} project={project} track={t} />
        ))}
      </ul>
    </section>
  );
}

function TrackRow({ project, track }: { project: Project; track: Track }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [time, setTime] = useState(-1);
  const title = project.storyboard?.content.scenes.find((s) => s.id === track.scene_id)?.title ?? track.scene_id;
  return (
    <li className="panel grid gap-5 p-5 md:grid-cols-[15rem_1fr]">
      <div>
        <Cover project={project} scene={track.scene_id} version={project.storyboard!.digest} className="aspect-video w-full rounded-lg" />
        <h3 className="mt-3 font-semibold">{title}</h3>
        <p className="text-sm text-soft tabular-nums">
          {track.seconds.toFixed(1)} seconds, {track.cues.length} captions
        </p>
      </div>
      <div className="min-w-0">
        <audio ref={audio} controls preload="none" aria-label={`Narration for ${title}`} src={`/api/projects/${project.id}/scenes/${track.scene_id}/voice`} onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)} className="w-full" />
        <ol className="mt-3">
          {track.cues.map((c) => (
            <li key={c.start}>
              <button
                aria-current={time >= c.start && time < c.end}
                onClick={() => {
                  if (!audio.current) return;
                  audio.current.currentTime = c.start;
                  void audio.current.play();
                }}
                className="grid w-full cursor-pointer grid-cols-[3rem_1fr] rounded-lg px-2 py-1.5 text-left hover:bg-raised aria-[current=true]:bg-raised"
              >
                <span className="text-sm leading-6 text-soft tabular-nums">{clock(c.start)}</span>
                <span>{c.text}</span>
              </button>
            </li>
          ))}
        </ol>
      </div>
    </li>
  );
}
