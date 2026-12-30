"use client";

import { useCallback, useEffect, useState } from "react";
import { api, message, send, type Session, SIGNED_OUT } from "@/lib/api";

/** Who is signed in. `session` is null until the studio has answered, so no screen flashes before the right one. */
export function useSession() {
  const [session, setSession] = useState<Session | null>(null);
  const [problem, setProblem] = useState("");

  const ask = useCallback(async () => {
    try {
      setSession(await api<Session>("/session"));
      setProblem("");
    } catch (e) {
      setProblem(message(e));
    }
  }, []);

  useEffect(() => {
    // The first question to the server. Its answer decides what is drawn.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void ask();
    window.addEventListener(SIGNED_OUT, ask);
    return () => window.removeEventListener(SIGNED_OUT, ask);
  }, [ask]);

  const signOut = useCallback(async () => {
    await api("/session", send("DELETE"));
    await ask();
  }, [ask]);

  return { session, problem, ask, signOut };
}
