import { useCallback, useEffect, useState } from "react";
import { Castle, X } from "lucide-react";
import { Dialog } from "../../components/Dialog";
import type { BastionRoom, BastionView } from "../../types";

export type BastionHandlers = {
  load: () => Promise<BastionView>;
  send: (what: string, body: Record<string, unknown>) => Promise<BastionView>;
  done: () => Promise<void>;
};

const gp = (amount: number) => `${amount.toLocaleString("en-US")} gp`;
const ORDER_WORDS: Record<string, string> = {
  craft: "Makes things", empower: "Strengthens you", harvest: "Grows things",
  recruit: "Brings people", research: "Finds things out", trade: "Buys and sells"
};

type Catalog = BastionView["catalog"];

/** Tick the special rooms to have, up to what the level allows. */
function RoomPicker({ catalog, chosen, most, onChange }: {
  catalog: Catalog; chosen: string[]; most: number; onChange: (rooms: string[]) => void;
}) {
  const open = catalog.filter((room) => !room.why_not);
  const later = catalog.filter((room) => room.why_not);
  return (
    <>
      <ul className="bastion-rooms">
        {open.map((room) => (
          <li key={room.key}>
            <label>
              <input type="checkbox" checked={chosen.includes(room.key)} disabled={!chosen.includes(room.key) && chosen.length >= most}
                onChange={(event) => onChange(event.target.checked ? [...chosen, room.key] : chosen.filter((key) => key !== room.key))} />
              <span><strong>{room.name}</strong> <em>{ORDER_WORDS[room.order]}</em>
                <small>{room.what}{room.always && ` ${room.always}`}</small></span>
            </label>
          </li>
        ))}
      </ul>
      {later.length > 0 && <details className="bastion-later"><summary>Rooms for later ({later.length})</summary>
        <ul>{later.map((room) => <li key={room.key}><strong>{room.name}</strong> <em>{room.why_not}</em><small>{room.what}</small></li>)}</ul>
      </details>}
    </>
  );
}

function Founding({ view, busy, onFound }: {
  view: BastionView; busy: boolean; onFound: (name: string, kind: string, rooms: string[]) => void;
}) {
  const [name, setName] = useState("");
  const [kind, setKind] = useState(view.kinds[0] ?? "House");
  const [rooms, setRooms] = useState<string[]>([]);
  const left = view.slots - rooms.length;
  return (
    <>
      <p className="dialog-copy">By the 2024 rules every hero has the makings of a bastion at level {view.founded_at}. It stands where you are now, costs nothing, and comes with a bedroom, a kitchen, loyal people and {view.slots} special rooms of your choice.</p>
      <div className="bastion-name">
        <label><span>Its name</span><input type="text" maxLength={60} value={name} placeholder="Thistledown Hall"
          onChange={(event) => setName(event.target.value)} /></label>
        <label><span>What it is</span><select value={kind} onChange={(event) => setKind(event.target.value)}>
          {view.kinds.map((one) => <option key={one}>{one}</option>)}</select></label>
      </div>
      <h3>Special rooms <small>{left > 0 ? `choose ${left} more` : "all chosen"}</small></h3>
      <RoomPicker catalog={view.catalog} chosen={rooms} most={view.slots} onChange={setRooms} />
      <div className="modal-actions"><button type="button" className="primary inline-primary"
        disabled={busy || name.trim().length < 3 || left > 0} onClick={() => onFound(name.trim(), kind, rooms)}>Found it here</button></div>
    </>
  );
}

