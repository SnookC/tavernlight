import { Moon } from "lucide-react";
import { Dialog } from "../../components/Dialog";

export type NightTally = {
  moves: number; fights_won: number; fights_other: number; loot: string[];
  quests_done: string[]; quests_new: string[]; deeds: string[]; levels: string[]; backup: string;
};

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

function Section({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return <section className="night-section"><h3>{title}</h3><ul>{items.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}</ul></section>;
}

/** What happened tonight, shown when the player calls it a night. */
export function NightDialog({ tally, onClose }: { tally: NightTally; onClose: () => void }) {
  const quiet = tally.moves === 0 && tally.fights_won + tally.fights_other === 0;
  return (
    <Dialog titleId="night-title" onClose={onClose} className="confirm-dialog night-dialog">
      <div className="modal-head"><div><span className="eyebrow"><Moon size={13} aria-hidden="true" /> Session over</span>
        <h2 id="night-title">Tonight at the table</h2></div></div>
      {quiet ? <p className="dialog-copy">A quiet night: nothing much happened.</p> : <>
        <p className="dialog-copy night-counts">{[
          plural(tally.moves, "move", "moves"),
          plural(tally.fights_won, "fight won", "fights won"),
          ...(tally.fights_other ? [plural(tally.fights_other, "other fight", "other fights")] : [])
        ].join(" · ")}</p>
        <Section title="Levels" items={tally.levels} />
        <Section title="Quests finished" items={tally.quests_done} />
        <Section title="New quests" items={tally.quests_new} />
        <Section title="Deeds" items={tally.deeds} />
        {tally.loot.length > 0 && <section className="night-section"><h3>Found</h3><p>{tally.loot.join(", ")}</p></section>}
      </>}
      {tally.backup && <p className="dialog-copy">Backed up as {tally.backup}.</p>}
      {tally.moves >= 3 && <p className="dialog-copy">Next time you open this campaign, the GM will open with a recap of tonight.</p>}
      <div className="modal-actions"><button type="button" className="primary inline-primary" onClick={onClose}>Good night</button></div>
    </Dialog>
  );
}
