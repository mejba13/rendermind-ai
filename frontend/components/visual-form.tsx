"use client";

import { useState } from "react";
import { api, message, type Project, type Scene, send } from "@/lib/api";

type Json = string | number | boolean | null | Json[] | { [key: string]: Json };

const HIGHLIGHTS = ["none", "input", "hidden", "output", "nodes", "edges"];
const NAMES: Record<string, string> = {
  hidden_index: "Position of the hidden word (first is 0, empty for none)",
  highlight: "Part to highlight",
  layers: "Circles in each layer",
  spokes: "Parts around the centre",
  sorted: "Show as sorted groups",
  query: "Show a search point",
  loop: "Last step leads back to the first",
  value: "Size, from 0 to 1",
};
const nameOf = (key: string) => NAMES[key] ?? (key[0].toUpperCase() + key.slice(1)).replaceAll("_", " ");
const isObject = (v: Json): v is { [key: string]: Json } => typeof v === "object" && v !== null && !Array.isArray(v);

function Field({ name, label, value, onChange }: { name: string; label: string; value: Json; onChange: (v: Json) => void }) {
  if (Array.isArray(value)) {
    const swap = (i: number, v: Json) => onChange(value.map((old, k) => (k === i ? v : old)));
    return (
      <fieldset>
        <legend className="mb-1 text-sm">{label}</legend>
        <ul className="space-y-2">
          {value.map((item, i) => (
            <li key={i} className="flex items-start gap-2">
              <div className={Array.isArray(item) || isObject(item) ? "grow rounded-md border border-line/60 p-3" : "grow"}>
                <Field name={name} label={`${label}, ${i + 1}`} value={item} onChange={(v) => swap(i, v)} />
              </div>
              <button type="button" aria-label={`Remove ${label}, ${i + 1}`} className="button-quiet px-3" onClick={() => onChange(value.filter((_, k) => k !== i))}>
                Remove
              </button>
            </li>
          ))}
        </ul>
        {(value.length > 0 || name === "links") && (
          <button type="button" className="mt-1 min-h-11 cursor-pointer text-sm text-soft underline underline-offset-4 hover:text-text" onClick={() => onChange([...value, value.at(-1) ?? { source: 0, target: 1 }])}>
            Add one more
          </button>
        )}
      </fieldset>
    );
  }
  if (isObject(value)) {
    return (
      <div className="space-y-3">
        {Object.entries(value)
          .filter(([k]) => k !== "type")
          .map(([k, v]) => (
            <Field key={k} name={k} label={nameOf(k)} value={v} onChange={(next) => onChange({ ...value, [k]: next })} />
          ))}
      </div>
    );
  }
  if (typeof value === "boolean") {
    return (
      <label className="flex min-h-11 cursor-pointer items-center gap-3">
        <input type="checkbox" checked={value} onChange={(e) => onChange(e.target.checked)} className="size-4 accent-violet" />
        {label}
      </label>
    );
  }
  if (name === "highlight") {
    return (
      <label className="block">
        <span className="mb-1 block text-sm">{label}</span>
        <select value={String(value)} onChange={(e) => onChange(e.target.value)} className="field">
          {HIGHLIGHTS.map((h) => (
            <option key={h}>{h}</option>
          ))}
        </select>
      </label>
    );
  }
  const numeric = typeof value === "number" || name === "hidden_index";
  const inList = / \d+$/.test(label);
  return (
    <label className="block">
      <span className={inList ? "sr-only" : "mb-1 block text-sm"}>{label}</span>
      <input
        type={numeric ? "number" : "text"}
        step="any"
        value={value ?? ""}
        maxLength={24}
        placeholder={name === "tags" ? "No answer" : undefined}
        onChange={(e) => {
          const text = e.target.value;
          const empty = text === "" && (numeric || name === "tags");
          onChange(empty ? null : numeric ? Number(text) : text);
        }}
        className="field"
      />
    </label>
  );
}

export function VisualForm({ project, scene, onSaved }: { project: Project; scene: Scene; onSaved: () => Promise<void> }) {
  const [visual, setVisual] = useState<Json>(scene.visual as Json);
  const [code, setCode] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function save() {
    setBusy(true);
    setError("");
    try {
      const body: unknown = code === null ? visual : JSON.parse(code);
      await api(`/projects/${project.id}/scenes/${scene.id}/visual`, send("PUT", { visual: body, base_digest: project.storyboard!.digest }));
      await onSaved();
    } catch (e) {
      setError(e instanceof SyntaxError ? "This is not valid JSON. Check the commas and quotes." : message(e));
    } finally {
      setBusy(false);
    }
  }

  function toggleCode() {
    try {
      if (code !== null) setVisual(JSON.parse(code) as Json);
      setCode(code === null ? JSON.stringify(visual, null, 2) : null);
      setError("");
    } catch {
      setError("This is not valid JSON. Check the commas and quotes.");
    }
  }

  return (
    <details className="rounded-lg bg-panel">
      <summary className="flex min-h-11 cursor-pointer items-center px-4 font-medium">Edit this picture</summary>
      <div className="space-y-4 px-4 pb-4">
        {code === null ? (
          <Field name="visual" label="Picture" value={visual} onChange={setVisual} />
        ) : (
          <label className="block">
            <span className="mb-1 block text-sm">Picture as JSON. Change “type” to use another kind of picture.</span>
            <textarea rows={12} spellCheck={false} value={code} onChange={(e) => setCode(e.target.value)} className="field font-mono text-sm" />
          </label>
        )}
        <p className="text-sm text-soft">Labels hold 24 characters. Saving makes a new version that needs both approvals.</p>
        {error && (
          <p role="alert" className="text-rose">
            {error}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          <button className="button-main" disabled={busy} onClick={save}>
            {busy ? "Saving…" : "Save picture"}
          </button>
          <button className="button-quiet" disabled={busy} onClick={toggleCode}>
            {code === null ? "Edit as JSON" : "Back to the form"}
          </button>
        </div>
      </div>
    </details>
  );
}
