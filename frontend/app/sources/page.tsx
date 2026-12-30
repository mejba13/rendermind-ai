"use client";

import { FileText, Search, Upload } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { DemoBadge, Loading, PageHead, Problem } from "@/components/ui";
import { day, size } from "@/lib/api";
import { useApi } from "@/lib/use-api";

interface SourceRow {
  id: string;
  project_id: string;
  project: string;
  demo: boolean;
  filename: string;
  revision: number;
  rights: string;
  sha256: string;
  created_at: string;
  terms: number;
  added: number;
  bytes: number | null;
}

interface SourceDetail {
  id: string;
  unchanged: boolean;
  chapters: { number: number; title: string; terms: { number: number; term: string; definition: string; line: number; origin: "source" | "supplementary" }[] }[];
}

const RIGHTS: Record<string, string> = { owned: "You own it", licensed: "Licensed", "public-domain": "Public domain" };

export default function Sources() {
  const { data, error } = useApi<SourceRow[]>("/sources");
  const [picked, setPicked] = useState<string | null>(null);
  const source = data?.find((s) => s.id === picked) ?? data?.[0];
  return (
    <div className="space-y-5">
      <PageHead
        title="Sources"
        actions={
          <Link href="/new" className="button-main gap-2">
            <Upload aria-hidden className="size-4" /> Upload a source
          </Link>
        }
      >
        Your lesson files, and every term that was read from them. Markdown and text files work today. PDF and Word do not yet.
      </PageHead>
      {error && <Problem>{error}</Problem>}
      {!data && !error && <Loading label="sources" />}
      {data?.length === 0 && <p className="panel p-8 text-soft">No source yet. Upload a lesson to start.</p>}
      {data && source && (
        <div className="grid items-start gap-5 lg:grid-cols-[20rem_minmax(0,1fr)]">
          <ul aria-label="Source files" className="space-y-2">
            {data.map((s) => (
              <li key={s.id}>
                <button aria-pressed={s.id === source.id} onClick={() => setPicked(s.id)} className="panel flex w-full cursor-pointer gap-3 p-4 text-left hover:bg-raised/70 aria-pressed:bg-raised">
                  <FileText aria-hidden className="mt-0.5 size-5 shrink-0 text-soft" />
                  <span className="min-w-0">
                    <span className="block font-medium break-words">{s.filename}</span>
                    <span className="block text-sm text-soft">
                      {s.project} {s.demo && <DemoBadge />}
                    </span>
                    <span className="block text-sm text-soft">
                      {s.terms} terms{s.bytes !== null && `, ${size(s.bytes)}`}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <Detail key={source.id} source={source} />
        </div>
      )}
    </div>
  );
}

function Detail({ source }: { source: SourceRow }) {
  const { data, error } = useApi<SourceDetail>(`/sources/${source.id}`);
  const [query, setQuery] = useState("");
  const words = query.trim().toLowerCase();
  const chapters = (data?.chapters ?? [])
    .map((c) => ({ ...c, terms: c.terms.filter((t) => `${t.term} ${t.definition}`.toLowerCase().includes(words)) }))
    .filter((c) => c.terms.length > 0);
  const facts: [string, string][] = [
    ["Project", source.project],
    ["Terms", `${source.terms} in ${data?.chapters.length ?? "…"} ${data?.chapters.length === 1 ? "chapter" : "chapters"}`],
    ["Evidence", source.added ? `${source.added} definitions were added to the source later, so check them` : "Every definition comes from the source"],
    ["Rights", RIGHTS[source.rights] ?? source.rights],
    ["Added", day(source.created_at)],
    ["File hash", source.sha256.slice(0, 16)],
  ];
  return (
    <section className="panel min-w-0 p-5 md:p-6">
      <h2 className="font-display text-2xl font-semibold break-words">{source.filename}</h2>
      <dl className="mt-4 grid grid-cols-[6rem_1fr] gap-x-4 gap-y-1">
        {facts.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-soft">{k}</dt>
            <dd className="break-words">{v}</dd>
          </div>
        ))}
      </dl>
      {data && !data.unchanged && <p className="mt-4 text-rose">The stored file changed after the upload. Production will refuse it.</p>}
      {error && (
        <div className="mt-4">
          <Problem>{error}</Problem>
        </div>
      )}
      {data && (
        <>
          <label className="relative mt-6 block max-w-sm">
            <span className="sr-only">Search terms</span>
            <Search aria-hidden className="absolute top-3.5 left-3 size-4 text-soft" />
            <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search terms and definitions" className="field pl-9" />
          </label>
          {chapters.length === 0 && <p className="mt-6 text-soft">No term matches.</p>}
          {chapters.map((c) => (
            <details key={c.number} open={!!words || c === chapters[0]} className="group mt-4 border-t border-line pt-4">
              <summary className="cursor-pointer text-lg font-semibold">
                {c.title || "Terms"} <span className="text-base font-normal text-soft">{c.terms.length} terms</span>
              </summary>
              <dl className="mt-3 space-y-4">
                {c.terms.map((t) => (
                  <div key={t.number} className="max-w-[75ch]">
                    <dt className="font-medium">{t.term}</dt>
                    <dd>
                      <p className="text-soft">{t.definition}</p>
                      <p className="mt-0.5 text-sm text-soft">
                        Line {t.line}
                        {t.origin === "supplementary" && <span className="text-amber">, added later</span>}
                      </p>
                    </dd>
                  </div>
                ))}
              </dl>
            </details>
          ))}
        </>
      )}
    </section>
  );
}
