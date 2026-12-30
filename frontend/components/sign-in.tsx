"use client";

import { useState } from "react";
import { api, message, send } from "@/lib/api";

export function SignIn({ onDone }: { onDone: () => void }) {
  const [error, setError] = useState("");

  const [busy, setBusy] = useState(false);

  async function submit(form: FormData) {
    setBusy(true);
    setError("");
    try {
      await api("/session", send("POST", { token: String(form.get("token")).trim() }));
      onDone();
    } catch (e) {
      setError(message(e));
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-20">
      <h1 className="font-display text-2xl font-semibold">Open the studio</h1>
      <p className="mt-3 text-soft">
        Paste the value of <code className="text-text">RENDERMIND_API_TOKEN</code> from the <code className="text-text">.env</code>{" "}
        file in the project folder. This browser remembers it for 30 days.
      </p>
      <form action={submit} className="mt-6 space-y-3">
        <label className="block">
          <span className="mb-1 block">Studio token</span>
          <input name="token" type="password" required autoComplete="current-password" className="field" />
        </label>
        {error && (
          <p role="alert" className="text-rose">
            {error}
          </p>
        )}
        <button disabled={busy} className="button-main w-full">
          {busy ? "Opening…" : "Open studio"}
        </button>
      </form>
    </main>
  );
}
