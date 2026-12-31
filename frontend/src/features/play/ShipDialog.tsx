import { Anchor, Coins, Hammer, PartyPopper, Sailboat, X } from "lucide-react";
import { useState } from "react";
import { Dialog } from "../../components/Dialog";
import type { Ship, ShipMove, ShipYard } from "../../types";
import { SeaChart } from "./SeaChart";

const gp = (value: number) => `${Math.round(value).toLocaleString("en-US")} gp`;
const tons = (value: number) => `${value.toLocaleString("en-US")} ${value === 1 ? "ton" : "tons"}`;
type Act = (move: ShipMove) => Promise<string>;

function useDeed(onAct: Act) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const act = async (move: ShipMove) => {
    setBusy(true); setError("");
    try { setNote(await onAct(move)); return true; } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); return false; } finally { setBusy(false); }
  };
  return { busy, note, error, act };
}

function Head({ title, onClose }: { title: string; onClose: () => void }) {
  return (
    <div className="modal-head"><div><span className="eyebrow">In the harbour</span><h2 id="ship-title">{title}</h2></div>
      <button type="button" className="icon-button" onClick={onClose} aria-label="Close"><X size={18} aria-hidden="true" /></button></div>
  );
}

/** What lies along the quay with a board on it. */
export function YardDialog({ yard, onAct, onClose }: { yard: ShipYard; onAct: Act; onClose: () => void }) {
  const [name, setName] = useState("");
  const { busy, error, act } = useDeed(onAct);
  return (
    <Dialog titleId="ship-title" onClose={onClose} className="confirm-dialog ship-dialog">
      <Head title="Ships for sale" onClose={onClose} />
      <p className="dialog-copy">You have {gp(yard.gold)}. A ship sails from port to port with your own cargo in her. The crew is paid by the day, and she fetches half her price if you sell her again.</p>
      <label className="ship-name">What will you call her?<input value={name} maxLength={40} placeholder="the Second Thoughts" onChange={(event) => setName(event.target.value)} /></label>
      <ul className="ship-yard">
        {yard.for_sale.map((one) => (
          <li key={one.key}>
            <div><strong>{one.name.charAt(0).toUpperCase() + one.name.slice(1)}</strong><p>{one.pitch}</p>
              <small>{one.miles} miles a day · holds {tons(one.tons)} · crew of {one.crew}, {gp(one.wages)} a day · {one.hp} hit points</small></div>
            <button type="button" className="primary" disabled={busy || one.price > yard.gold} aria-label={`Buy the ${one.name} for ${gp(one.price)}`} onClick={() => void act({ do: "buy", what: one.key, name }).then((done) => { if (done) onClose(); })}>{gp(one.price)}</button>
          </li>
        ))}
      </ul>
      {error && <p role="alert" className="error-text">{error}</p>}
    </Dialog>
  );
}

