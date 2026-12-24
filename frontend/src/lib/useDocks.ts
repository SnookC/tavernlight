import { useCallback, useEffect, useState } from "react";

export type DockName = "party" | "journal";
const KEY = "tavernlight.docks";

function matches(query: string): boolean {
  return typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(query).matches;
}

/** Follows a media query. False where there's no such thing (tests, old browsers). */
export function useMedia(query: string): boolean {
  const [on, setOn] = useState(() => matches(query));
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(query);
    const follow = () => setOn(media.matches);
    follow();
    media.addEventListener("change", follow);
    return () => media.removeEventListener("change", follow);
  }, [query]);
  return on;
}

function stored(): DockName[] {
  try {
    const found: unknown = JSON.parse(window.localStorage.getItem(KEY) ?? "null");
    if (Array.isArray(found)) return found.filter((one): one is DockName => one === "party" || one === "journal");
  } catch { /* Use the usual ones. */ }
  return ["journal", "party"];
}

/** On a wide screen the Party and the Journal stay open beside the story: both if there's room, else
 *  the one asked for last. On anything smaller there are no docks and they open as drawers. */
export function useDocks() {
  const wide = useMedia("(min-width: 1760px) and (min-height: 640px)");
  const widest = useMedia("(min-width: 2150px) and (min-height: 640px)");
  const [wanted, setWanted] = useState<DockName[]>(stored);
  const keep = useCallback((next: DockName[]) => {
    setWanted(next);
    try { window.localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* It just won't be remembered. */ }
  }, []);
  const shown = !wide ? [] : widest ? wanted : wanted.slice(-1);
  return {
    /** Whether this screen has room for docks at all. */
    wide,
    party: shown.includes("party"),
    journal: shown.includes("journal"),
    open: (name: DockName) => keep([...wanted.filter((one) => one !== name), name]),
    close: (name: DockName) => keep(wanted.filter((one) => one !== name))
  };
}
