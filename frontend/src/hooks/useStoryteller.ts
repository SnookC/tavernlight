import { useCallback, useEffect, useRef, useState } from "react";
import { errorMessage, getJson, postJson } from "../lib/api";
import type { StorytellerView } from "../types";

const WATCHING = 1200;
const WAKING = 3000;

/** The game's own AI: whether there is one, which one suits, and how far along it is. */
export function useStoryteller(unwell: boolean, onArrived: (note: string) => void) {
  const [view, setView] = useState<StorytellerView | null>(null);
  const [error, setError] = useState("");
  const before = useRef<StorytellerView["state"] | null>(null);
  const arrived = useRef(onArrived);
  arrived.current = onArrived;

  const take = useCallback((next: StorytellerView) => {
    if (before.current === "coming" && next.state === "ready") arrived.current(next.note);
    before.current = next.state;
    setView(next);
  }, []);
  const look = useCallback(async () => {
    try { take(await getJson<StorytellerView>("/storyteller")); } catch { /* the next look may find it */ }
  }, [take]);

  useEffect(() => { void look(); }, [look, unwell]);
  useEffect(() => {
    const often = view?.state === "coming" ? WATCHING : view?.state === "asleep" ? WAKING : 0;
    if (!often) return;
    const timer = window.setInterval(() => void look(), often);
    return () => window.clearInterval(timer);
  }, [look, view?.state]);

  const ask = useCallback(async (path: string, body?: unknown) => {
    setError("");
    try { take(await postJson<StorytellerView>(path, body)); } catch (failure) { setError(errorMessage(failure)); }
  }, [take]);
  const bring = useCallback((choice: string, ownEngine = false) => ask("/storyteller/bring", ownEngine ? { choice, own_engine: true } : { choice }), [ask]);
  const goBack = useCallback(() => ask("/storyteller/back"), [ask]);
  const halt = useCallback(() => ask("/storyteller/halt"), [ask]);
  return { view, error, bring, goBack, halt, look };
}

export type StorytellerControls = ReturnType<typeof useStoryteller>;
