import { Crown, DoorOpen, Footprints, Lock, Map as MapIcon, Search, Skull, Vault } from "lucide-react";
import type { ReactNode } from "react";
import type { DelveMapView, DelveRoom } from "../../types";

const WIDE = 106, HIGH = 54, GAP_X = 22, GAP_Y = 24;

/** A name on two lines at most, broken where it reads best. */
export function twoLines(name: string): string[] {
  if (name.length <= 14) return [name];
  const words = name.split(" ");
  let first = words.shift() ?? "";
  while (words.length && (first + " " + words[0]).length <= Math.max(12, Math.ceil(name.length / 2) + 1)) first += ` ${words.shift()}`;
  return words.length ? [first, words.join(" ")] : [first];
}

/** The old place as far as the hero has walked it: rooms seen, ways found, and what is still a question mark. */
export function DelveMap({ map, disabled, onSay, children }: { map: DelveMapView; disabled: boolean; onSay: (words: string) => void; children?: ReactNode }) {
  const left = Math.min(...map.rooms.map((room) => room.x)), top = Math.min(...map.rooms.map((room) => room.y));
  const right = Math.max(...map.rooms.map((room) => room.x)), bottom = Math.max(...map.rooms.map((room) => room.y));
  const width = (right - left + 1) * (WIDE + GAP_X) + 8, height = (bottom - top + 1) * (HIGH + GAP_Y) + 8;
  const corner = (room: DelveRoom) => ({ x: (room.x - left) * (WIDE + GAP_X) + GAP_X / 2 + 4, y: (room.y - top) * (HIGH + GAP_Y) + GAP_Y / 2 + 4 });
  const middle = (room: DelveRoom) => { const at = corner(room); return { x: at.x + WIDE / 2, y: at.y + HIGH / 2 }; };
  const by = new Map(map.rooms.map((room) => [room.id, room]));
  const here = map.rooms.find((room) => room.here);
  const wordsFor = (room: DelveRoom): string => {
    if (room.here) return "";
    const exit = here && map.exits.find((one) => {
      const [dx, dy] = { north: [0, -1], east: [1, 0], south: [0, 1], west: [-1, 0] }[one.side]!;
      return here.x + dx! === room.x && here.y + dy! === room.y;
    });
    return exit ? exit.say : room.seen ? `I walk back to ${room.name}.` : "";
  };
  return (
    <section className="delve" aria-label={`The map of ${map.title}`}>
      <header><MapIcon size={16} aria-hidden="true" /><h3>{map.title}</h3><small>{map.room}{map.won ? " · its heart is yours" : ""}</small></header>
      {children}
      <div className="delve-map">
        <svg viewBox={`0 0 ${width} ${height}`} style={{ maxWidth: width }} role="group" aria-label="Rooms">
          {map.ways.map((way) => {
            const a = by.get(way.a), b = by.get(way.b);
            if (!a || !b) return null;
            const from = middle(a), to = middle(b), x = (from.x + to.x) / 2, y = (from.y + to.y) / 2;
            return <g key={`${way.a}-${way.b}`} className="delve-way" data-kind={way.kind} data-shut={way.shut || undefined}>
              <line x1={from.x} y1={from.y} x2={to.x} y2={to.y} />
              {way.kind !== "open" && <rect x={x - 5} y={y - 5} width="10" height="10" rx="2" />}
            </g>;
          })}
          {map.rooms.map((room) => {
            const at = corner(room), words = wordsFor(room), lines = twoLines(room.name || "?");
            const label = `${room.seen ? room.name : "A room not seen yet"}${room.here ? ", you are here" : ""}${room.dangerous ? ", somebody lives there" : ""}`;
            const go = () => { if (words && !disabled) onSay(words); };
            return <g key={room.id} className="delve-room" data-seen={room.seen || undefined} data-here={room.here || undefined}
              data-dangerous={room.dangerous || undefined} role={words ? "button" : "img"} tabIndex={words && !disabled ? 0 : undefined}
              aria-label={label} aria-disabled={words ? disabled : undefined} onClick={go}
              onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); go(); } }}>
              <title>{words || label}</title>
              <rect x={at.x} y={at.y} width={WIDE} height={HIGH} rx="8" />
              {lines.map((line, index) => <text key={index} x={at.x + WIDE / 2} y={at.y + HIGH / 2 + (lines.length === 1 ? 4 : index ? 13 : -3)} textAnchor="middle">{line}</text>)}
              {room.here && <circle className="delve-light" cx={at.x + WIDE - 9} cy={at.y + 9} r="4.5" />}
              {room.dangerous && !room.here && <text className="delve-mark" x={at.x + 6} y={at.y + 14}>☠</text>}
              {room.heart && <text className="delve-mark" x={at.x + WIDE - 18} y={at.y + HIGH - 6}>♛</text>}
            </g>;
          })}
        </svg>
      </div>
      <div className="delve-exits" role="group" aria-label="Ways on">
        {map.exits.map((exit) => (
          <button type="button" key={exit.side} disabled={disabled} onClick={() => onSay(exit.say)}>
            {exit.shut ? <Lock size={14} aria-hidden="true" /> : exit.to ? <Footprints size={14} aria-hidden="true" /> : <DoorOpen size={14} aria-hidden="true" />}
            <strong>{exit.side[0]!.toUpperCase() + exit.side.slice(1)}</strong>{" "}
            <small>{exit.look}{exit.shut === "locked" ? ", locked" : exit.shut ? ", stuck fast" : exit.to ? `, to ${exit.to}` : ""}</small>
          </button>
        ))}
        {map.chest && <Choice icon={<Vault size={14} aria-hidden="true" />} label="Open it" more={map.chest} disabled={disabled} onPick={() => onSay(`I open ${map.chest.replace(/^an? /, "the ")}.`)} />}
        <Choice icon={<Search size={14} aria-hidden="true" />} label="Search" more="for hidden ways and traps" disabled={disabled} onPick={() => onSay("I search the room for hidden doors and traps.")} />
        {map.out && <Choice icon={<DoorOpen size={14} aria-hidden="true" />} label="Leave" more="back out, the way you came" disabled={disabled} onPick={() => onSay(`I leave ${map.title}.`)} />}
      </div>
      <p className="delve-key"><Skull size={12} aria-hidden="true" /> somebody lives there · <Crown size={12} aria-hidden="true" /> the heart of it · or write what you do, as ever</p>
    </section>
  );
}

function Choice({ icon, label, more, disabled, onPick }: { icon: ReactNode; label: string; more: string; disabled: boolean; onPick: () => void }) {
  return <button type="button" disabled={disabled} onClick={onPick}>{icon}<strong>{label}</strong>{" "}<small>{more}</small></button>;
}
