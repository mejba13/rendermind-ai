"use client";

import { Play } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { BrandedCover, usePoster } from "@/components/branded-cover";
import { Cover } from "@/components/cover";
import { DeleteButton } from "@/components/delete";
import { useStudio } from "@/components/shell";
import { DemoBadge, StateLabel } from "@/components/ui";
import { YouTubeStatus } from "@/components/youtube";
import { ago, clock, day, size, type VideoRow, type VideoStatus } from "@/lib/api";
import type { State } from "@/lib/pipeline";

const STATUS: Record<VideoStatus, { state: State; words: string }> = {
  in_progress: { state: "working", words: "In progress" },
  needs_review: { state: "yours", words: "Not approved" },
  approved: { state: "done", words: "Approved" },
  failed: { state: "stopped", words: "Failed" },
  stopped: { state: "stopped", words: "Cancelled" },
};

/** Work that waits for a person is in progress, but nothing is running, so the live beam stays off. */
export function VideoStatusLabel({ video }: { video: VideoRow }) {
  if (video.status === "in_progress" && video.pending.length > 0) return <StateLabel state="yours">Plan not approved</StateLabel>;
  if (video.status === "in_progress" && video.paused) return <StateLabel state="paused" />;
  const { state, words } = STATUS[video.status];
  return <StateLabel state={state}>{words}</StateLabel>;
}

export const shape = (v: VideoRow) => (v.file?.width && v.file.height ? (v.file.width >= v.file.height ? "16:9" : "9:16") : "16:9");
export const quality = (v: VideoRow) => (v.file?.height ? (v.file.height >= 2160 ? "4K" : `${v.file.height}p`) : "4K planned");
const previewUrl = (v: VideoRow) => `/api/projects/${v.id}/files/${v.file!.preview ? "preview-1080p.mp4" : "video.mp4"}?v=${v.file!.digest}`;

function progress(v: VideoRow): string {
  if (v.file) return v.file.outdated ? `Shows version ${v.file.revision}, the plan is at version ${v.revision}` : `Made ${day(v.file.made_at)}`;
  if (v.stage === "rendering") return `${v.rendered} of ${v.scenes} scenes rendered`;
  return v.scenes ? `${v.scenes} scenes planned` : `Updated ${ago(v.updated_at)}`;
}

export function VideoCard({ video, onPlay, onChanged }: { video: VideoRow; onPlay: (v: VideoRow) => void; onChanged?: () => Promise<void> }) {
  return (
    <article className="panel flex min-w-0 flex-col overflow-hidden">
      <Thumb video={video} onPlay={onPlay} />
      <div className="flex flex-1 flex-col p-5">
        <h3 className="card-title">
          <Link href={`/projects/${video.id}${video.file ? "?view=video" : ""}`} className="hover:underline hover:underline-offset-4">
            {video.title}
          </Link>{" "}
          {video.demo && <DemoBadge />}
        </h3>
        <p className="mt-1.5 text-[0.9375rem] text-soft">{progress(video)}{video.file && ` · ${quality(video)} · ${shape(video)}`}</p>
        {video.stage === "rendering" && <progress value={video.rendered} max={video.scenes || 1} aria-label="Scenes rendered" className="meter mt-3 h-1.5 w-full" />}
        <div className="mt-auto flex flex-col items-start gap-3 pt-4 text-[0.9375rem]">
          <VideoStatusLabel video={video} />
          {video.file && onChanged && <YouTubeStatus video={video} onChanged={onChanged} />}
          <VideoActions video={video} onChanged={onChanged} />
        </div>
      </div>
    </article>
  );
}

/** The delete button and the YouTube record show only where the list can be read again afterwards. */
export function VideoActions({ video, onChanged }: { video: VideoRow; onChanged?: () => Promise<void> }) {
  const { reload } = useStudio();
  const review = video.pending[0];
  return (
    <span className="flex flex-wrap gap-x-4 gap-y-2">
      {video.file && (
        <a href={`/api/projects/${video.id}/files/qa-report.json`} download className="text-soft underline-offset-4 hover:text-text hover:underline">
          Quality report
        </a>
      )}
      <Link href={review ? `/projects/${video.id}?view=${review === "final" ? "video" : review}` : `/projects/${video.id}`} className="font-medium underline-offset-4 hover:underline">
        Open
      </Link>
      {onChanged && (
        <DeleteButton
          project={video}
          className="inline-flex cursor-pointer items-center gap-1.5 text-soft underline-offset-4 hover:text-rose hover:underline"
          onDeleted={async () => {
            await Promise.all([onChanged(), reload()]);
          }}
        />
      )}
    </span>
  );
}

export function Thumb({ video, onPlay, small }: { video: VideoRow; onPlay: (v: VideoRow) => void; small?: boolean }) {
  const picture = !small ? <BrandedCover title={video.title} words={video.thumbnail} /> : <Cover project={video} scene={video.cover} version={video.digest} className="absolute inset-0 size-full" />;
  if (!video.file) {
    return <div className="relative aspect-video overflow-hidden">{picture}</div>;
  }
  return (
    <button onClick={() => onPlay(video)} className="group relative block aspect-video w-full cursor-pointer overflow-hidden -outline-offset-2">
      {picture}
      <span className="absolute inset-0 grid place-items-center bg-ink/0 transition-colors group-hover:bg-ink/35">
        <span className={`grid place-items-center rounded-full bg-text text-ink ${small ? "size-8" : "absolute bottom-[28%] right-[5%] size-10"}`}>
          <Play aria-hidden className={`fill-current ${small ? "size-3.5" : "size-5"}`} />
        </span>
      </span>
      {!small && video.file.seconds !== null && (
        <span className="absolute right-2 top-2 rounded-md bg-ink/85 px-1.5 py-0.5 text-xs font-semibold tabular-nums">{clock(video.file.seconds)}</span>
      )}
      <span className="sr-only">Play {video.title}</span>
    </button>
  );
}

export function VideoDialog({ video, onClose }: { video: VideoRow | null; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const poster = usePoster(video?.title, video?.thumbnail);
  useEffect(() => {
    if (video) dialog.current?.showModal();
  }, [video]);
  if (!video?.file) return null;
  return (
    <dialog ref={dialog} onClose={onClose} onClick={(e) => e.target === dialog.current && dialog.current?.close()} aria-label={video.title} className="panel m-auto w-[min(72rem,calc(100vw-2rem))] max-w-none overflow-hidden text-text backdrop:bg-ink/85">
      <video controls autoPlay playsInline poster={poster} className="aspect-video max-h-[75dvh] w-full bg-ink" src={previewUrl(video)}>
        <track kind="captions" srcLang="en" label="English" src={`/api/projects/${video.id}/files/captions.vtt`} />
      </video>
      <div className="flex flex-wrap items-center justify-between gap-4 p-4 md:px-6">
        <div>
          <h2 className="section-title">
            {video.title} {video.demo && <DemoBadge />}
          </h2>
          <p className="text-sm text-soft">
            {video.file.width}×{video.file.height}
            {video.file.bytes !== null && `, ${size(video.file.bytes)}`}
          </p>
        </div>
        <div className="flex gap-2">
          <Link href={`/projects/${video.id}?view=video`} className="button-main">
            Open project
          </Link>
          <button onClick={() => dialog.current?.close()} className="button-quiet">
            Close
          </button>
        </div>
      </div>
    </dialog>
  );
}
