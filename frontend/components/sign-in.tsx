"use client";

import { Check, Eye, EyeOff, Pause, Play } from "lucide-react";
import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { Mark } from "@/components/mark";
import { api, message, send } from "@/lib/api";

const PROMISES = ["Clear lessons of 1 to 5 minutes", "Captions, title and thumbnail included", "Runs on your own AI plans, with no fee per video"];

export function SignIn({ adminReady, onDone }: { adminReady: boolean; onDone: () => Promise<void> }) {
  const [withToken, setWithToken] = useState(!adminReady);
  return (
    <main className="grid min-h-dvh lg:grid-cols-[minmax(26rem,5fr)_7fr]">
      <div className="flex flex-col px-5 py-6 sm:px-10 lg:px-12 lg:py-9">
        <p className="flex items-center gap-2.5 text-lg font-semibold tracking-tight">
          <Mark />
          RenderMind AI
        </p>
        <div className="my-auto w-full max-w-md py-10">
          <h1 className="headline">Your next video is one paste away</h1>
          <p className="mt-4 text-lg leading-relaxed text-soft">Paste your lesson. RenderMind AI writes the script, checks the facts, records the voice and renders it in 4K.</p>
          <ul className="mt-6 hidden space-y-2 sm:block">
            {PROMISES.map((promise) => (
              <li key={promise} className="flex items-start gap-3">
                <Check aria-hidden className="mt-1 size-4 shrink-0 text-ember" strokeWidth={3} />
                {promise}
              </li>
            ))}
          </ul>
          <section aria-label="Sign in" className="mt-9">
            {withToken ? <TokenForm onDone={onDone} /> : <PasswordForm onDone={onDone} />}
            {adminReady ? (
              <button onClick={() => setWithToken(!withToken)} className="text-link mt-5 min-h-11 cursor-pointer text-soft hover:text-text">
                {withToken ? "Use my user name and password" : "Use the studio token instead"}
              </button>
            ) : (
              <p className="mt-6 text-soft">
                To sign in with a name and a password, run this once in the project folder and restart the studio:
                <code className="mt-3 block rounded-lg bg-panel px-3.5 py-2.5 font-sans break-words text-text">cd backend &amp;&amp; uv run python -m rendermind.admin</code>
              </p>
            )}
          </section>
        </div>
      </div>
      <Artwork />
    </main>
  );
}

function useSubmit(onDone: () => Promise<void>, body: (form: FormData) => Record<string, unknown>) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError("");
    try {
      await api("/session", send("POST", body(new FormData(form))));
      await onDone();
    } catch (e) {
      setError(message(e));
      setBusy(false);
      form.querySelector<HTMLInputElement>("input[type=password], input[name=password]")?.select();
    }
  }
  return { error, busy, submit };
}

function PasswordForm({ onDone }: { onDone: () => Promise<void> }) {
  const [shown, setShown] = useState(false);
  const { error, busy, submit } = useSubmit(onDone, (form) => ({
    username: form.get("username"),
    password: form.get("password"),
    remember: form.get("remember") === "on",
  }));
  return (
    <form onSubmit={submit} className="space-y-5">
      <label className="block">
        <span className="mb-1.5 block font-medium">User name</span>
        <input name="username" required autoFocus autoComplete="username" autoCapitalize="none" spellCheck={false} className="field" />
      </label>
      <div>
        <label htmlFor="password" className="mb-1.5 block font-medium">
          Password
        </label>
        <span className="relative block">
          <input id="password" name="password" type={shown ? "text" : "password"} required autoComplete="current-password" aria-describedby={error ? "sign-in-error" : undefined} aria-invalid={!!error} className="field pr-12" />
          <button type="button" onClick={() => setShown(!shown)} aria-pressed={shown} className="absolute inset-y-0 right-0 grid w-12 cursor-pointer place-items-center text-soft hover:text-text">
            {shown ? <EyeOff aria-hidden className="size-5" /> : <Eye aria-hidden className="size-5" />}
            <span className="sr-only">Show the password</span>
          </button>
        </span>
      </div>
      <Finish error={error} busy={busy} />
    </form>
  );
}

function TokenForm({ onDone }: { onDone: () => Promise<void> }) {
  const { error, busy, submit } = useSubmit(onDone, (form) => ({ token: String(form.get("token")).trim(), remember: form.get("remember") === "on" }));
  return (
    <form onSubmit={submit} className="space-y-5">
      <label className="block">
        <span className="mb-1.5 block font-medium">Studio token</span>
        <input name="token" type="password" required autoFocus autoComplete="off" aria-describedby={error ? "sign-in-error" : "token-help"} aria-invalid={!!error} className="field" />
        <span id="token-help" className="mt-2 block text-sm text-soft">
          The value of RENDERMIND_API_TOKEN in the .env file
        </span>
      </label>
      <Finish error={error} busy={busy} />
    </form>
  );
}

function Finish({ error, busy }: { error: string; busy: boolean }) {
  return (
    <>
      <label className="flex min-h-11 w-fit cursor-pointer items-center gap-3">
        <input type="checkbox" name="remember" className="size-5 accent-ember" />
        Keep me signed in for 30 days
      </label>
      {error && (
        <p id="sign-in-error" role="alert" className="text-rose">
          {error}
        </p>
      )}
      <button disabled={busy} className="button-main min-h-12 w-full text-[1.0625rem]">
        {busy ? "Opening your studio…" : "Open my studio"}
      </button>
    </>
  );
}

const COVER = "object-cover object-[50%_42%]";

/** A 3D loop rendered in Blender. The still picture is its first frame, so the film starts without a jump. */
function Artwork() {
  const film = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) void film.current?.play().catch(() => undefined);
  }, []);
  return (
    <div className="relative order-first h-[38dvh] overflow-hidden lg:order-none lg:h-auto">
      <Image src="/brand/sign-in.jpg" alt="Written pages wind around the RenderMind AI logo and turn into finished film frames" fill preload sizes="(min-width: 64rem) 58vw, 100vw" className={COVER} />
      <video ref={film} src="/brand/sign-in.mp4" muted loop playsInline preload="auto" aria-hidden tabIndex={-1} onPlaying={() => setPlaying(true)} onPause={() => setPlaying(false)} className={`absolute inset-0 size-full ${COVER}`} />
      <div aria-hidden className="absolute inset-0 bg-linear-to-t from-ink to-transparent to-30% lg:bg-linear-to-r lg:to-20%" />
      <button onClick={() => void (playing ? film.current?.pause() : film.current?.play())} className="absolute top-3 right-3 grid size-11 cursor-pointer place-items-center rounded-lg text-soft transition-colors hover:bg-raised hover:text-text lg:top-auto lg:right-6 lg:bottom-6">
        {playing ? <Pause aria-hidden className="size-4 fill-current" /> : <Play aria-hidden className="size-4 fill-current" />}
        <span className="sr-only">{playing ? "Stop the animation" : "Play the animation"}</span>
      </button>
    </div>
  );
}
