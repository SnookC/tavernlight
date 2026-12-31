import { Crown, Swords, X } from "lucide-react";
import { useState } from "react";
import { Dialog } from "../../components/Dialog";
import { gold } from "../../lib/purse";
import type { PitView } from "../../types";

const ODDS: Record<string, string> = {
  Easy: "You're the favourite.", Fair: "A fair match.", Hard: "Few people have their money on you.", Deadly: "Nobody has their money on you."
};

/** The board of the fighting pit: who's next, what it pays, and a bet on oneself. */
export function PitDialog({ pit, disabled = false, onFight, onClose }: {
  pit: PitView; disabled?: boolean; onFight: (bet: number) => Promise<void>; onClose: () => void;
}) {
  const [bet, setBet] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const next = pit.next;
  const step = async () => {
    setBusy(true); setError("");
    try { await onFight(bet); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); setBusy(false); }
  };
  return (
    <Dialog titleId="pit-title" onClose={onClose} className="confirm-dialog pit-dialog">
      <div className="modal-head"><div><span className="eyebrow">Sand, lamps and a bell</span><h2 id="pit-title">The fighting pit</h2></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close"><X size={18} aria-hidden="true" /></button></div>
      <p className="dialog-copy">One bout an evening, to the knock-out. Nobody dies in the pit: go down, and you wake up with 1 hit point, your things and no bet. What you spend in the fight is spent.</p>
      {pit.champion && <p className="pit-crown"><Crown size={16} aria-hidden="true" /> You're the champion of the pit. Lose a bout, and the title goes with it.</p>}
      {next && <section className="pit-next" aria-label="Next in the ring">
        <h3>{next.name}</h3>
        <small>{next.rung ? `Number ${next.rung} of ${pit.board.length} on the board` : "This week's challenger"} · {next.kind}{next.seconds > 0 ? `, and ${next.seconds} more, because you bring friends` : ""}</small>
        <p>{next.line}</p>
        <p><b>{gold(next.purse)}</b> to the winner. {ODDS[next.danger]}</p>
        {pit.bets.length > 0 && <label>Your bet on yourself
          <select value={bet} onChange={(event) => setBet(Number(event.target.value))}>
            <option value={0}>No bet</option>
            {pit.bets.map((one) => <option key={one} value={one}>{gold(one)}</option>)}
          </select></label>}
        {bet > 0 && <small>Win, and you get your {gold(bet)} back with {gold(Math.floor(bet * next.pays / 100))} on top.</small>}
        {next.hurt && <p className="error-text">You have less than half of your hit points. A long rest first would be wiser.</p>}
      </section>}
      {!pit.open && <p className="dialog-copy">{pit.why}</p>}
      <ol className="pit-board" aria-label="The board">
        {pit.board.map((one) => <li key={one.rung} data-state={one.state} aria-current={one.state === "next" ? "true" : undefined}>
          <span>{one.rung}</span>{one.name}<small>{one.state === "beaten" ? "beaten" : one.state === "below" ? "no match for you" : ""}</small></li>)}
      </ol>
      {error && <p role="alert" className="error-text">{error}</p>}
      <div className="modal-actions">
        <button type="button" className="secondary" onClick={onClose}>Not tonight</button>
        <button type="button" className="primary inline-primary" disabled={disabled || busy || !pit.open || !next} onClick={() => void step()}><Swords size={16} aria-hidden="true" />Step into the ring</button>
      </div>
    </Dialog>
  );
}
