import { Lightbulb } from "lucide-react";
import { useState } from "react";

const SEEN = "tavernlight.fightTipsSeen";

/** A few plain words for someone's first fights; put away for good with one click. */
export function FightTips({ fightsWon, company = false }: { fightsWon: number; company?: boolean }) {
  const [hidden, setHidden] = useState(() => {
    try { return window.localStorage.getItem(SEEN) === "1"; } catch { return false; }
  });
  if (hidden || fightsWon >= 2) return null;
  const close = () => {
    try { window.localStorage.setItem(SEEN, "1"); } catch { /* private mode: just hide for now */ }
    setHidden(true);
  };
  return (
    <section className="fight-tips" aria-label="Fight tips">
      <Lightbulb size={16} aria-hidden="true" />
      <ul>
        <li>Pick an action below. Click a foe first to choose who it hits.</li>
        <li>Or write what you do under Try anything: a trick, a trap, an offer.</li>
        <li>Buttons marked as a bonus action leave you your main action too.</li>
        <li>Bows and spells are safest from the back lane; leaving the front draws a parting swing unless you Disengage.</li>
        {company && <li>Your companions act by themselves. Tick Play the whole party, at the end of this list, to take their turns too.</li>}
        <li>Number keys 1 to 9 press the action buttons. Things look grim? Attempt to Flee.</li>
      </ul>
      <button type="button" className="secondary" onClick={close}>Got it</button>
    </section>
  );
}
