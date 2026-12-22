import { useState } from "react";
import type { StoryHit } from "../../types";

const WHO: Record<string, string> = { DM: "GM", Player: "You", Roll: "Roll" };

/** Find an old moment in a long story: a name, a clue, a promise. */
export function StorySearch({ onSearch }: { onSearch?: (query: string) => Promise<StoryHit[]> }) {
  const [query, setQuery] = useState("");
  const [searched, setSearched] = useState<string | null>(null);
  const [hits, setHits] = useState<StoryHit[]>([]);
  const [busy, setBusy] = useState(false);
  if (!onSearch) return null;
  const search = onSearch;
  async function run() {
    const text = query.trim();
    if (text.length < 2 || busy) return;
    setBusy(true);
    try {
      setHits(await search(text));
      setSearched(text);
    } catch {
      setHits([]);
      setSearched(null);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="rail-panel story-search">
      <form role="search" onSubmit={(event) => { event.preventDefault(); void run(); }}>
        <label>
          <span>Search the story</span>
          <input type="search" aria-label="Search the story" value={query} maxLength={200}
            placeholder="A name, a place, a clue…" onChange={(event) => setQuery(event.target.value)} />
        </label>
        <button type="submit" disabled={busy || query.trim().length < 2}>{busy ? "Searching…" : "Search"}</button>
      </form>
      {searched !== null && hits.length === 0 && <p className="muted">Nothing in the story matches “{searched}”.</p>}
      {hits.length > 0 && (
        <ol className="story-hits">
          {hits.map((hit) => (
            <li key={hit.turn_id}>
              <small>{WHO[hit.speaker] ?? hit.speaker} · turn {hit.turn_number}</small>
              <p>{hit.snippet}</p>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