function RoomCard({ room, home, gold, day, busy, onOrder }: {
  room: BastionRoom; home: boolean; gold: number; day: number; busy: boolean;
  onOrder: (choice: string, topic: string) => void;
}) {
  const [choice, setChoice] = useState(room.choices[0]?.key ?? "");
  const [topic, setTopic] = useState("");
  const picked = room.choices.find((one) => one.key === choice) ?? room.choices[0];
  const short = picked ? picked.cost > gold : false;
  return (
    <li className="bastion-room">
      <div><strong>{room.name}</strong> <em>{ORDER_WORDS[room.order]}</em></div>
      <small>{room.what}{room.always && ` ${room.always}`}</small>
      {room.shut ? <p className="bastion-state">Shut until day {room.shut}.</p>
        : room.doing ? <p className="bastion-state">At work: {room.doing.label}{room.doing.topic && `, about ${room.doing.topic}`}. Ready on day {room.doing.due} ({room.doing.due - day} {room.doing.due - day === 1 ? "day" : "days"}).</p>
          : !picked ? <p className="bastion-state">Nothing to ask of them right now.</p>
            : home && <div className="bastion-order">
              {room.choices.length > 1
                ? <select aria-label={`${room.name}: what to ask for`} value={picked.key} onChange={(event) => setChoice(event.target.value)}>
                  {room.choices.map((one) => <option key={one.key} value={one.key}>{one.label}{one.cost ? ` · ${gp(one.cost)}` : ""} · {one.days} days</option>)}
                </select>
                : <span>{picked.label}{picked.cost ? ` · ${gp(picked.cost)}` : ""} · {picked.days} days</span>}
              {picked.ask && <input type="text" maxLength={120} aria-label={picked.ask} placeholder={picked.ask} value={topic}
                onChange={(event) => setTopic(event.target.value)} />}
              <button type="button" className="secondary" aria-label={`Give the order: ${room.name}`} disabled={busy || short || (Boolean(picked.ask) && topic.trim().length < 3)}
                title={short ? `You have ${gp(gold)}` : undefined}
                onClick={() => { onOrder(picked.key, topic.trim()); setTopic(""); }}>Give the order</button>
            </div>}
    </li>
  );
}