function Cargo({ ship, busy, act }: { ship: Ship; busy: boolean; act: (move: ShipMove) => Promise<boolean> }) {
  const [amounts, setAmounts] = useState<Record<string, string>>({});
  const room = Math.max(0, ship.tons - ship.load);
  const held = new Map(ship.cargo.map((one) => [one.good, one]));
  const wanted = ship.cargo.map((one) => ({ ...one, here: ship.goods.find((good) => good.key === one.good) })).filter((one) => one.here && one.here.wanted > 0);
  const fetches = wanted.reduce((sum, one) => sum + one.here!.each * Math.min(one.here!.wanted, one.tons * 2), 0);
  const paid = wanted.reduce((sum, one) => sum + one.paid * Math.min(1, one.here!.wanted / (one.tons * 2)), 0);
  const where = (name: string) => ship.ports.filter((port) => port.key !== ship.port && port.dear.includes(name)).map((port) => port.name.replace(/^The /, "")).join(", ");
  return (
    <>
      <p className="ship-hold">In the hold: {ship.cargo.length ? ship.cargo.map((one) => `${tons(one.tons)} of ${one.name} (${gp(one.paid)})`).join(", ") : "nothing"}. Room for {tons(room)} more.</p>
      {wanted.length > 0 && <button type="button" className="primary ship-sell" disabled={busy} title="Persuasion, DC 13: 5% better or worse, or 10% better at 20" onClick={() => void act({ do: "unload" })}><Coins size={14} aria-hidden="true" />Sell what they'll take: about {gp(fetches)} for what cost you {gp(paid)}</button>}
      <div className="ship-goods-wrap"><table className="ship-goods">
        <thead><tr><th scope="col">Goods</th><th scope="col">Half a ton</th><th scope="col">To be had</th><th scope="col">Dear in</th><th scope="col">Take on board</th></tr></thead>
        <tbody>{ship.goods.map((good) => {
          const most = Math.min(good.stock, Math.round(room * 2), Math.floor(ship.gold / Math.max(1, good.each)));
          const count = Math.max(0, Math.min(most, Math.round(Number(amounts[good.key] ?? "") * 2) || 0));
          const word = good.each <= good.book * 0.88 ? "cheap" : good.each >= good.book * 1.14 ? "dear" : "";
          return (
            <tr key={good.key}>
              <th scope="row">{good.name}{held.has(good.key) && <small>{tons(held.get(good.key)!.tons)} on board</small>}</th>
              <td data-word={word || undefined}>{gp(good.each)}{word && <small>{word} here</small>}</td>
              <td>{tons(good.stock / 2)}</td>
              <td className="ship-where">{where(good.name)}</td>
              <td><span className="ship-amount"><input type="number" min={0} max={most / 2} step={0.5} aria-label={`Tons of ${good.name}`} value={amounts[good.key] ?? ""} placeholder={most ? String(most / 2) : "0"} disabled={busy || !most} onChange={(event) => setAmounts({ ...amounts, [good.key]: event.target.value })} />
                <button type="button" className="secondary" disabled={busy || !count} aria-label={`Load ${good.name}`} onClick={() => void act({ do: "load", what: good.key, count }).then(() => setAmounts({ ...amounts, [good.key]: "" }))}>{count ? gp(count * good.each) : "Load"}</button></span></td>
            </tr>
          );
        })}</tbody>
      </table></div>
    </>
  );
}

/** Her cargo, her chart and her crew, while she's tied up and the hero stands beside her. */
export function ShipDialog({ ship, onAct, onClose }: { ship: Ship; onAct: Act; onClose: () => void }) {
  const [picked, setPicked] = useState("");
  const [tab, setTab] = useState<"chart" | "cargo" | "ship">("chart");
  const [name, setName] = useState("");
  const [selling, setSelling] = useState(false);
  const { busy, note, error, act } = useDeed(onAct);
  const port = ship.ports.find((one) => one.key === picked);
  return (
    <Dialog titleId="ship-title" onClose={onClose} className="confirm-dialog ship-dialog">
      <Head title={ship.name.charAt(0).toUpperCase() + ship.name.slice(1)} onClose={onClose} />
      <p className="dialog-copy">She lies at {ship.place}. You have {gp(ship.gold)}.</p>
      <div className="ship-tabs" role="tablist">
        {(["chart", "cargo", "ship"] as const).map((one) => <button key={one} type="button" role="tab" aria-selected={tab === one} onClick={() => setTab(one)}>{{ chart: "The chart", cargo: "Cargo", ship: "The ship" }[one]}</button>)}
      </div>
      {tab === "chart" && <>
        <div className="ship-course"><SeaChart ship={ship} picked={picked} onPick={setPicked} />
        {port ? <div className="ship-port">
          <strong>{port.name}</strong><small>{port.miles} miles, about {port.days} {port.days === 1 ? "day" : "days"}, {gp(port.days * ship.wages)} in wages</small>
          {port.look && <p>{port.look}</p>}
          {port.dear.length > 0 && <p><b>They'd give a lot for:</b> {port.dear.join(", ")}. <b>Cheap there:</b> {port.cheap.join(", ")}.</p>}
          <p><i>{port.talk}</i></p>
          <button type="button" className="primary" disabled={busy} onClick={() => void act({ do: "sail", what: port.key }).then((done) => { if (done) onClose(); })}><Sailboat size={16} aria-hidden="true" />Set sail for {port.name}{ship.cargo.length ? "" : " with an empty hold"}</button>
        </div> : <p className="panel-help">Pick a port to hear what they want there. Then load what they want, and sail.</p>}</div>
      </>}
      {tab === "cargo" && <Cargo ship={ship} busy={busy} act={act} />}
      {tab === "ship" && <div className="ship-yardwork">
        <p>{ship.mate} is her {ship.about}. The crew of {ship.hands} {ship.mood}, and costs {gp(ship.wages)} a day at sea.</p>
        {ship.repair ? <button type="button" className="secondary" disabled={busy} onClick={() => void act({ do: "repair" })}><Hammer size={14} aria-hidden="true" />Mend her: {ship.repair.points} hit points, {gp(ship.repair.gold)}, {ship.repair.days} {ship.repair.days === 1 ? "day" : "days"}</button> : <p className="panel-help">There isn't a scratch on her.</p>}
        {ship.leave > 0 && <button type="button" className="secondary" disabled={busy} onClick={() => void act({ do: "leave" })}><PartyPopper size={14} aria-hidden="true" />Three days ashore for the crew: {gp(ship.leave)}</button>}
        <form className="ship-name" onSubmit={(event) => { event.preventDefault(); if (name.trim()) void act({ do: "rename", what: name.trim() }).then(() => setName("")); }}>
          <label>Call her something else<input value={name} maxLength={40} onChange={(event) => setName(event.target.value)} /></label><button type="submit" className="secondary" disabled={busy || !name.trim()}>Paint it on</button></form>
        {!selling ? <button type="button" className="secondary quiet" disabled={busy || ship.cargo.length > 0} onClick={() => setSelling(true)}><Anchor size={14} aria-hidden="true" />Sell her for {gp(ship.worth)}</button>
          : <p role="group" aria-label="Sell the ship?">Sell {ship.name} for {gp(ship.worth)}? <button type="button" className="primary" disabled={busy} onClick={() => void act({ do: "sell" }).then((done) => { if (done) onClose(); })}>Yes, sell her</button> <button type="button" className="secondary" onClick={() => setSelling(false)}>Keep her</button></p>}
      </div>}
      <p role="status" className="market-note">{note}</p>
      {error && <p role="alert" className="error-text">{error}</p>}
    </Dialog>
  );
}
