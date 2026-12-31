import { Dices, DoorOpen, Eye, Hand, Megaphone, Plus, Scale, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { DieFace } from "../../components/DieFace";
import { Dialog } from "../../components/Dialog";
import { gold } from "../../lib/purse";
import type { BonesTable } from "../../types";

export type BonesMove = { do: string; who?: string; stake?: number; face?: number };

const an = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;

/** Bones: three dice each, then one at a time, and nearest to 21 takes the stakes. */
export function BonesDialog({ start, onAct, onClose }: {
  start: BonesTable;
  onAct: (move: BonesMove) => Promise<BonesTable>;
  onClose: () => void;
}) {
  const [table, setTable] = useState(start);
  const [stake, setStake] = useState(0);
  const [turning, setTurning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const log = useRef<HTMLOListElement>(null);
  const { game } = table;
  const over = Boolean(game?.result);
  const sum = table.stakes.includes(stake) ? stake : table.stakes[Math.max(0, table.stakes.length - 2)] ?? 0;
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight; }, [game?.log.length]);
  const act = async (move: BonesMove) => {
    setBusy(true); setError(""); setTurning(false);
    try { setTable(await onAct(move)); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  const button = (key: string, icon: React.ReactNode, label: string, note: string, onClick: () => void) => game?.can.includes(key) && (
    <button type="button" className={key === "roll" || key === "stand" ? "primary" : "secondary"} disabled={busy} onClick={onClick} title={note}>{icon}<span>{label}</span></button>
  );
  const playing = Boolean(game) && !over;
  const evening = table.games > 0 && !playing && `${table.net > 0 ? `${gold(table.net)} up` : table.net < 0 ? `${gold(-table.net)} down` : "Even"} after ${table.games === 1 ? "one game" : `${table.games} games`}.`;
  return (
    <Dialog titleId="bones-title" onClose={onClose} className="confirm-dialog bones-dialog">
      <div className="modal-head"><div><span className="eyebrow">The dice table</span><h2 id="bones-title">Bones</h2></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close"><X size={18} aria-hidden="true" /></button></div>
      <p className="dialog-copy">Three dice each, then one at a time, and whoever is nearest to 21 without going over takes the stakes. They roll first, under a cup, with one die showing. A tie is theirs. An exact 21 pays you {table.crown === 100 ? "double" : "half as much again"}.</p>
      <p className="bones-purse">You have {gold(table.gold)}.{evening && ` ${evening}`}</p>
      {game && (
        <section className="bones-felt" aria-label={`The game with ${game.name}`}>
          <div className="bones-hand" role="img" aria-label={game.theirs.dice ? `Theirs: ${game.theirs.dice.join(", ")}` : `Theirs: a ${game.theirs.showing} showing, and ${an(game.theirs.count - 1, "die", "dice")} under the cup`}>
            {(game.theirs.dice ?? [game.theirs.showing, ...Array<null>(game.theirs.count - 1).fill(null)]).map((face, index) => <DieFace key={index} face={face} />)}
          </div>
          <p className="bones-total"><span>{game.name}</span><b>{game.theirs.total ?? "?"}</b></p>
          <div className="bones-hand" role="img" aria-label={`Your dice: ${game.mine.join(", ")}`}>
            {game.mine.map((face, index) => <DieFace key={`${index}-${face}`} face={face} fresh={index === game.mine.length - 1} />)}
          </div>
          <p className="bones-total yours"><span>You, for {gold(game.stake)}</span><b data-over={game.total > 21 || undefined}>{game.total}</b></p>
          <ol className="bones-log" ref={log} aria-label="What has happened">{game.log.map((line, index) => <li key={index}>{line}</li>)}</ol>
          {playing && <div className="bones-moves">
            {button("roll", <Plus size={16} aria-hidden="true" />, "One more die", "Over 21 loses at once", () => void act({ do: "roll" }))}
            {button("stand", <Hand size={16} aria-hidden="true" />, "Stand", "The cups are turned over", () => void act({ do: "stand" }))}
            {button("read", <Eye size={16} aria-hidden="true" />, "Read their face", "Insight: find out what they have, once a game", () => void act({ do: "read" }))}
            {button("raise", <Scale size={16} aria-hidden="true" />, `Raise to ${gold(2 * game.stake)}`, "Deception: they let it go, or match it", () => void act({ do: "raise" }))}
            {button("palm", <Dices size={16} aria-hidden="true" />, "Turn your last die", "Sleight of Hand: cheating. Whoever is caught is barred for a week", () => setTurning(!turning))}
            {button("call", <Megaphone size={16} aria-hidden="true" />, "Call them out", "Their dice are loaded: say so", () => void act({ do: "call" }))}
          </div>}
          {turning && playing && <div className="bones-faces" role="group" aria-label="Which face?">
            {[1, 2, 3, 4, 5, 6].map((face) => <button key={face} type="button" className="secondary" disabled={busy} aria-label={`Turn it to a ${face}`} onClick={() => void act({ do: "palm", face })}><DieFace face={face} /></button>)}
            <small>That's cheating (Sleight of Hand). Get caught, and you lose the stake and your seat for a week.</small>
          </div>}
        </section>
      )}
      <p role="status" className={game?.result ? `bones-result ${game.result.won ? "won" : "lost"}` : "bones-result"}>{game?.result?.text ?? ""}</p>
      {!table.open && <p className="dialog-copy">{table.why}</p>}
      {table.open && !playing && <>
        {table.stakes.length > 0 ? <fieldset className="bones-stakes"><legend>Your stake</legend>
          {table.stakes.map((one) => <label key={one}><input type="radio" name="stake" checked={sum === one} onChange={() => setStake(one)} />{gold(one)}</label>)}
        </fieldset> : <p className="dialog-copy">You don't have a gold piece left to play for.</p>}
        <ul className="job-list" aria-label="At the table">
          {table.players.map((one) => <li key={one.key}><strong>{one.name}</strong><b title="What they have brought">{gold(one.purse)}</b>
            <p>“{one.says}”</p>
            <span className="job-actions"><small>{one.role}</small>
              <button type="button" className="secondary" disabled={busy || !sum} aria-label={`Play ${one.name} for ${gold(sum)}`} onClick={() => void act({ do: "deal", who: one.key, stake: sum })}>{over && game?.with === one.key ? "Play again" : "Play"}</button></span></li>)}
        </ul>
      </>}
      {error && <p role="alert" className="error-text">{error}</p>}
      <div className="modal-actions">
        {table.games > 0 && table.open ? <button type="button" className="secondary" disabled={busy} onClick={() => void act({ do: "leave" })}><DoorOpen size={15} aria-hidden="true" />{playing ? "Get up, and leave them the stake" : "Get up from the table"}</button>
          : <button type="button" className="secondary" onClick={onClose}>Close</button>}
      </div>
    </Dialog>
  );
}
