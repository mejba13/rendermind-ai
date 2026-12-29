"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { SignIn } from "@/components/sign-in";
import { api, ApiError, message, type ProjectSummary, STAGES } from "@/lib/api";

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
    <main className="mx-auto grid max-w-6xl gap-12 px-4 py-10 md:px-8 lg:grid-cols-[1fr_22rem]">
      <section>
        <h1 className="font-display text-4xl font-semibold">Productions</h1>
        {projects === null && !error && <p className="mt-6 text-soft">Loading productions…</p>}
        {projects?.length === 0 && (
          <p className="mt-6 text-soft">No productions yet. Add a lesson to start your first one.</p>
        )}
        <ul className="mt-6 divide-y divide-line border-y border-line">
          {projects?.map((p) => (
            <li key={p.id}>
              <Link href={`/projects/${p.id}`} className="flex flex-wrap items-baseline justify-between gap-2 py-5 hover:text-violet">
                <span className="text-xl font-medium">{p.title}</span>
                <span className={p.stage === "failed" ? "text-rose" : p.stage.startsWith("awaiting") ? "text-amber" : "text-soft"}>{STAGES[p.stage] ?? p.stage}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-lg bg-panel p-6">
        <h2 className="font-display text-xl font-semibold">New production</h2>
        <form action={create} className="mt-4 space-y-4">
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
            <input name="file" type="file" accept=".md,.txt" required className="field" aria-describedby="format" />
          </label>
          <p id="format" className="text-sm text-soft">
            One term per line, written like this: 1. **Term** — definition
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
