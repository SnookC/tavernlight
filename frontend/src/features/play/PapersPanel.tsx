import { ScrollText } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import { Written } from "../../components/Written";
import type { WrittenThing } from "../../lib/papers";

const RECENT = 3;

/** Every letter, sign and page that the hero has read, word for word, newest first. */
export function PapersPanel({ papers }: { papers: WrittenThing[] | undefined }) {
  const [all, setAll] = useState(false);
  if (!papers?.length) return null;
  const shown = all ? papers : papers.slice(0, RECENT);
  return (
    <section className="rail-panel">
      <PanelTitle id="papers" icon={<ScrollText size={16} aria-hidden="true" />}>Letters and writings</PanelTitle>
      <ul className="papers" aria-label="Letters and writings">
        {shown.map((one) => <li key={`${one.turn}-${one.raw.slice(0, 30)}`}>
          <strong>{one.title}</strong>
          {one.where && <small>{one.where}</small>}
          <Written paper={one} />
        </li>)}
      </ul>
      {!all && papers.length > RECENT && <button type="button" className="chronicle-more" onClick={() => setAll(true)}>Show all {papers.length}</button>}
    </section>
  );
}
