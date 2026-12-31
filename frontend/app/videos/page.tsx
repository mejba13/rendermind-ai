"use client";

import { Grid2x2, List, Search } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Collections } from "@/components/collections";
import { DemoBadge, Loading, PageHead, Problem, Segmented } from "@/components/ui";
import { YouTubeStatus } from "@/components/youtube";
import { quality, shape, Thumb, VideoActions, VideoCard, VideoDialog, VideoStatusLabel } from "@/components/video-card";
import { clock, day, type VideoRow } from "@/lib/api";
import { useApi } from "@/lib/use-api";

const FILTERS = {
  all: { label: "All videos", keep: () => true },
  progress: { label: "In progress", keep: (v: VideoRow) => v.status === "in_progress" },
  completed: { label: "Completed", keep: (v: VideoRow) => v.file !== null },
  approved: { label: "Approved", keep: (v: VideoRow) => v.status === "approved" },
  upload: { label: "To upload", keep: (v: VideoRow) => v.status === "approved" && (!v.youtube || v.youtube.outdated) },
  youtube: { label: "On YouTube", keep: (v: VideoRow) => Boolean(v.youtube) },
  failed: { label: "Failed", keep: (v: VideoRow) => v.status === "failed" || v.status === "stopped" },
};
type Filter = keyof typeof FILTERS;

const SORTS = {
  newest: { label: "Newest", by: (a: VideoRow, b: VideoRow) => Date.parse(b.file?.made_at ?? b.created_at) - Date.parse(a.file?.made_at ?? a.created_at) },
  title: { label: "Title", by: (a: VideoRow, b: VideoRow) => a.title.localeCompare(b.title) },
  longest: { label: "Longest", by: (a: VideoRow, b: VideoRow) => (b.file?.seconds ?? -1) - (a.file?.seconds ?? -1) },
};

export default function Videos() {
  const { data, error, reload } = useApi<VideoRow[]>("/videos", 5000);
  const router = useRouter();
  const asked = useSearchParams().get("show");
  const filter: Filter = asked && asked in FILTERS ? (asked as Filter) : "all";
  const [layout, setLayout] = useState<"grid" | "list">("grid");
  const [sort, setSort] = useState<keyof typeof SORTS>("newest");
  const [query, setQuery] = useState("");
  const [playing, setPlaying] = useState<VideoRow | null>(null);
  const shown = (data ?? [])
    .filter(FILTERS[filter].keep)
    .filter((v) => v.title.toLowerCase().includes(query.trim().toLowerCase()))
    .sort(SORTS[sort].by);

  return (
    <div className="space-y-5">
      <PageHead title="Videos">Track work in progress, review exports and play completed videos.</PageHead>
      {error && <Problem>{error}</Problem>}
      <div className="flex flex-wrap items-center gap-3">
        <Segmented
          label="Show"
          value={filter}
          onChange={(v) => router.replace(v === "all" ? "/videos" : `/videos?show=${v}`, { scroll: false })}
          options={(Object.keys(FILTERS) as Filter[]).map((k) => ({ value: k, label: FILTERS[k].label, count: data?.filter(FILTERS[k].keep).length }))}
        />
        <label className="relative min-w-44 flex-1 lg:ml-auto lg:max-w-60">
          <span className="sr-only">Search videos</span>
          <Search aria-hidden className="absolute top-3.5 left-3 size-4 text-soft" />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search videos" className="field pl-9" />
        </label>
        <label>
          <span className="sr-only">Sort by</span>
          <select value={sort} onChange={(e) => setSort(e.target.value as keyof typeof SORTS)} className="field w-auto">
            {Object.entries(SORTS).map(([k, s]) => (
              <option key={k} value={k}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
        <Segmented
          label="Layout"
          value={layout}
          onChange={setLayout}
          options={[
            { value: "grid", label: <Icon of={Grid2x2} name="Grid" /> },
            { value: "list", label: <Icon of={List} name="List" /> },
          ]}
        />
      </div>

      {!data && !error && <Loading label="videos" />}
      {data?.length === 0 && <p className="panel p-8 text-soft">No videos yet. A production shows here as soon as it starts.</p>}
      {data && data.length > 0 && shown.length === 0 && <p className="py-8 text-soft">No video matches. Change the filter or the search.</p>}

      <Collections rows={shown}>{(items) => layout === "grid" ? (
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            {items.map((v) => (
              <VideoCard key={v.id} video={v} onPlay={setPlaying} onChanged={reload} />
            ))}
          </div>
        ) : (
          <Rows videos={items} onPlay={setPlaying} onChanged={reload} />
      )}</Collections>
      <VideoDialog video={playing} onClose={() => setPlaying(null)} />
    </div>
  );
}

function Icon({ of: Symbol, name }: { of: typeof List; name: string }) {
  return (
    <>
      <Symbol aria-hidden className="size-4" />
      <span className="sr-only">{name}</span>
    </>
  );
}

function Rows({ videos, onPlay, onChanged }: { videos: VideoRow[]; onPlay: (v: VideoRow) => void; onChanged: () => Promise<void> }) {
  return (
    <div className="panel relative overflow-x-auto">
      <table className="w-full min-w-[64rem] text-left">
        <thead className="text-sm text-soft">
          <tr className="border-b border-line">
            {["Video", "Status", "Format", "Length", "Made", "YouTube", "Actions"].map((h) => (
              <th key={h} className="px-5 py-3 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {videos.map((v) => (
            <tr key={v.id} className="border-b border-line/60 last:border-0">
              <th scope="row" className="px-5 py-3 font-medium">
                <span className="grid grid-cols-[7rem_1fr] items-center gap-4">
                  <span className="overflow-hidden rounded-lg">
                    <Thumb video={v} onPlay={onPlay} small />
                  </span>
                  <span>
                    <Link href={`/projects/${v.id}`} className="hover:underline hover:underline-offset-4">
                      {v.title}
                    </Link>{" "}
                    {v.demo && <DemoBadge />}
                  </span>
                </span>
              </th>
              <td className="px-5 py-3 text-sm whitespace-nowrap">
                <VideoStatusLabel video={v} />
              </td>
              <td className="px-5 py-3 text-sm whitespace-nowrap text-soft">
                {shape(v)}, {quality(v)}
              </td>
              <td className="px-5 py-3 text-sm text-soft tabular-nums">{v.file?.seconds != null ? clock(v.file.seconds) : "No file yet"}</td>
              <td className="px-5 py-3 text-sm whitespace-nowrap text-soft">{v.file ? day(v.file.made_at) : "No file yet"}</td>
              <td className="px-5 py-3 text-sm whitespace-nowrap">{v.file ? <YouTubeStatus video={v} onChanged={onChanged} /> : <span className="text-soft">No file yet</span>}</td>
              <td className="px-5 py-3 text-sm whitespace-nowrap">
                <VideoActions video={v} onChanged={onChanged} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
