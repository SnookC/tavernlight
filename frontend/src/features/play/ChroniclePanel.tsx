import { BookOpen } from "lucide-react";

/** The chronicle: short summaries of older events, written while the table is quiet. */
export function ChroniclePanel({ entries }: { entries: string[] | undefined }) {
  if (!entries?.length) return null;
  return (
    <section className="rail-panel">
      <div className="rail-title">
        <BookOpen size={16} aria-hidden="true" />
        <span>Story so far</span>
      </div>
      <ol className="chronicle" aria-label="Story so far">
        {entries.map((entry, index) => <li key={index}>{entry}</li>)}
      </ol>
    </section>
  );
}
