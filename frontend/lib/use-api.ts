"use client";

import { useCallback, useEffect, useState } from "react";
import { api, message } from "@/lib/api";

/** Reads a path, and reads it again every `every` milliseconds while the tab is visible. */
export function useApi<T>(path: string | null, every?: number) {
  const [state, setState] = useState<{ path: string | null; data: T | null; error: string }>({ path: null, data: null, error: "" });

  const reload = useCallback(async () => {
    if (!path) return;
    try {
      const data = await api<T>(path);
      // Most polls bring the same answer. Keeping the old object then saves drawing the page again.
      setState((old) => (old.path === path && !old.error && JSON.stringify(old.data) === JSON.stringify(data) ? old : { path, data, error: "" }));
    } catch (e) {
      // Old data stays on screen, next to the error, so one missed poll does not empty the page.
      setState((old) => ({ path, data: old.path === path ? old.data : null, error: message(e) }));
    }
  }, [path]);

  useEffect(() => {
    void reload();
    if (!every) return;
    const tick = () => {
      if (!document.hidden) void reload();
    };
    const timer = setInterval(tick, every);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [reload, every]);

  const fresh = state.path === path;
  return { data: fresh ? state.data : null, error: fresh ? state.error : "", reload };
}
