import { Dices, MoonStar, PartyPopper, Swords } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { BonesTable, Evening, FeastView } from "../../types";
import { BonesDialog, type BonesMove } from "./BonesDialog";
import { FeastDialog } from "./FeastDialog";
import { PitDialog } from "./PitDialog";

export type EveningHandlers = {
  bones: (move: BonesMove) => Promise<BonesTable>;
  fight: (bet: number) => Promise<string>;
  contest: (contest: number, how: "steady" | "all_out") => Promise<FeastView>;
  wait: () => Promise<string>;
  done: () => Promise<void>;
};
type Open = "" | "bones" | "pit" | "feast";

function Pastime({ open, evening, handlers, onClose }: { open: Open; evening: Evening; handlers: EveningHandlers; onClose: () => void }) {
  const close = () => { onClose(); void handlers.done(); };
  if (open === "bones") return <BonesDialog start={evening.bones} onAct={handlers.bones} onClose={close} />;
  if (open === "pit") return <PitDialog pit={evening.pit} onFight={async (bet) => { await handlers.fight(bet); onClose(); }} onClose={onClose} />;
  if (open === "feast") return <FeastDialog start={evening.feast} onGo={handlers.contest} onClose={close} />;
  return null;
}

/** What there is to do in town: today's feast, the dice table and the fighting pit. */
export function EveningPanel({ evening, handlers, disabled = false, onOpened }: {
  evening: Evening; handlers: EveningHandlers; disabled?: boolean; onOpened?: () => void;
}) {
  const [open, setOpen] = useState<Open>("");
  const [error, setError] = useState("");
  if (!evening.here) return null;
  const { feast, bones, pit } = evening;
  const show = (what: Open) => { setOpen(what); onOpened?.(); };
  const wait = async () => {
    setError("");
    try { await handlers.wait(); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
  };
  const days = feast.next.days;
  return (
    <section className="rail-panel evening-panel">
      <PanelTitle id="evening" icon={<MoonStar size={16} aria-hidden="true" />}>An evening in town</PanelTitle>
      <ul className="job-list">
        <li className={feast.today ? "taken" : ""}><strong><PartyPopper size={14} aria-hidden="true" /> {feast.today ? `Today is ${feast.today.name}` : "Feasts"}</strong>
          <p>{feast.today ? `${feast.today.kept}. ${feast.today.gift}` : `${feast.next.name} ${days === 1 ? "is tomorrow" : `in ${days} days`}.`}</p>
          {feast.today && <span className="job-actions"><button type="button" className="secondary" disabled={disabled} onClick={() => show("feast")}>{feast.contest?.place ? "How it went" : feast.contest ? "On with the contest" : "See the contests"}</button></span>}</li>
        <li><strong><Dices size={14} aria-hidden="true" /> The dice table</strong>
          <p>{bones.open ? "Bones, for real money. Read them, bluff them, or cheat if you must." : bones.why}</p>
          {bones.open && <span className="job-actions"><button type="button" className="secondary" disabled={disabled} aria-label="Sit down at the dice table" onClick={() => show("bones")}>Sit down</button></span>}</li>
        <li><strong><Swords size={14} aria-hidden="true" /> The fighting pit</strong>
          <p>{pit.champion ? "You're the champion. " : pit.next && pit.open ? `${pit.next.name} is waiting. ` : ""}{pit.why}</p>
          <span className="job-actions"><button type="button" className="secondary" disabled={disabled} aria-label="Look at the board of the pit" onClick={() => show("pit")}>Look at the board</button></span></li>
      </ul>
      {!evening.late && <button type="button" className="secondary" disabled={disabled} onClick={() => void wait()}><MoonStar size={14} aria-hidden="true" />Wait for the evening</button>}
      {error && <p role="alert" className="error-text">{error}</p>}
      <Pastime open={open} evening={evening} handlers={handlers} onClose={() => setOpen("")} />
    </section>
  );
}

/** The player has just spoken of dice or of a ring: there is one, played by the rules. */
export function EveningNudge({ evening, handlers, disabled = false }: { evening: Evening; handlers: EveningHandlers; disabled?: boolean }) {
  const [open, setOpen] = useState<Open>("");
  const what = evening.nudge === "bones" ? evening.bones : evening.nudge === "pit" ? evening.pit : null;
  if (!what || !evening.here) return null;
  const dice = evening.nudge === "bones";
  return (
    <div className="rest-nudge" role="note">
      <span>{what.open ? dice ? "There's a dice table here, with real stakes and rules of its own." : "There's a fighting pit here: bouts to the knock-out, for a purse."
        : dice ? `The dice table: ${what.why}` : `The fighting pit: ${what.why}`}</span>
      {what.open ? <button type="button" className="secondary" disabled={disabled} onClick={() => setOpen(dice ? "bones" : "pit")}>{dice ? <><Dices size={14} aria-hidden="true" />Sit down</> : <><Swords size={14} aria-hidden="true" />Look at the board</>}</button>
        : !evening.late && <button type="button" className="secondary" disabled={disabled} onClick={() => void handlers.wait()}><MoonStar size={14} aria-hidden="true" />Wait for the evening</button>}
      <Pastime open={open} evening={evening} handlers={handlers} onClose={() => setOpen("")} />
    </div>
  );
}
