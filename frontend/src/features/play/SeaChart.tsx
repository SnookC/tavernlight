import type { Ship } from "../../types";

const K = 10;
const COAST = "M0 0H170Q150 60 196 92T158 190Q120 230 176 270T96 330Q40 356 92 420T150 520Q196 566 150 640H0z";
const EAST = "M1000 250Q972 262 984 296T962 344Q944 372 970 398Q988 418 1000 424z";
const NORTH = "M390 0Q420 34 470 30T560 0z";

/** The sea, as somebody at Port Amber drew it: ports, distances, and where the ship is. */
export function SeaChart({ ship, picked, onPick }: { ship: Ship; picked?: string; onPick?: (port: string) => void }) {
  const at = new Map(ship.ports.map((port) => [port.key, port]));
  const voyage = ship.voyage;
  const from = at.get(voyage?.from ?? ship.port), to = at.get(voyage?.to ?? picked ?? "");
  const gone = voyage ? 1 - voyage.left / Math.max(1, voyage.miles) : 0;
  const x = from && to ? (from.x + (to.x - from.x) * gone) * K : (from?.x ?? 0) * K;
  const y = from && to ? (from.y + (to.y - from.y) * gone) * K : (from?.y ?? 0) * K;
  const west = Boolean(from && to && to.x < from.x);
  return (
    <svg className="sea-chart" viewBox="0 0 1000 640" role="group" aria-label={voyage ? `Chart: ${voyage.left} miles to ${voyage.to_name}` : "Chart of the sea"}>
      <defs>
        <radialGradient id="deep" cx=".55" cy=".5" r=".8"><stop offset="0" stopColor="#1d4a66" /><stop offset="1" stopColor="#0d2233" /></radialGradient>
        <pattern id="swell" width="64" height="34" patternUnits="userSpaceOnUse"><path d="M6 14q8-7 16 0t16 0M34 30q7-6 14 0t14 0" fill="none" stroke="#7fb3cf" strokeOpacity=".16" strokeWidth="2" /></pattern>
      </defs>
      <rect width="1000" height="640" rx="14" fill="url(#deep)" /><rect width="1000" height="640" rx="14" fill="url(#swell)" />
      {[COAST, EAST, NORTH].map((land) => <path key={land} d={land} fill="#5b4a32" stroke="#c9a86a" strokeWidth="3" />)}
      <g transform="translate(905 92)" stroke="#e6d3a3" fill="none" opacity=".7" aria-hidden="true"><circle r="36" strokeWidth="2" /><path d="M0-52L9 0 0 52-9 0zM-52 0L0-9 52 0 0 9z" fill="#e6d3a3" fillOpacity=".35" /><text y="-58" fill="#e6d3a3" stroke="none" fontSize="20" textAnchor="middle">N</text></g>
      {from && to && from !== to && <path d={`M${from.x * K} ${from.y * K}L${to.x * K} ${to.y * K}`} stroke="#f9e2af" strokeWidth="3" strokeDasharray="4 12" strokeLinecap="round" />}
      {ship.ports.map((port) => {
        const free = Boolean(onPick) && port.key !== ship.port, right = port.x < 86;
        const pick = () => { if (free) onPick?.(port.key); };
        return (
          <g key={port.key} className="sea-port" data-picked={picked === port.key || undefined} data-free={free || undefined} transform={`translate(${port.x * K} ${port.y * K})`}
            {...(free ? { role: "button", tabIndex: 0, "aria-pressed": picked === port.key, "aria-label": `${port.name}, ${port.miles} miles` } : {})} onClick={pick}
            onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); pick(); } }}>
            <circle r="26" fill="transparent" /><circle r={port.key === ship.port && !voyage ? 11 : 8} />
            <text x={right ? 17 : -17} y="7" textAnchor={right ? "start" : "end"}>{port.name}</text>
          </g>
        );
      })}
      <g className="sea-ship" transform={`translate(${x} ${y - 18}) scale(${west ? -1 : 1} 1)`} aria-hidden="true">
        <path d="M-22 6H24L15 20H-15z" fill="#e6d3a3" /><path d="M0 4V-34M0-32Q22-20 18 0H0zM-3-26Q-20-14-17 0H-3z" fill="#fff8e6" stroke="#5b4a32" strokeWidth="1.5" />
      </g>
    </svg>
  );
}
