import { useState } from "react";
import type { Realm } from "../../types";

type Season = Realm["season"];
const GROUND: Record<Season, [string, string]> = { spring: ["#d3e2a6", "#b4cb86"], summer: ["#e0d79a", "#c3bd77"], autumn: ["#e3bd80", "#c89a5a"], winter: ["#eef1f4", "#cfd8df"] };
const LEAF: Record<Season, string> = { spring: "#6f9a4a", summer: "#5c8440", autumn: "#b5622c", winter: "#8a97a3" };
const ink = { stroke: "#4c341a", strokeWidth: 3, strokeLinejoin: "round", strokeLinecap: "round" } as const;

/** Everything that can be built, drawn small, standing on its own feet at 0,0. */
const WORKS: Record<string, React.ReactNode> = {
  granary: <g {...ink}><path d="M-18 0V-30Q0-48 18-30V0z" fill="#d9a441" /><path d="M-18-18H18M-7 0V-12H7V0" fill="none" /></g>,
  mill: <g {...ink}><path d="M-13 0L-9-40H9L13 0z" fill="#f4ead2" /><path d="M0-40L-22-60M0-40L22-60M0-40L-22-20M0-40L22-20" strokeWidth="6" stroke="#8c5a2b" /><circle cy="-40" r="4" fill="#4c341a" /></g>,
  watchtower: <g {...ink}><path d="M-12 0L-9-46H9L12 0z" fill="#b9a37d" /><path d="M-15-46H15V-58H-15zM-15-58L0-72 15-58" fill="#8c2f1b" /><path d="M0-72V-84L14-79 0-75" fill="#8c2f1b" /></g>,
  bridge: <g {...ink}><path d="M-34 0Q-34-26 0-26T34 0H22Q20-14 0-14T-22 0z" fill="#b9a37d" /></g>,
  market: <g {...ink}><path d="M-28 0V-22H28V0z" fill="#f4ead2" /><path d="M-34-22L-24-38H24L34-22z" fill="#8c2f1b" /><path d="M-12-38L-10-22M0-38V-22M12-38L10-22" stroke="#f4ead2" /></g>,
  well: <g {...ink}><path d="M-13 0V-14H13V0z" fill="#9aa7b0" /><path d="M-11-14V-34M11-14V-34M-17-34L0-46 17-34z" fill="#8c5a2b" /><path d="M0-34V-20" /></g>,
  school: <g {...ink}><path d="M-24 0V-24H24V0z" fill="#f4ead2" /><path d="M-29-24L0-44 29-24z" fill="#6b7f4a" /><path d="M0-44V-58M-5-52H5M-5 0V-13H5V0" fill="none" /></g>,
  inn: <g {...ink}><path d="M-22 0V-30H22V0z" fill="#ecd3a0" /><path d="M-27-30L-14-50H14L27-30z" fill="#8c5a2b" /><path d="M22-24H36M31-24V-12" fill="none" /><rect x="25" y="-14" width="13" height="10" fill="#d9a441" /></g>,
  hospital: <g {...ink}><path d="M-24 0V-28H24V0z" fill="#fbf7ec" /><path d="M-29-28L0-46 29-28z" fill="#9aa7b0" /><path d="M0-22V-6M-8-14H8" stroke="#8c2f1b" strokeWidth="5" /></g>,
  wall: <g {...ink}><path d="M-40 0V-26H-30V-20H-20V-26H-10V-20H0V-26H10V-20H20V-26H30V-20H40V0z" fill="#b9a37d" /><path d="M-7 0V-12Q0-18 7-12V0" fill="#4c341a" /></g>,
  orchard: <g {...ink}>{[-22, 0, 22].map((x) => <g key={x} transform={`translate(${x} 0)`}><path d="M0 0V-12" /><circle cy="-20" r="10" fill="#8fb35a" /><circle cx="-4" cy="-22" r="2" fill="#8c2f1b" stroke="none" /><circle cx="4" cy="-17" r="2" fill="#8c2f1b" stroke="none" /></g>)}</g>,
  library: <g {...ink}><path d="M-24 0V-28H24V0z" fill="#ecd3a0" /><path d="M-28-28L0-44 28-28z" fill="#5a6b8c" /><path d="M-15-4V-22M-8-4V-22M0-4V-22M8-4V-22M15-4V-22" /></g>,
  theatre: <g {...ink}><path d="M-26 0V-24Q0-44 26-24V0z" fill="#8c2f1b" /><path d="M-16 0V-18Q0-28 16-18V0" fill="#f4ead2" /><path d="M0-36V-50L12-45 0-41" fill="#d9a441" /></g>,
  statue: <g {...ink}><path d="M-10 0V-14H10V0z" fill="#9aa7b0" /><path d="M-5-14L-4-34H4L5-14z" fill="#9aa7b0" /><circle cy="-40" r="6" fill="#9aa7b0" /><path d="M4-30L16-38M-8-46H8" fill="none" /></g>,
  road: <g {...ink}><path d="M-8 0V-20H8V0z" fill="#b9a37d" /><path d="M-4-13H4M-4-7H4" /></g>,
};

function House({ x, y, size = 1, snow }: { x: number; y: number; size?: number; snow: boolean }) {
  return <g transform={`translate(${x} ${y}) scale(${size})`} {...ink}><path d="M-9 0V-10H9V0z" fill="#f4ead2" /><path d="M-12-10L0-21 12-10z" fill={snow ? "#fbfdff" : "#a8502f"} /><path d="M-2 0V-6H3V0" fill="none" strokeWidth="2" /></g>;
}

