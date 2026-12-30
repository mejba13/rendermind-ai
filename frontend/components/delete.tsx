"use client";

import { Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { api, message } from "@/lib/api";

interface Target {
  id: string;
  title: string;
  demo: boolean;
}

/** Asks first, in the page. Deleting cannot be undone, so the safe answer has the focus. */
export function DeleteButton({ project, onDeleted, className = "button-quiet gap-2" }: { project: Target; onDeleted: () => void | Promise<void>; className?: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    setBusy(true);
    setError("");
    try {
      await api(`/projects/${project.id}`, { method: "DELETE" });
      dialog.current?.close();
      await onDeleted();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button
        type="button"
        className={className}
        onClick={() => {
          setError("");
          dialog.current?.showModal();
        }}
      >
        <Trash2 aria-hidden className="size-4" /> Delete
        <span className="sr-only"> {project.title}</span>
      </button>
      <dialog
        ref={dialog}
        onCancel={(e) => busy && e.preventDefault()}
        aria-labelledby={`delete-${project.id}`}
        className="panel m-auto w-[min(30rem,calc(100vw-2rem))] p-6 text-left text-base whitespace-normal text-text backdrop:bg-ink/85"
      >
        <h2 id={`delete-${project.id}`} className="font-display text-xl font-semibold break-words">
          Delete “{project.title}”?
        </h2>
        <p className="mt-2 text-soft">
          {project.demo
            ? "This removes the demo from the studio. The sample video file stays on your Mac."
            : "This stops any work on it, and removes the video, storyboard, recordings, approvals and history. You cannot undo it."}
        </p>
        {error && (
          <p role="alert" className="mt-3 text-rose">
            {error}
          </p>
        )}
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <button type="button" autoFocus disabled={busy} className="button-quiet" onClick={() => dialog.current?.close()}>
            Keep it
          </button>
          <button type="button" disabled={busy} className="button border border-rose/60 text-rose hover:bg-rose/10" onClick={remove}>
            {busy ? "Deleting…" : "Delete video"}
          </button>
        </div>
      </dialog>
    </>
  );
}
