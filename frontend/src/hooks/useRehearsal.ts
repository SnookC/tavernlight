import { useCallback, useEffect, useState } from "react";
import { errorMessage, getJson, patchJson, postJson } from "../lib/api";
import type { RehearsalView } from "../types";

const WATCHING = 5000;

/** The storyteller's practice: whether one is going on, and what has come of it. */
export function useRehearsal() {
  const [view, setView] = useState<RehearsalView | null>(null);
  const [error, setError] = useState("");
  const look = useCallback(async () => {
    try { setView(await getJson<RehearsalView>("/rehearsal")); } catch (failure) { setError(errorMessage(failure)); }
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
    stop: () => ask(postJson<RehearsalView>("/rehearsal/stop")),
    setLesson: (number: number, on: boolean) => ask(patchJson<RehearsalView>(`/rehearsal/lessons/${number}`, { on })),
  };
}

export type RehearsalControls = ReturnType<typeof useRehearsal>;
