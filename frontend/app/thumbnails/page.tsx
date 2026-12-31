"use client";

import { Check, Download, Play, X } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useRef, useState } from "react";
import { BrandedCover, type Person } from "@/components/branded-cover";
import { Cover } from "@/components/cover";
import { useStudio } from "@/components/shell";
import { Loading, PageHead, Problem, Segmented } from "@/components/ui";
import { api, chaptersOf, editable, message, type Scene, send, stillUrl } from "@/lib/api";
import { featured, useProject } from "@/lib/use-project";

export default function Thumbnails() {
  const { projects, error: listError, reload: reloadList } = useStudio();
  const router = useRouter();
  const planned = projects?.filter((p) => p.scenes > 0);
  const id = useSearchParams().get("project") ?? (planned && featured(planned)?.id) ?? null;
  const { project, error, reload } = useProject(id);
  const [chosen, setChosen] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState("");
  const scenes = project?.storyboard?.content.scenes ?? [];
  const primary = scenes.find((s) => s.id === project?.cover) ?? scenes[0];
  const shown = scenes.find((s) => s.id === chosen) ?? primary;

  async function save(scene: Scene) {
    setSaving(true);
    setProblem("");
    try {
      await api(`/projects/${id}/cover`, send("PUT", { scene_id: scene.id }));
      await Promise.all([reload(), reloadList()]);
    } catch (e) {
      setProblem(message(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-5">
      <PageHead
        title="Thumbnails"
        actions={
          planned &&
          planned.length > 0 && (
            <label>
              <span className="sr-only">Production</span>
              <select
                value={id ?? ""}
                onChange={(e) => {
                  setChosen(null);
                  router.replace(`/thumbnails?project=${e.target.value}`, { scroll: false });
                }}
                className="field max-w-80"
              >
                {planned.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                    {p.demo ? " (demo)" : ""}
                  </option>
                ))}
              </select>
            </label>
          )
        }
      >
        Download a branded cover or choose a storyboard frame for the dashboard.
      </PageHead>
      {(error || listError || problem) && <Problem>{problem || error || listError}</Problem>}
      {planned?.length === 0 && <p className="panel p-8 text-soft">No pictures yet. They appear after a production plans its storyboard.</p>}
      {!project && planned?.length !== 0 && !error && !listError && <Loading label="pictures" className="h-96" />}
      {project && !shown && <p className="panel p-8 text-soft">This production has no storyboard yet.</p>}
      {project && <ThumbnailPreview key={project.id} title={project.title} words={project.storyboard?.content.package?.thumbnail} />}
      {project && shown && (
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(19rem,34%)]">
          <section className="panel p-4 md:p-5 xl:sticky xl:top-4">
            <Cover project={project} scene={shown.id} version={project.storyboard!.digest} className="aspect-video w-full rounded-xl" />
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="section-title">{shown.title}</h2>
                <p className="text-sm text-soft">{shown.id === primary?.id ? `Dashboard frame for ${project.title}` : "Not selected"}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <a href={stillUrl(project, shown.id, project.storyboard!.digest)} download={`${project.title} ${shown.id}.jpg`} className="button-quiet gap-2">
                  <Download aria-hidden className="size-4" /> Download
                </a>
                {editable(project) && (
                  <Link href={`/projects/${project.id}?view=storyboard&scene=${shown.id}`} className="button-quiet">
                    Edit the picture
                  </Link>
                )}
                <button disabled={saving || shown.id === primary?.id} onClick={() => save(shown)} className="button-main">
                  {saving ? "Saving…" : "Use on dashboard"}
                </button>
              </div>
            </div>
          </section>
          <section aria-label="Frames" className="panel max-h-[calc(100dvh-10rem)] space-y-5 relative overflow-y-auto p-4">
            <h2 className="section-title">Storyboard frames <span className="ml-1 text-sm text-soft">{scenes.length}</span></h2>
            {chaptersOf(scenes).map((chapter) => (
              <div key={chapter[0].id}>
                <h3 className="mb-2 text-sm text-soft">{chapter[0].title}</h3>
                <ul className="grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-2">
                  {chapter.map((s) => (
                    <li key={s.id}>
                      <button aria-pressed={s.id === shown.id} onClick={() => setChosen(s.id)} className="group relative block w-full cursor-pointer overflow-hidden rounded-lg ring-text ring-offset-2 ring-offset-panel aria-pressed:ring-2">
                        <Cover project={project} scene={s.id} version={project.storyboard!.digest} className="aspect-video w-full" />
                        <span className="sr-only">{s.title}</span>
                        {s.id === primary?.id && (
                          <span className="absolute top-1.5 left-1.5 flex items-center gap-1 rounded-md bg-text px-1.5 py-0.5 text-xs font-semibold text-ink">
                            <Check aria-hidden className="size-3" /> In use
                          </span>
                        )}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </section>
        </div>
      )}
    </div>
  );
}

function ThumbnailPreview({ title, words }: { title: string; words?: string }) {
  const [person, setPerson] = useState<Person>("host");
  const [url, setUrl] = useState("");
  const [error, setError] = useState<unknown>(null);
  return (
    <section className="panel grid items-center gap-5 p-5 md:grid-cols-2">
      <div className="overflow-hidden rounded-xl">
        <BrandedCover title={title} words={words} person={person} onExport={setUrl} onError={setError} />
      </div>
      <div>
        <h2 className="section-title">{title}</h2>
        <p className="mt-1 mb-4 text-sm text-soft">1920 × 1080 JPEG. The 3D host matches the video. YouTube can test both pictures and keep the better one.</p>
        <div className="mb-4">
          <Segmented
            label="Person on the thumbnail"
            value={person}
            onChange={(next) => {
              if (next === person) return; // nothing is drawn again, so the finished picture stays
              setUrl("");
              setPerson(next);
            }}
            options={[
              { value: "host", label: "3D host" },
              { value: "photo", label: "My photo" },
            ]}
          />
        </div>
        <div className="flex flex-wrap gap-3">
          <AvatarPreview />
          {error ? <Problem>{message(error)}</Problem> : url ? (
            <a className="button-quiet gap-2" href={url} download={`${title}${person === "photo" ? ", photo" : ""}.jpg`}>
              <Download aria-hidden className="size-4" /> Download thumbnail
            </a>
          ) : <Loading label="thumbnail" />}
        </div>
      </div>
    </section>
  );
}

function AvatarPreview() {
  const dialog = useRef<HTMLDialogElement>(null);
  const [playing, setPlaying] = useState(false);
  const [failed, setFailed] = useState(false);

  function open() {
    setFailed(false);
    setPlaying(true);
    dialog.current?.showModal();
  }

  return (
    <>
      <button className="button-main gap-2" onClick={open} aria-haspopup="dialog">
        <Play aria-hidden className="size-4 fill-current" /> Watch sample video
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="avatar-heading"
        onClose={() => setPlaying(false)}
        onClick={event => { if (event.target === dialog.current) dialog.current.close(); }}
        className="panel m-auto w-[min(72rem,calc(100vw-2rem))] max-w-none overflow-y-auto text-text backdrop:bg-black/80"
      >
        <div className="flex items-center justify-between gap-3 px-5 py-3">
          <h2 id="avatar-heading" className="section-title">Sample video</h2>
          <button className="button-quiet" aria-label="Close preview" onClick={() => dialog.current?.close()}>
            <X aria-hidden className="size-5" />
          </button>
        </div>
        {playing && !failed && (
          <video controls autoPlay playsInline onError={() => setFailed(true)}
            className="aspect-video max-h-[68dvh] w-full bg-black" src="/presenter/intro.mp4?v=type">
            <track kind="captions" srcLang="en" label="English" src="/presenter/intro.vtt?v=type" />
          </video>
        )}
        {failed && <Problem>Could not load the sample. Close the preview and try again.</Problem>}
        <div className="flex flex-wrap items-center justify-between gap-4 p-5">
          <div>
            <p className="section-title">Engr Mejba Ahmed</p>
            <p className="text-soft">AI Engineer &amp; Software Engineer</p>
          </div>
          <div className="space-y-2">
            <p className="text-sm text-soft">Download transparent avatar · 2048 × 2560 PNG</p>
            <div className="flex flex-wrap gap-2">
              <a className="button-main gap-2" href="/presenter/mejba-illustrated.png?v=hoodie" download>
                <Download aria-hidden className="size-4" /> Avatar only
              </a>
              <a className="button-quiet gap-2" href="/presenter/mejba-badge.png?v=hoodie" download>
                <Download aria-hidden className="size-4" /> With badge
              </a>
            </div>
          </div>
        </div>
      </dialog>
    </>
  );
}
