import { useCallback, useEffect, useState } from "react";
import { errorMessage, getJson, patchJson, postJson } from "../lib/api";
import type { RehearsalView } from "../types";

const WATCHING = 5000;

/** The storyteller's practice: whether one is going on, and what has come of it. */
export function useRehearsal() {
  const [view, setView] = useState<RehearsalView | null>(null);
  const [error, setError] = useState("");
  const look = useCallback(async () => {
    try {
      const seen = await getJson<RehearsalView>("/rehearsal");
      setView((old) => old?.revealed ? { ...seen, revealed: old.revealed } : seen);  // still being read
    } catch (failure) { setError(errorMessage(failure)); }
  }, []);
  useEffect(() => { void look(); }, [look]);
  const running = view?.running ?? false;
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => void look(), WATCHING);
    return () => window.clearInterval(timer);
  }, [look, running]);
  const ask = useCallback(async (asked: Promise<RehearsalView>) => {
    setError("");
    try { setView(await asked); } catch (failure) { setError(errorMessage(failure)); }
  }, []);
  return {
    view, error,
    start: (minutes: number) => ask(postJson<RehearsalView>("/rehearsal/start", { minutes })),
    audition: (model: string) => ask(postJson<RehearsalView>("/rehearsal/audition", { model })),
    stop: () => ask(postJson<RehearsalView>("/rehearsal/stop")),
    judge: (number: number, better: "a" | "b" | "same") => ask(postJson<RehearsalView>(`/rehearsal/pairs/${number}`, { better })),
    setLesson: (number: number, on: boolean) => ask(patchJson<RehearsalView>(`/rehearsal/lessons/${number}`, { on })),
  };
}

export type RehearsalControls = ReturnType<typeof useRehearsal>;
