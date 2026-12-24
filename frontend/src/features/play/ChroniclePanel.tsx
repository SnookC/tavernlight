import { BookOpen } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";

const RECENT = 5;

/** The chronicle: short summaries of older events, written while the table is quiet. */
export function ChroniclePanel({ entries }: { entries: string[] | undefined }) {
  const [all, setAll] = useState(false);
  if (!entries?.length) return null;
  const shown = all ? entries : entries.slice(-RECENT);
  return (
    <section className="rail-panel">
      <PanelTitle id="story" icon={<BookOpen size={16} aria-hidden="true" />}>Story so far</PanelTitle>
      <ol className="chronicle" aria-label="Story so far" start={entries.length - shown.length + 1}>
        {shown.map((entry, index) => <li key={index}>{entry}</li>)}
      </ol>
      {!all && entries.length > RECENT && (
        <button type="button" className="chronicle-more" onClick={() => setAll(true)}>
          Show all {entries.length} entries
        </button>
      )}
    </section>
  );
}