/** Found a bastion, and run it: orders, builders, and what the week brought. */
export function BastionDialog({ handlers, onClose }: { handlers: BastionHandlers; onClose: () => void }) {
  const { load, send } = handlers;
  const [view, setView] = useState<BastionView | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [adding, setAdding] = useState<string[]>([]);
  const [instead, setInstead] = useState("");
  const [plain, setPlain] = useState("");
  const [size, setSize] = useState("roomy");
  const failed = useCallback((reason: unknown) => setError(String((reason as Error)?.message ?? reason)), []);
  useEffect(() => { void load().then(setView).catch(failed); }, [load, failed]);

  const act = async (what: string, body: Record<string, unknown> = {}) => {
    setBusy(true);
    setError("");
    try {
      const next = await send(what, body);
      setView(next);
      setNote(next.note ?? "");
      return true;
    } catch (reason: unknown) { failed(reason); return false; } finally { setBusy(false); }
  };

  const home = view?.bastion ?? null;
  const space = view && home ? view.slots - home.special.length : 0;
  const cost = view?.sizes[size] ?? [0, 0];
  return (
    <Dialog titleId="bastion-title" onClose={onClose} className="confirm-dialog market-dialog bastion-dialog">
      <div className="modal-head"><div><span className="eyebrow">{home ? `${home.kind} at ${home.place}` : "A place of your own"}</span>
        <h2 id="bastion-title"><Castle size={18} aria-hidden="true" /> {home?.name ?? "Found your bastion"}</h2></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close the bastion"><X size={17} /></button></div>
      {!view && !error && <p role="status">Knocking...</p>}
      {view && !home && <Founding view={view} busy={busy} onFound={(name, kind, rooms) => void act("", { name, kind, rooms })} />}
      {view && home && <>
        <p className="market-purse">Day {view.day} · you have {gp(view.gold)}</p>
        {!home.at_home && <p className="hint" role="note">You're away, so you can only look in. Orders are given at home.</p>}
        {home.ask && <div className="bastion-ask" role="group" aria-label="They need an answer">
          <p>{home.ask.text}</p>
          <div>{home.ask.options.map(([key, label]) => <button key={key} type="button" className="secondary" disabled={busy}
            onClick={() => void act("answer", { choice: key })}>{label}</button>)}</div>
        </div>}
        <p className="market-note" role="status">{note}</p>
        <h3>Special rooms</h3>
        <ul className="bastion-running">
          {home.special.map((room) => <RoomCard key={`${room.key}-${room.choices.map((one) => one.key).join()}`} room={room} home={home.at_home}
            gold={view.gold} day={view.day} busy={busy} onOrder={(choice, topic) => void act("order", { room: room.key, choice, topic })} />)}
        </ul>
        {home.at_home && space > 0 && <details className="bastion-later" open>
          <summary>Space for {space} more special {space === 1 ? "room" : "rooms"}</summary>
          <RoomPicker catalog={view.catalog} chosen={adding} most={1} onChange={setAdding} />
          <button type="button" className="secondary" disabled={busy || adding.length !== 1}
            onClick={() => void act("room", { room: adding[0] }).then((done) => { if (done) setAdding([]); })}>Build it</button>
        </details>}
        {home.at_home && space <= 0 && home.can_swap && <details className="bastion-later">
          <summary>Change one room, once for each level you gain</summary>
          <label className="rest-dice-field"><span>Instead of</span><select value={instead} onChange={(event) => setInstead(event.target.value)}>
            <option value="">Choose a room</option>{home.special.map((room) => <option key={room.key} value={room.key}>{room.name}</option>)}</select></label>
          <RoomPicker catalog={view.catalog} chosen={adding} most={1} onChange={setAdding} />
          <button type="button" className="secondary" disabled={busy || adding.length !== 1 || !instead}
            onClick={() => void act("room", { room: adding[0], instead_of: instead }).then((done) => { if (done) { setAdding([]); setInstead(""); } })}>Change it</button>
        </details>}
        <h3>The house</h3>
        <p className="bastion-house">{home.rooms.join(", ")}{home.walls ? ", and a wall all round" : ""}. {home.defenders === 0 ? "No defenders" : `${home.defenders} ${home.defenders === 1 ? "defender" : "defenders"}`}
          {home.beasts > 0 && `, ${home.beasts} in the menagerie`}{home.lieutenants > 0 && `, ${home.lieutenants} ${home.lieutenants === 1 ? "lieutenant" : "lieutenants"}`}{home.armed && ", well armed"}.
          {home.goods > 0 && ` Goods worth ${gp(home.goods)} in the storehouse.`}{home.horses > 0 && ` ${home.horses} horses in the stable.`}
          {(home.waiting.length > 0 || home.vault > 0) && ` Waiting for you: ${[...home.waiting, ...(home.vault ? [gp(home.vault)] : [])].join(", ")}.`}</p>
        {home.works.map((work) => <p key={work.what} className="bastion-state">Being built: {work.what === "walls" ? "a wall all round" : work.what}, done on day {work.due}.</p>)}
        {home.at_home && <div className="bastion-order">
          <select aria-label="What to build" value={plain} onChange={(event) => setPlain(event.target.value)}>
            <option value="">Build something...</option>
            {!home.walls && <option value="walls">A wall all round · {gp(view.walls_cost[0])} · {view.walls_cost[1]} days</option>}
            {view.plain_rooms.map((one) => <option key={one} value={one}>{one}</option>)}
          </select>
          {plain && plain !== "walls" && <select aria-label="How big" value={size} onChange={(event) => setSize(event.target.value)}>
            {Object.entries(view.sizes).map(([key, [price, days]]) => <option key={key} value={key}>{key} · {gp(price)} · {days} days</option>)}</select>}
          <button type="button" className="secondary" disabled={busy || !plain || (plain === "walls" ? view.walls_cost[0] : cost[0]) > view.gold}
            onClick={() => void act("build", { what: plain, size }).then((done) => { if (done) setPlain(""); })}>Hire the builders</button>
        </div>}
        {home.at_home && <div className="bastion-week">
          <button type="button" className="secondary" disabled={busy} onClick={() => void act("week")}>Stay for a week</button>
          <small>Seven days pass and you wake fully rested. A week in which nobody has orders is a week in which something may happen.</small>
        </div>}
        {home.log.length > 0 && <details className="bastion-later"><summary>What has happened here</summary>
          <ol className="bastion-log">{home.log.map((line, index) => <li key={index}>{line}</li>)}</ol></details>}
      </>}
      {error && <p className="error-text" role="alert">{error}</p>}
    </Dialog>
  );
}
