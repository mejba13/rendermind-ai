"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { usePoster } from "@/components/branded-cover";
import { Cover } from "@/components/cover";
import { DecisionPanel } from "@/components/decision";
import { Filmstrip } from "@/components/filmstrip";
import { Revisions } from "@/components/revisions";
import { useStudio } from "@/components/shell";
import { DemoBadge, Loading, PageHead, Panel, Problem } from "@/components/ui";
import type { Gate, Project, ProjectRow } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import { useProject } from "@/lib/use-project";

interface Waiting extends ProjectRow {
  kind: Gate;
  warnings: number;
  blocking: number;
  changes_requested: boolean;
}

interface Approvals {
  waiting: Waiting[];
  history: { id: string; project_id: string; title: string; kind: Gate; decision: string; reviewer: string; note: string; at: string; digest: string; current: boolean }[];
}

const NAMES: Record<Gate, string> = { screenplay: "Screenplay", storyboard: "Storyboard", final: "Final video" };

export default function ApprovalCenter() {
  const { data, error, reload } = useApi<Approvals>("/approvals", 5000);
  const { reload: reloadList } = useStudio();
  const router = useRouter();
  const params = useSearchParams();
  const item = data?.waiting.find((w) => w.id === params.get("project") && w.kind === params.get("kind")) ?? data?.waiting[0];
  const { project, reload: reloadProject } = useProject(item?.id ?? null);

  return (
    <div className="space-y-5">
      <PageHead title="Approvals" actions={data && <span className="rounded-full border border-amber/25 bg-ink px-4 py-2 text-sm font-medium text-amber">{data.waiting.length} pending</span>}>Review each version before it moves forward. Changes need a new approval.</PageHead>
      {error && <Problem>{error}</Problem>}
      {!data && !error && <Loading label="approvals" />}
      {data?.waiting.length === 0 && (
        <div className="panel p-8">
          <p className="text-lg">Nothing is waiting for you.</p>
          <p className="mt-1 text-soft">New plans and finished videos appear here.</p>
        </div>
      )}
      {data && item && (
        <div className="grid items-start gap-5 lg:grid-cols-[20rem_minmax(0,1fr)]">
          <ul aria-label="Waiting for a decision" className="max-h-72 space-y-2 overflow-y-auto p-1 lg:sticky lg:top-5 lg:max-h-[85dvh]">
            {data.waiting.map((w) => (
              <li key={`${w.id}-${w.kind}`}>
                <button
                  aria-pressed={w === item}
                  onClick={() => router.replace(`/approvals?project=${w.id}&kind=${w.kind}`, { scroll: false })}
                  className="panel grid w-full cursor-pointer grid-cols-[5rem_minmax(0,1fr)] items-center gap-3 p-3 text-left hover:bg-raised/70 aria-pressed:bg-raised"
                >
                  <Cover project={w} scene={w.cover} version={w.digest} className="aspect-video w-full rounded-lg" />
                  <span className="min-w-0">
                    <span className="block font-medium">{NAMES[w.kind]}</span>
                    <span className="block text-sm text-soft">
                      {w.title} {w.demo && <DemoBadge />}
                    </span>
                    {w.changes_requested && <span className="block text-sm text-amber">You asked for changes</span>}
                    {w.blocking > 0 && <span className="block text-sm text-rose">{w.blocking} blocking</span>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {project ? (
            <Review
              key={`${item.id}-${item.kind}`}
              project={project}
              item={item}
              onDone={async () => {
                await Promise.all([reload(), reloadList(), reloadProject()]);
              }}
            />
          ) : (
            <Loading label="this version" className="h-96" />
          )}
        </div>
      )}
      {data && data.history.length > 0 && <History items={data.history} />}
    </div>
  );
}

function Review({ project, item, onDone }: { project: Project; item: Waiting; onDone: () => Promise<void> }) {
  const final = item.kind === "final";
  const made = project.export;
  const poster = usePoster(final && made ? project.title : undefined, project.storyboard?.content.package?.thumbnail);
  const file = made?.files.includes("preview-1080p.mp4") ? "preview-1080p.mp4" : "video.mp4";
  return (
    <div className="min-w-0 space-y-5">
      <section className="panel p-5 md:p-6">
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="title">
              {NAMES[item.kind]}, {project.title}
            </h2>
            <p className="mt-1 text-soft">
              {final && made
                ? `Made from version ${made.revision}, ${made.report.findings.length} findings in the quality check`
                : `Version ${item.revision}, ${item.scenes} scenes, ${item.warnings} warnings, ${item.blocking} blocking problems`}
            </p>
          </div>
          <Link href={`/projects/${project.id}?view=${final ? "video" : item.kind}`} className={final ? "button-quiet" : "button-main"}>
            {final ? "Open the full report" : item.kind === "screenplay" ? "Read the screenplay" : "Look at every picture"}
          </Link>
        </div>
        {final && made ? (
          <video controls preload="metadata" poster={poster} className="aspect-video w-full rounded-xl bg-ink" src={`/api/projects/${project.id}/files/${file}?v=${made.digest}`}>
            <track kind="captions" srcLang="en" label="English" src={`/api/projects/${project.id}/files/captions.vtt?v=${made.digest}`} />
          </video>
        ) : (
          <Filmstrip project={project} frames={8} />
        )}
      </section>
      <DecisionPanel project={project} gate={item.kind} blocking={item.blocking} onDone={onDone} />
      {!final && (item.revision ?? 0) > 1 && (
        <section>
          <h2 className="mb-3 section-title">Compare versions</h2>
          <Revisions projectId={project.id} version={item.digest} />
        </section>
      )}
    </div>
  );
}

function History({ items }: { items: Approvals["history"] }) {
  return (
    <Panel title="Past decisions">
      <ul className="divide-y divide-line/60">
        {items.map((h) => (
          <li key={h.id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3">
            <div className="min-w-0">
              <p>
                <span className={h.decision === "approved" ? "font-medium" : "font-medium text-amber"}>
                  {NAMES[h.kind]} {h.decision === "approved" ? "approved" : "sent back"}
                </span>{" "}
                <Link href={`/projects/${h.project_id}`} className="text-soft hover:underline hover:underline-offset-4">
                  {h.title}
                </Link>
              </p>
              {h.note && <p className="break-words text-soft">“{h.note}”</p>}
            </div>
            <p className="text-sm text-soft">
              {h.reviewer}, {new Date(h.at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}, hash {h.digest.slice(0, 8)}
              {!h.current && ", no longer counts"}
            </p>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
