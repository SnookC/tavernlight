import type { LoreDocument } from "../types";

/** Status line for a lore book marked as an adventure, or null for ordinary books. */
export function adventureLabel(document: LoreDocument): string | null {
  switch (document.adventure_status) {
    case "waiting": return "Adventure: reading the book first";
    case "building": return `Preparing adventure: section ${document.adventure_done ?? 0} of ${document.adventure_total ?? 0}`;
    case "ready": return "Adventure guide ready";
    default: return null;
  }
}

export function adventureBooks(lore: LoreDocument[]): LoreDocument[] {
  return lore.filter((document) => Boolean(document.adventure_status));
}

export const bookName = (filename: string) => filename.replace(/\.pdf$/i, "");
