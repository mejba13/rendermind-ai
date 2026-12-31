"use client";

import { Ban, Check } from "lucide-react";
import { SYSTEMS, useStudio } from "@/components/shell";
import { Loading, PageHead, Panel, Problem } from "@/components/ui";
import { size, type StudioSettings } from "@/lib/api";
import { useApi } from "@/lib/use-api";

const PROVIDERS: Record<string, { name: string; use: string }> = {
  claude_cli: { name: "Claude Code", use: "Plans scenes and writes explanations, on your subscription" },
  codex_cli: { name: "Codex", use: "Checks the facts, on your subscription" },
  kokoro_local: { name: "Kokoro", use: "Voice model on this Mac" },
  blender_local: { name: "Blender", use: "Renders on this Mac" },
  openai_api: { name: "OpenAI API", use: "Paid per call" },
  anthropic_api: { name: "Anthropic API", use: "Paid per call" },
  elevenlabs_api: { name: "ElevenLabs", use: "Optional paid voice, not enabled" },
  huggingface_api: { name: "Hugging Face", use: "Optional models, not enabled" },
};
const FOLDERS: Record<string, string> = { sources: "Lesson files", stills: "Storyboard pictures", scenes: "Finished scenes", exports: "Videos", models: "Voice model" };

export default function Settings() {
  const { data, error } = useApi<StudioSettings>("/settings");
  const { health } = useStudio();
  return (
    <div className="space-y-5">
      <PageHead title="Settings">
        View the active configuration. To make changes, edit <code className="text-text">.env</code> in the project folder and restart the studio.
      </PageHead>
      {error && <Problem>{error}</Problem>}
      {!data && !error && <Loading label="settings" />}
      {data && (
        <div className="grid items-start gap-5 lg:grid-cols-2">
          <Panel title="Provider policy" className="lg:col-span-2">
            <p className="max-w-[70ch] text-soft">The studio uses subscription and local providers. Paid API calls are blocked by the provider policy.</p>
            <ul className="mt-5 grid gap-x-10 sm:grid-cols-2">
              {data.providers.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-4 border-b border-line/60 py-3">
                  <span className="min-w-0">
                    <span className="block font-medium">{PROVIDERS[p.id]?.name ?? p.id}</span>
                    <span className="block text-sm text-soft">{PROVIDERS[p.id]?.use}</span>
                  </span>
                  <span className={`flex shrink-0 items-center gap-1.5 text-sm ${p.allowed ? "" : "text-soft"}`}>
                    {p.allowed ? <Check aria-hidden className="size-4 text-leaf" /> : <Ban aria-hidden className="size-4" />}
                    {p.allowed ? "Allowed" : "Blocked"}
                  </span>
                </li>
              ))}
            </ul>
          </Panel>
          <Panel title="Voice and host">
            <Facts
              rows={[
                ["Voice", data.voice.name, "RENDERMIND_VOICE"],
                ["Speed", `${data.voice.speed}×`, "RENDERMIND_VOICE_SPEED"],
                ["Class host", data.host.name || "No host", "RENDERMIND_HOST_NAME"],
                ["Host role", data.host.role || "Not set", "RENDERMIND_HOST_ROLE"],
              ]}
            />
            <p className="mt-4 text-sm text-soft">A new voice or host changes every scene, so finished scenes render again.</p>
          </Panel>
          <Panel title="Rendering">
            <Facts
              rows={[
                ["Size", `${data.render.width}×${data.render.height}`],
                ["Frame rate", `${data.render.fps} frames per second`],
                ["Quality", `${data.render.samples} samples`, "RENDERMIND_RENDER_SAMPLES"],
                ["Blender jobs at once", String(data.render.parallel), "RENDERMIND_RENDER_WORKERS"],
                ["Time limit for a scene", `${Math.round(data.render.timeout_s / 60)} minutes`, "RENDERMIND_RENDER_TIMEOUT_S"],
                ["Time limit for an agent", `${Math.round(data.agents.timeout_s / 60)} minutes`, "RENDERMIND_AGENT_TIMEOUT_S"],
              ]}
            />
          </Panel>
          <div className="space-y-5">
            <Panel title="Approvals">
              <Facts rows={[["Automatic approval", data.auto_approve ? "On" : "Off", "RENDERMIND_AUTO_APPROVE"]]} />
              <p className="mt-4 text-sm text-soft">When it is on, a plan or video with no blocking problem continues without you. Blocking problems still stop it. Nothing is published.</p>
            </Panel>
            <Panel title="Systems">
              {!health && <p className="text-soft">Checking…</p>}
              {health && (
                <ul className="space-y-3">
                  {SYSTEMS.map((s) => (
                    <li key={s.key} className="flex flex-wrap justify-between gap-x-4">
                      <span>{s.name}</span>
                      {health[s.key] ? (
                        <span className="rounded-full bg-leaf/10 px-2.5 py-0.5 text-sm text-leaf">Ready</span>
                      ) : (
                        <span className="text-rose">
                          Offline. Fix: <code>{s.fix}</code>
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
          <Panel title="Storage">
            <Facts
              rows={[
                ["Folder", data.storage.folder, "RENDERMIND_DATA_DIR"],
                ["Free space", size(data.storage.free_bytes)],
                ["Rendering stops below", `${data.storage.min_free_gb} GB free`, "RENDERMIND_MIN_FREE_GB"],
                ...Object.entries(data.storage.folders).map(([k, v]): Row => [FOLDERS[k] ?? k, v ? size(v) : "Empty"]),
              ]}
            />
          </Panel>
        </div>
      )}
    </div>
  );
}

type Row = [name: string, value: string, variable?: string];

function Facts({ rows }: { rows: Row[] }) {
  return (
    <dl className="divide-y divide-line/60">
      {rows.map(([k, v, variable]) => (
        <div key={k} className="flex flex-wrap items-baseline justify-between gap-x-6 py-2.5 first:pt-0">
          <dt>
            {k}
            {variable && <code className="mt-1 block text-xs break-all text-soft">{variable}</code>}
          </dt>
          <dd className="min-w-0 font-medium wrap-anywhere text-text">{v}</dd>
        </div>
      ))}
    </dl>
  );
}
