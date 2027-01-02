import { BookOpen } from "lucide-react";
import { useState } from "react";
import { getJson } from "../../lib/api";
import type { PlayedEvening, RehearsalStory } from "../../types";

/** The stories that the bot has played, to read. The newest comes first. */
export function RehearsalShelf({ stories }: { stories: RehearsalStory[] }) {
  const [open, setOpen] = useState<PlayedEvening | null>(null);
  const [error, setError] = useState("");
  if (!stories.length) return null;
  const read = async (number: number) => {
    setError("");
    if (open?.number === number) { setOpen(null); return; }
    try { setOpen(await getJson<PlayedEvening>(`/rehearsal/evenings/${number}`)); } catch (problem) { setOpen(null); setError(problem instanceof Error ? problem.message : "That evening can't be read."); }
  };
  return <div className="rehearsal-shelf"><h4>Evenings that it played</h4>
    <p className="hint">Made-up heroes, played by the bot. The newest ones stay here to read.</p>
    {error && <p className="error" role="alert">{error}</p>}
    <ul>{stories.map((one) => <li key={one.number}>
      <button type="button" className="secondary" aria-expanded={open?.number === one.number} onClick={() => void read(one.number)}>
        <BookOpen size={15} aria-hidden="true" /><span><strong>{one.title}</strong> {one.hero}, played by {one.by}. {one.moves} {one.moves === 1 ? "move" : "moves"}.</span></button>
      {open?.number === one.number && <div className="rehearsal-story" role="region" aria-label={`The story: ${one.title}`} tabIndex={0}>
        {open.lines.map((line, index) => <div key={index} className={line.who}>{line.text.split(/\n+/).filter(Boolean).map((part, at) => <p key={at}>{part}</p>)}</div>)}
        {open.end && <p className="note">At the end: {open.end}</p>}</div>}
    </li>)}</ul></div>;
}
