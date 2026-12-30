"use client";

import { Check, CircleDashed, ExternalLink, RefreshCw } from "lucide-react";
import { useRef, useState } from "react";
import { api, day, message, send } from "@/lib/api";

interface Target {
  id: string;
  title: string;
  youtube?: { url: string; at: string; outdated: boolean } | null;
}

/** Whether a finished video is on YouTube, and the form that records it. */
export function YouTubeStatus({ video, onChanged }: { video: Target; onChanged: () => void | Promise<void> }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const made = video.youtube;

  async function save(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
      await onChanged();
      dialog.current?.close();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <span className="flex flex-wrap items-center gap-x-4 gap-y-1">
      {!made ? (
        <span className="inline-flex items-center gap-2 text-soft">
          <CircleDashed aria-hidden className="size-4" /> Not on YouTube
        </span>
      ) : (
        <a href={made.url} target="_blank" rel="noreferrer" title={`Recorded on ${day(made.at)}`} className={`text-link inline-flex items-center gap-2 ${made.outdated ? "text-amber" : ""}`}>
          {made.outdated ? <RefreshCw aria-hidden className="size-4" /> : <Check aria-hidden className="size-4 text-leaf" />}
          {made.outdated ? "Older version on YouTube" : "On YouTube"}
          <ExternalLink aria-hidden className="size-3.5 text-soft" />
          <span className="sr-only"> {video.title}, opens in a new tab</span>
        </a>
      )}
      <button
        type="button"
        className="cursor-pointer text-soft underline-offset-4 hover:text-text hover:underline"
        onClick={() => {
          setError("");
          dialog.current?.showModal();
        }}
      >
        {made ? "Change" : "Add link"}
        <span className="sr-only"> for {video.title}</span>
      </button>
      <dialog ref={dialog} aria-labelledby={`youtube-${video.id}`} className="panel m-auto w-[min(32rem,calc(100vw-2rem))] p-6 text-left text-base font-normal whitespace-normal text-text backdrop:bg-ink/85">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const url = String(new FormData(e.currentTarget).get("url"));
            void save(() => api(`/projects/${video.id}/youtube`, send("PUT", { url })));
          }}
        >
          <h2 id={`youtube-${video.id}`} className="title">
            Record the upload
          </h2>
          <p className="mt-2 text-soft">Upload “{video.title}” to YouTube, then paste its link here. The studio only keeps the link. It does not upload or check anything.</p>
          <label className="mt-5 block font-medium">
            YouTube link
            <input key={made?.url} name="url" type="url" required defaultValue={made?.url} placeholder="https://youtu.be/…" className="field mt-2 font-normal" />
          </label>
          {error && (
            <p role="alert" className="mt-3 text-rose">
              {error}
            </p>
          )}
          <div className="mt-6 flex flex-wrap justify-end gap-2">
            {made && (
              <button type="button" disabled={busy} className="button-quiet mr-auto" onClick={() => void save(() => api(`/projects/${video.id}/youtube`, { method: "DELETE" }))}>
                Not on YouTube
              </button>
            )}
            <button type="button" disabled={busy} className="button-quiet" onClick={() => dialog.current?.close()}>
              Cancel
            </button>
            <button disabled={busy} className="button-main">
              {busy ? "Saving…" : "Save link"}
            </button>
          </div>
        </form>
      </dialog>
    </span>
  );
}
