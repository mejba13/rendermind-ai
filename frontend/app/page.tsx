"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { SignIn } from "@/components/sign-in";
import { api, ApiError, message, type ProjectSummary, STAGES } from "@/lib/api";

function Cover({ id }: { id: string }) {
  const [missing, setMissing] = useState(false);
  if (missing) return <span className="aspect-video w-full rounded-md bg-raised" />;
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={`/api/projects/${id}/scenes/title/still`} alt="" onError={() => setMissing(true)} className="aspect-video w-full rounded-md object-cover" />;
}

export default function Projects() {
  const router = useRouter();
  const [projects, setProjects] = useState<ProjectSummary[] | null>(null);
  const [signedOut, setSignedOut] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    () =>
      api<ProjectSummary[]>("/projects").then(
        (list) => {
          setProjects(list);
          setSignedOut(false);
        },
        (e: unknown) => (e instanceof ApiError && e.status === 401 ? setSignedOut(true) : setError(message(e))),
      ),
    [],
  );
  useEffect(() => void load(), [load]);

  async function create(form: FormData) {
    setBusy(true);
    setError("");
    try {
      const { id } = await api<{ id: string }>("/projects", { method: "POST", body: form });
      router.push(`/projects/${id}`);
    } catch (e) {
      setError(message(e));
      setBusy(false);
    }
  }

  if (signedOut) return <SignIn onDone={load} />;

  return (
    <main className="mx-auto grid max-w-6xl gap-12 px-4 py-8 md:px-8 lg:grid-cols-[1fr_22rem]">
      <section>
        <h1 className="font-display text-3xl font-semibold">Productions</h1>
        {projects === null && !error && (
          <div role="status" className="mt-6 h-32 rounded-lg bg-panel">
            <span className="sr-only">Loading productions</span>
          </div>
        )}
        {projects?.length === 0 && (
          <div className="mt-6 max-w-[60ch] space-y-3 text-soft">
            <p className="text-lg text-text">Turn a list of terms into a narrated 4K class.</p>
            <p>Add a lesson file. Agents plan a picture and an explanation for every term. You read and approve them, and then the video renders on this Mac.</p>
          </div>
        )}
        <ul className="mt-6 divide-y divide-line border-y border-line empty:hidden">
          {projects?.map((p) => (
            <li key={p.id}>
              <Link href={`/projects/${p.id}`} className="group grid grid-cols-[7rem_1fr] items-center gap-4 py-4 sm:grid-cols-[11rem_1fr] sm:gap-6">
                <Cover id={p.id} />
                <span className="min-w-0">
                  <span className="block text-xl font-semibold group-hover:text-violet">{p.title}</span>
                  <span className={`mt-1 block ${p.stage === "failed" ? "text-rose" : p.stage.startsWith("awaiting") ? "text-amber" : "text-soft"}`}>{STAGES[p.stage] ?? p.stage}</span>
                  <span className="mt-1 block text-sm text-soft">
                    For {p.audience}, added {new Date(p.created_at).toLocaleDateString([], { day: "numeric", month: "long", year: "numeric" })}
                  </span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section className="self-start rounded-lg bg-panel p-6">
        <h2 className="text-lg font-semibold">New production</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void create(new FormData(e.currentTarget));
          }}
          className="mt-4 space-y-4">
          <label className="block">
            <span className="mb-1 block">Title</span>
            <input name="title" required maxLength={80} className="field" />
          </label>
          <label className="block">
            <span className="mb-1 block">Who is it for?</span>
            <input name="audience" required maxLength={80} placeholder="Beginners" className="field" />
          </label>
          <label className="block">
            <span className="mb-1 block">Rights to the material</span>
            <select name="rights" className="field">
              <option value="owned">I own it</option>
              <option value="licensed">I have a licence</option>
              <option value="public-domain">Public domain</option>
            </select>
          </label>
          <label className="block">
            <span className="mb-1 block">Lesson file (.md or .txt)</span>
            <input name="file" type="file" accept=".md,.txt" required className="field file:mr-3 file:cursor-pointer file:rounded-sm file:border-0 file:bg-raised file:px-3 file:py-1 file:text-text" aria-describedby="format" />
          </label>
          <p id="format" className="text-sm text-soft">
            Write one term per line, like this:
            <code className="mt-1 block text-text">1. **Term** — definition</code>
          </p>
          {error && (
            <p role="alert" className="text-rose">
              {error}
            </p>
          )}
          <button disabled={busy} className="button-main w-full">
            {busy ? "Adding…" : "Add lesson"}
          </button>
        </form>
      </section>
    </main>
  );
}
