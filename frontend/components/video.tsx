import { usePoster } from "@/components/branded-cover";
import { Findings } from "@/components/findings";
import type { Project } from "@/lib/api";

const FILES: Record<string, string> = {
  "video.mp4": "4K video for YouTube",
  "preview-1080p.mp4": "1080p video for social media",
  "captions.srt": "Captions for YouTube",
  "captions.vtt": "Captions for websites",
  "chapters.txt": "Chapter times for the video description",
  "storyboard.json": "Storyboard data",
  "evidence.json": "Source line for every definition",
  "qa-report.json": "Quality report",
};

export function Video({ project }: { project: Project }) {
  const made = project.export;
  const poster = usePoster(made ? project.title : undefined);
  if (!made) {
    return <p className="text-soft">No video yet. Rendering starts after you approve the screenplay and the storyboard.</p>;
  }
  const preview = made.files.includes("preview-1080p.mp4") ? "preview-1080p.mp4" : "video.mp4";
  const url = (file: string) => `/api/projects/${project.id}/files/${file}`;
  return (
    <div className="space-y-10">
      {made.revision !== project.storyboard?.revision && (
        <p className="text-amber">This video shows version {made.revision}. The storyboard has changed since then, so approve the new version to render again.</p>
      )}
      <video controls preload="metadata" poster={poster} className="aspect-video w-full rounded-lg bg-ink" src={`${url(preview)}?v=${made.digest}`}>
        <track kind="captions" srcLang="en" label="English" src={`${url("captions.vtt")}?v=${made.digest}`} />
      </video>
      <div className="grid gap-10 md:grid-cols-2">
        <section>
          <h2 className="mb-3 text-lg font-semibold">Quality checks</h2>
          <Findings items={made.report.findings} />
          <h2 className="mt-8 mb-3 text-lg font-semibold">Measured from the file</h2>
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1">
            {Object.entries(made.report.measured).map(([k, v]) => (
              <div key={k} className="contents">
                <dt className="text-soft">{k.replaceAll("_", " ")}</dt>
                <dd className="break-words">{v}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section>
          <h2 className="mb-3 text-lg font-semibold">Download</h2>
          {!project.gates.final.approved && <p className="mb-3 text-amber">Not approved yet. Treat these files as drafts.</p>}
          <ul>
            {made.files.map((f) => (
              <li key={f} className="border-b border-line/60">
                <a href={url(f)} download className="flex min-h-12 flex-wrap items-center justify-between gap-x-4 hover:text-ember">
                  <span>{FILES[f] ?? f}</span>
                  <span className="text-sm text-soft">{f}</span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