/** Where the n-th thing stands: round one village after another. */
export function spot(villages: Realm["villages"], index: number): { x: number; y: number } {
  const village = villages[index % villages.length]!, turn = Math.floor(index / villages.length);
  const ring = Math.floor(turn / 5); // five round each, and then a wider ring
  const angle = ((turn * 72 + ring * 36 + 205 + (index % villages.length) * 24) * Math.PI) / 180;
  const clamp = (value: number, low: number, high: number) => Math.max(low, Math.min(high, value));
  return { x: clamp(village.x * 10 + Math.cos(angle) * (124 + ring * 62), 46, 954), y: clamp(village.y * 10 + Math.sin(angle) * (96 + ring * 46) + 18, 92, 618) };
}

const TREES = [[90, 120], [150, 560], [420, 110], [460, 600], [590, 560], [700, 90], [930, 420], [900, 130], [60, 330], [300, 300], [770, 360], [545, 220]] as const;

/** The land from above, in the colours of the season, with everything that's been built in it. */
export function RealmMap({ realm }: { realm: Realm }) {
  const [picked, setPicked] = useState("");
  const [light, dark] = GROUND[realm.season];
  const snow = realm.season === "winter", wet = realm.country === "swamp";
  const standing = realm.works.filter((work) => work.stands && work.key !== "road").map((work) => work.key);
  const road = realm.works.some((work) => work.key === "road" && work.stands);
  const houses = Math.max(2, Math.min(8, Math.round(Math.sqrt(realm.folk / realm.villages.length) / 4)));
  const along = [...realm.villages].sort((a, b) => a.x - b.x);
  const village = realm.villages.find((one) => one.name === picked);
  const site = realm.building && realm.building.key !== "road" ? spot(realm.villages, standing.length) : null;
  return (
    <figure className="realm-map">
      <svg viewBox="0 0 1000 640" role="group" aria-label={`Map of ${realm.name}, in ${realm.season}`}>
        <defs><linearGradient id="realm-ground" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={light} /><stop offset="1" stopColor={dark} /></linearGradient></defs>
        <rect width="1000" height="640" rx="14" fill="url(#realm-ground)" />
        {realm.country === "hills" && [[130, 250], [480, 150], [640, 590], [880, 300]].map(([x, y]) => <path key={x} d={`M${x! - 90} ${y}Q${x! - 40} ${y! - 70} ${x} ${y! - 14}Q${x! + 50} ${y! - 74} ${x! + 110} ${y}`} fill="none" stroke="#4c341a" strokeOpacity=".3" strokeWidth="4" />)}
        <path d="M-10 480Q160 420 300 360T560 400T760 250T1010 190" fill="none" stroke={snow ? "#b9d2e0" : "#7fb0c4"} strokeWidth={wet ? 46 : 26} strokeLinecap="round" />
        {wet && [[180, 200], [420, 560], [860, 470], [640, 150]].map(([x, y]) => <g key={x}><ellipse cx={x} cy={y} rx="74" ry="24" fill={snow ? "#c9dde8" : "#8fbccb"} /><path d={`M${x! - 20} ${y}v-26M${x! - 12} ${y}v-18M${x! + 24} ${y}v-24`} stroke="#5f7a3a" strokeWidth="4" strokeLinecap="round" /></g>)}
        {TREES.map(([x, y]) => <g key={`${x}-${y}`} transform={`translate(${x} ${y})`}><path d="M0 0V-12" stroke="#4c341a" strokeWidth="4" /><path d="M0-48L16-12H-16z" fill={LEAF[realm.season]} stroke="#4c341a" strokeWidth="2.5" strokeLinejoin="round" /></g>)}
        <path d={`M${along.map((one) => `${one.x * 10} ${one.y * 10 + 8}`).join("L")}`} fill="none" stroke={road ? "#f0e0b8" : "#4c341a"} strokeOpacity={road ? 1 : .35} strokeWidth={road ? 13 : 4} strokeDasharray={road ? undefined : "3 12"} strokeLinecap="round" strokeLinejoin="round" />
        {road && <path d={`M${along.map((one) => `${one.x * 10} ${one.y * 10 + 8}`).join("L")}`} fill="none" stroke="#a98955" strokeWidth="2" strokeDasharray="10 9" />}
        {standing.map((key, index) => { const at = spot(realm.villages, index); return <g key={key} className="realm-work" transform={`translate(${at.x} ${at.y}) scale(1.5)`}><title>{realm.works.find((work) => work.key === key)?.name}</title>{WORKS[key]}</g>; })}
        {site && <g transform={`translate(${site.x} ${site.y}) scale(1.5)`} {...ink} strokeDasharray="5 6" fill="none"><title>{`${realm.building!.name}, not finished yet`}</title><path d="M-26 0V-46M26 0V-46M-26-46H26M-26-23H26M-26 0L26-23M26-23L-26-46" /></g>}
        {realm.villages.map((one, index) => (
          <g key={one.name} className="realm-village" role="button" tabIndex={0} aria-pressed={picked === one.name} aria-label={one.name} data-picked={picked === one.name || undefined} transform={`translate(${one.x * 10} ${one.y * 10})`}
            onClick={() => setPicked(picked === one.name ? "" : one.name)} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); setPicked(picked === one.name ? "" : one.name); } }}>
            <circle r="66" fill="transparent" />
            {Array.from({ length: houses }, (_, house) => <House key={house} x={(house % 4) * 31 - 46 + (house > 3 ? 15 : 0)} y={house > 3 ? 20 : -2} snow={snow} size={index === 0 && house === 0 ? 2.1 : 1.45} />)}
            <text y="54" textAnchor="middle">{one.name}</text>
          </g>
        ))}
      </svg>
      <figcaption>{village ? <><b>{village.name}</b>: {village.what}.</> : `${realm.name} in ${realm.season}.`}</figcaption>
    </figure>
  );
}
