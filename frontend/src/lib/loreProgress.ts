import type { LoreDocument } from "../types";

/** What to show while a book is being read into the lore library, or null when nothing is happening. */
export function loreProgress(document: LoreDocument): { label: string; percent: number } | null {
  const done = document.progress_done ?? null;
  const total = document.progress_total ?? null;
  if (document.status !== "indexing" || done === null || !total) return null;
  if (done >= total) return { label: "Making the pages searchable for the GM", percent: 100 };
  const kind = document.reading_scans ? "scanned pages" : "pages";
  return { label: `Reading ${kind} ${done} of ${total}`, percent: Math.floor((done / total) * 100) };
}
