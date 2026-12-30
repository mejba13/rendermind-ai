"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useState } from "react";
import { usePoster } from "@/components/branded-cover";
import { Findings } from "@/components/findings";
import { YouTubeStatus } from "@/components/youtube";
import type { Project } from "@/lib/api";

const FILES: Record<string, string> = {
  "video.mp4": "4K video for YouTube",
  "preview-1080p.mp4": "1080p video for social media",
  "captions.srt": "Captions for YouTube",
  "captions.vtt": "Captions for websites",
  "chapters.txt": "Chapter times for the video description",
  "youtube.txt": "Title, description and tags for YouTube",
  "storyboard.json": "Storyboard data",
  "evidence.json": "Source line for every definition",
  "qa-report.json": "Quality report",
};

export function Video({ project, onChanged }: { project: Project; onChanged: () => void | Promise<void> }) {
  const made = project.export;
  const poster = usePoster(made ? project.title : undefined, project.storyboard?.content.package?.thumbnail);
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
      <YouTubeStatus video={project} onChanged={onChanged} />
      {made.files.includes("youtube.txt") && <YouTubeText url={`${url("youtube.txt")}?v=${made.digest}`} />}
      <div className="grid gap-10 md:grid-cols-2">
        <section>
          <h2 className="mb-3 section-title">Quality checks</h2>
          <Findings items={made.report.findings} />
          <h2 className="mt-8 mb-3 section-title">Measured from the file</h2>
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
          <h2 className="mb-3 section-title">Download</h2>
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

const LISTING = [
  { key: "TITLE", name: "Title" },
  { key: "DESCRIPTION", name: "Description" },
  { key: "TAGS", name: "Tags" },
];

/** The text for the upload form, one block for each field there. */
function YouTubeText({ url }: { url: string }) {
  const [text, setText] = useState<string | null>(null);
  useEffect(() => {
    const stop = new AbortController();
    fetch(url, { signal: stop.signal })
      .then((r) => (r.ok ? r.text() : null))
      .then(setText)
      .catch(() => undefined); // The same file is in the download list.
    return () => stop.abort();
  }, [url]);
  if (!text) return null;
  const parts = text.split(/^(TITLE|DESCRIPTION|TAGS)$/m);
  return (
    <section>
      <h2 className="section-title">Text for YouTube</h2>
      <p className="mt-1 text-soft">Written by the agents and fact-checked. Copy each part into the upload form.</p>
      <dl className="mt-4 border-t border-line/60">
        {LISTING.map(({ key, name }) => {
          const value = parts[parts.indexOf(key) + 1]?.trim() ?? "";
          return (
            <div key={key} className="grid gap-x-6 gap-y-1 border-b border-line/60 py-4 md:grid-cols-[8rem_1fr_auto]">
              <dt className="font-medium">{name}</dt>
              <dd className="max-w-[75ch] break-words whitespace-pre-line text-soft">{value}</dd>
              <dd>
                <CopyButton name={name} value={value} />
              </dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}

function CopyButton({ name, value }: { name: string; value: string }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 2000);
    return () => clearTimeout(timer);
  }, [copied]);
  return (
    <button onClick={() => void navigator.clipboard.writeText(value).then(() => setCopied(true))} className="button-quiet gap-2">
      {copied ? <Check aria-hidden className="size-4 text-leaf" /> : <Copy aria-hidden className="size-4" />}
      <span aria-live="polite">{copied ? "Copied" : "Copy"}</span>
      <span className="sr-only"> {name}</span>
    </button>
  );
}
