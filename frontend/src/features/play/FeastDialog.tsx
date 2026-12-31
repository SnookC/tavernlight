import { Footprints, PartyPopper, X, Zap } from "lucide-react";
import { useState } from "react";
import { Dialog } from "../../components/Dialog";
import { gold } from "../../lib/purse";
import type { FeastView } from "../../types";

const PLACE = ["", "first", "second", "third", "last"];
const signed = (bonus: number) => bonus < 0 ? `−${-bonus}` : `+${bonus}`;

/** A feast, and one contest of three rounds against three others. */
export function FeastDialog({ start, onGo, onClose }: {
  start: FeastView; onGo: (contest: number, how: "steady" | "all_out") => Promise<FeastView>; onClose: () => void;
}) {
  const [feast, setFeast] = useState(start);
  const [picked, setPicked] = useState<number | null>(start.contest?.which ?? null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { today, contest } = feast;
  if (!today) return null;
  const chosen = picked === null ? null : today.contests[picked];
  const round = contest?.round ?? 0;
  const done = Boolean(contest?.place);
  const go = async (how: "steady" | "all_out") => {
    if (picked === null) return;
    setBusy(true); setError("");
    try { setFeast(await onGo(picked, how)); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  return (
    <Dialog titleId="feast-title" onClose={onClose} className="confirm-dialog feast-dialog">
      <div className="modal-head"><div><span className="eyebrow"><PartyPopper size={13} aria-hidden="true" /> A feast day</span><h2 id="feast-title">{today.name}</h2></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close"><X size={18} aria-hidden="true" /></button></div>
      <p className="dialog-copy">{today.kept}. {today.gift}</p>
      {chosen === null && <>
        <p className="dialog-copy">You may enter one contest: three rounds against three others. First place wins {gold(feast.prize)} and the {today.keepsake}.</p>
        <ul className="job-list" aria-label="The contests">
          {today.contests.map((one, index) => <li key={one.title}><strong>{one.title}</strong><b>{one.skill} {signed(one.bonus)}</b><p>{one.what}</p>
            <span className="job-actions"><button type="button" className="secondary" aria-label={`Enter ${one.title}`} onClick={() => setPicked(index)}>Enter</button></span></li>)}
        </ul>
      </>}
      {chosen && <section className="feast-contest" aria-label={chosen.title}>
        <h3>{chosen.title}</h3>
        <p>{chosen.what}</p>
        {contest && <ol className="feast-standing" aria-label="How it stands">{contest.standing.map((one) => <li key={one.name} data-you={one.you || undefined}><span>{one.name}{one.you ? " (you)" : ""}</span><b>{one.points}</b></li>)}</ol>}
        {contest && contest.mine.length > 0 && <ol className="feast-rounds" aria-label="Your rounds">{contest.mine.map((one, index) => <li key={index}>{one.shown}</li>)}</ol>}
        {!done && <>
          <p className="feast-stage"><span>Round {round + 1} of 3</span><strong>{chosen.stages[round]}</strong></p>
          <div className="feast-moves">
            <button type="button" className="secondary" disabled={busy} onClick={() => void go("steady")}><Footprints size={16} aria-hidden="true" /><span>Steady<small>One d20 {signed(chosen.bonus)}</small></span></button>
            <button type="button" className="secondary" disabled={busy} onClick={() => void go("all_out")}><Zap size={16} aria-hidden="true" /><span>All out<small>The better of two d20, but any 1, 2 or 3 loses the round</small></span></button>
          </div>
          {round === 0 && <button type="button" className="link-button" disabled={busy} onClick={() => setPicked(null)}>Look at the other contest</button>}
        </>}
      </section>}
      <p role="status" className={`bones-result${done ? (contest?.place === 1 ? " won" : " lost") : ""}`}>{done && contest ? `You come ${PLACE[contest.place!]}. ${contest.place === 1 ? `${gold(contest.gold)} and the ${today.keepsake} are yours.` : contest.gold ? `That's ${gold(contest.gold)}.` : "Somebody hands you a drink."}` : ""}</p>
      {error && <p role="alert" className="error-text">{error}</p>}
      <div className="modal-actions"><button type="button" className="secondary" onClick={onClose}>{done ? "Back to the feast" : "Close"}</button></div>
    </Dialog>
  );
}
