"use client";

import { Plus, Search } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { BrandedCover } from "@/components/branded-cover";
import { Collections } from "@/components/collections";
import { useStudio } from "@/components/shell";
import { DemoBadge, Loading, PageHead, Problem, Segmented, StageLabel } from "@/components/ui";
import { ago, type ProjectRow } from "@/lib/api";

const ACTIVE = ["planning", "storyboarding", "rendering", "assembling"];
const FILTERS = {
  all: { label: "All", keep: () => true },
  active: { label: "Active", keep: (p: ProjectRow) => ACTIVE.includes(p.stage) },
  waiting: { label: "Needs review", keep: (p: ProjectRow) => p.pending.length > 0 },
  finished: { label: "Approved", keep: (p: ProjectRow) => p.stage === "approved" },
  stopped: { label: "Stopped", keep: (p: ProjectRow) => p.stage === "failed" },
  cancelled: { label: "Cancelled", keep: (p: ProjectRow) => p.stage === "cancelled" },
};
type Filter = keyof typeof FILTERS;

const SORTS = {
  updated: { label: "Last updated", by: (a: ProjectRow, b: ProjectRow) => Date.parse(b.updated_at) - Date.parse(a.updated_at) },
  created: { label: "Newest", by: (a: ProjectRow, b: ProjectRow) => Date.parse(b.created_at) - Date.parse(a.created_at) },
  title: { label: "Title", by: (a: ProjectRow, b: ProjectRow) => a.title.localeCompare(b.title) },
};

export default function Projects() {
  const { projects, error } = useStudio();
  const router = useRouter();
  const asked = useSearchParams().get("show");
  const filter: Filter = asked && asked in FILTERS ? (asked as Filter) : "all";
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<keyof typeof SORTS>("created");
  const words = query.trim().toLowerCase();
  const shown = (projects ?? [])
    .filter(FILTERS[filter].keep)
    .filter((p) => !words || `${p.title} ${p.audience} ${p.source}`.toLowerCase().includes(words))
    .sort(SORTS[sort].by);

  return (
    <div className="space-y-5">
      <PageHead
        title="Projects"
        actions={
          <Link href="/new" className="button-main gap-2 md:hidden">
            <Plus aria-hidden className="size-5" /> New production
          </Link>
        }
      >
        Manage series, track renders and open individual productions.
      </PageHead>
      {error && <Problem>{error}</Problem>}
      <div className="flex flex-wrap items-center gap-3">
        <Segmented
          label="Show"
          value={filter}
          onChange={(v) => router.replace(v === "all" ? "/projects" : `/projects?show=${v}`, { scroll: false })}
          options={(Object.keys(FILTERS) as Filter[]).map((k) => ({ value: k, label: FILTERS[k].label, count: projects?.filter(FILTERS[k].keep).length }))}
        />
        <label className="relative min-w-40 flex-1 lg:ml-auto lg:max-w-60">
          <span className="sr-only">Search projects</span>
          <Search aria-hidden className="absolute top-3.5 left-3 size-4 text-soft" />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search projects" className="field pl-9" />
        </label>
        <label className="flex items-center gap-2">
          <span className="sr-only text-sm text-soft lg:not-sr-only">Sort by</span>
          <select value={sort} onChange={(e) => setSort(e.target.value as keyof typeof SORTS)} className="field w-auto">
            {Object.entries(SORTS).map(([k, s]) => (
              <option key={k} value={k}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      {projects === null && !error && <Loading label="projects" />}
      {projects?.length === 0 && (
        <div className="panel p-8">
          <p className="text-lg">No projects yet.</p>
          <p className="mt-1 text-soft">Add a lesson file to start your first production.</p>
        </div>
      )}
      {projects && projects.length > 0 && shown.length === 0 && <p className="py-8 text-soft">No project matches. Change the filter or the search.</p>}
      <Collections rows={shown}>{(items) => (
          <ul className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            {items.map((p) => (
              <li key={p.id} className="panel relative flex flex-col overflow-hidden transition-colors hover:bg-raised/70">
                <BrandedCover title={p.title} words={p.thumbnail} />
                <div className="flex flex-1 flex-col p-5">
                  <h2 className="card-title">
                    <Link href={`/projects/${p.id}`} className="after:absolute after:inset-0 after:rounded-[var(--radius-panel)]">
                      {p.title}
                    </Link>{" "}
                    {p.demo && <DemoBadge />}
                  </h2>
                  <p className="mt-1.5 text-[0.9375rem] text-soft">For {p.audience}</p>
                  <p className="mt-4">
                    <StageLabel stage={p.stage} paused={p.paused} />
                  </p>
                  {p.stage === "rendering" && <progress value={p.rendered} max={p.scenes || 1} aria-label="Scenes rendered" className="meter mt-2 h-1.5 w-full" />}
                  <p className="mt-auto flex flex-wrap justify-between gap-x-4 pt-4 text-sm font-medium text-soft">
                    <span>
                      {p.scenes ? `${p.scenes} scenes` : "Not planned yet"}
                      {p.has_video && ", 1 video"}
                    </span>
                    <span>{ago(p.updated_at)}</span>
                  </p>
                </div>
              </li>
            ))}
          </ul>
      )}</Collections>
    </div>
  );
}
