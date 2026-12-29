"use client";

import { useState } from "react";
import { api, type Gate, message, type Project, send } from "@/lib/api";

const COPY: Record<Gate, { name: string; meaning: string }> = {
  screenplay: { name: "screenplay", meaning: "The words are correct and can be recorded, definitions included." },
  storyboard: { name: "storyboard", meaning: "The pictures teach the right idea and can be rendered in 4K." },
  final: { name: "video", meaning: "You watched this exact file and it is ready to export." },
};

export function DecisionPanel({ project, gate, blocking, onDone }: { project: Project; gate: Gate; blocking: number; onDone: () => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { digest, approved } = project.gates[gate];
  const last = project.approvals.find((a) => a.kind === gate && a.digest === digest);
  if (!digest) return null;

  async function decide(form: FormData) {
    setBusy(true);
    setError("");
    try {
      const body = { kind: gate, digest, decision: form.get("decision"), reviewer: form.get("reviewer"), note: form.get("note") };
      await api(`/projects/${project.id}/decisions/new`, send("POST", body));
      onDone();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-label={`Decide on the ${COPY[gate].name}`} className="rounded-lg bg-panel p-5">
      <h2 className="font-display text-xl font-semibold">
        {approved ? `You approved this ${COPY[gate].name}` : `Approve the ${COPY[gate].name}?`}
      </h2>
      <p className="mt-1 text-soft">{COPY[gate].meaning}</p>
      {last && (
        <p className="mt-2 text-sm text-soft">
          {last.decision === "approved" ? "Approved" : "Changes requested"} by {last.reviewer}, {new Date(last.at).toLocaleString()}
          {last.note && `: ${last.note}`}
        </p>
      )}
      {!approved && (
        <form action={decide} className="mt-4 grid gap-3 md:grid-cols-[14rem_1fr_auto_auto] md:items-end">
          <label>
            <span className="mb-1 block text-sm">Your name</span>
            <input name="reviewer" required minLength={2} maxLength={80} autoComplete="name" className="field" />
          </label>
          <label>
            <span className="mb-1 block text-sm">Note (optional)</span>
            <input name="note" maxLength={2000} className="field" />
          </label>
          <button name="decision" value="rejected" disabled={busy} className="button-quiet">
            Request changes
          </button>
          <button name="decision" value="approved" disabled={busy || blocking > 0} className="button-main">
            Approve {COPY[gate].name}
          </button>
        </form>
      )}
      {blocking > 0 && <p className="mt-3 text-rose">Fix {blocking} blocking problems before you approve.</p>}
      {error && (
        <p role="alert" className="mt-3 text-rose">
          {error}
        </p>
      )}
    </section>
  );
}
