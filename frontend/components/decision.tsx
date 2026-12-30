"use client";

import { useState } from "react";
import { api, AUTOMATIC, type Gate, message, type Project, send } from "@/lib/api";

const COPY: Record<Gate, { name: string; meaning: string; change: string }> = {
  screenplay: {
    name: "screenplay",
    meaning: "You read the words, they are correct, and the voice can record them.",
    change: "Use Edit next to an explanation to change it. A definition changes only in your lesson file, as a new production.",
  },
  storyboard: {
    name: "storyboard",
    meaning: "The pictures teach the right idea and can be rendered in 4K.",
    change: "Open the scene and use “Edit this picture”. The new version comes back here for your approval.",
  },
  final: {
    name: "video",
    meaning: "You watched this exact file and it is ready to use. Nothing is published.",
    change: "Change the storyboard or an explanation, approve the new version, then cancel and continue production. Only changed scenes render again.",
  },
};
/** Enter would press the first button. A decision needs a deliberate click. */
const noEnter = (e: React.KeyboardEvent) => {
  if (e.key === "Enter") e.preventDefault();
};
const NAME_KEY = "rendermind-reviewer";

export function DecisionPanel({ project, gate, blocking, progress, onDone }: { project: Project; gate: Gate; blocking: number; progress?: string; onDone: () => Promise<void> }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reviewer, setReviewer] = useState(() => localStorage.getItem(NAME_KEY) ?? "");
  const [note, setNote] = useState("");
  const [open, setOpen] = useState(false);
  const { digest, approved } = project.gates[gate];
  const last = project.approvals.find((a) => a.kind === gate && a.digest === digest);
  if (!digest) return null;
  const copy = COPY[gate];

  async function decide(decision: "approved" | "rejected") {
    setBusy(true);
    setError("");
    try {
      await api(`/projects/${project.id}/decisions/new`, send("POST", { kind: gate, digest, decision, reviewer: reviewer.trim(), note }));
      localStorage.setItem(NAME_KEY, reviewer.trim());
      setNote("");
      await onDone();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  if (approved && last?.reviewer === AUTOMATIC) {
    return (
      <p className="text-soft">
        <strong className="font-semibold text-text">This {copy.name} was approved automatically.</strong> {last.note} {new Date(last.at).toLocaleString()}
      </p>
    );
  }
  if (approved) {
    return (
      <p className="text-soft">
        <strong className="font-semibold text-text">You approved this {copy.name}.</strong> {last && `${last.reviewer}, ${new Date(last.at).toLocaleString()}`}
      </p>
    );
  }

  return (
    <section aria-label={`Decide on the ${copy.name}`} className={`z-20 rounded-2xl border border-line bg-raised px-4 py-3 shadow-[0_-8px_24px_var(--color-ink)] md:sticky md:bottom-4 md:px-5 ${open ? "" : "sticky bottom-3"}`}>
      <div className="flex items-center justify-between gap-4">
        <h2 className="text-lg font-semibold">
          Approve the {copy.name}?{progress && <span className="block text-base font-normal text-soft tabular-nums sm:ml-3 sm:inline">{progress}</span>}
        </h2>
        <button aria-expanded={open} className={open ? "button-quiet" : "button-main"} onClick={() => setOpen(!open)}>
          {open ? "Close" : "Decide"}
        </button>
      </div>
      {last?.decision === "rejected" && (
        <p className="mt-2 text-amber">
          {last.reviewer} asked for changes{last.note && `: “${last.note}”`}. {copy.change}
        </p>
      )}
      {open && <p className="mt-1 text-soft">{copy.meaning}</p>}
      <form
        hidden={!open}
        className="mt-3 gap-3 not-[[hidden]]:grid lg:grid-cols-[13rem_1fr_auto_auto] lg:items-end"
        onSubmit={(e) => {
          e.preventDefault();
          const button = (e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
          void decide(button?.value === "approved" ? "approved" : "rejected");
        }}
      >
        <label>
          <span className="mb-1 block text-sm">Your name</span>
          <input value={reviewer} onChange={(e) => setReviewer(e.target.value)} onKeyDown={noEnter} required minLength={2} maxLength={80} autoComplete="name" className="field" />
        </label>
        <label>
          <span className="mb-1 block text-sm">Note (optional)</span>
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            onKeyDown={noEnter}
            maxLength={2000}
            className="field"
          />
        </label>
        <button value="rejected" disabled={busy} className="button-quiet">
          Request changes
        </button>
        <button value="approved" disabled={busy || blocking > 0} className="button-main">
          {busy ? "Saving…" : `Approve ${copy.name}`}
        </button>
      </form>
      {blocking > 0 && (
        <p className="mt-3 text-rose">
          {blocking === 1 ? "One problem" : `${blocking} problems`} must be fixed before you can approve.
        </p>
      )}
      {error && (
        <p role="alert" className="mt-3 text-rose">
          {error}
        </p>
      )}
    </section>
  );
}
