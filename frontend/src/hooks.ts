import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Load data and refresh it every few seconds. `key` says what is loaded: when it changes, old data is dropped.
 * Pass everyMs = 0 to load once.
 */
export function useLoad<T>(load: () => Promise<T>, key: string, everyMs = 0) {
  const [state, setState] = useState<{ key: string; data?: T; error?: string }>({ key });
  const latest = useRef({ load, key });
  latest.current = { load, key };

  const reload = useCallback(async () => {
    const asked = latest.current.key;
    let next: { key: string; data?: T; error?: string };
    try {
      next = { key: asked, data: await latest.current.load() };
    } catch (error) {
      next = { key: asked, error: messageOf(error) };
    }
    // Ignore an answer that belongs to an older key. Keep showing old data when a refresh fails.
    if (asked === latest.current.key) {
      setState((old) => (next.error && old.key === asked ? { ...old, error: next.error } : next));
    }
  }, []);

  useEffect(() => {
    reload();
    if (!everyMs) return;
    const timer = setInterval(() => document.visibilityState === "visible" && reload(), everyMs);
    return () => clearInterval(timer);
  }, [key, everyMs, reload]);

  const current = state.key === key ? state : { key };
  return { data: current.data as T | undefined, error: current.error as string | undefined, reload };
}

/** Run something the user asked for, and remember if it is busy or failed. */
export function useTask() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function run(task: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setError(undefined);
    try {
      await task();
      return true;
    } catch (problem) {
      setError(messageOf(problem));
      return false;
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run };
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}
