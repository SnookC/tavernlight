import type { FarPlace } from "../../types";

const K = 10;
const HOME = { x: 50, y: 57 };

/** What the country looks like from above, drawn small. */
function Country({ land }: { land: string }) {
  const line = { fill: "none", stroke: "#7a5a34", strokeWidth: 3, strokeLinecap: "round", strokeLinejoin: "round" } as const;
  if (/mountain/.test(land)) return <path {...line} d="M-34 16L-14-20 2 8M-6-6L10-30 34 16M4-20l6 6 6-6" />;
  if (/forest/.test(land)) return <path {...line} d="M-24 14v-8M-34 6L-24-18-14 6zM2 16V8M-10 8L2-24 14 8zM26 14V6M17 6L26-14 35 6z" />;
  if (/desert/.test(land)) return <path {...line} d="M-36 12Q-20-14-2 8Q16-20 36 12M-16 20q14-8 28 0" />;
  if (/marsh/.test(land)) return <path {...line} d="M-34 14h20M-6 14h20M20 6h14M-26 14v-18M-20 14v-12M2 14v-20M8 14v-14M26 6v-14" />;
  if (/coast/.test(land)) return <path {...line} d="M-34 16q8-8 16 0t16 0 16 0 16 0M-6 6V-22M-12 6h12M-10-22h8M-6-28v6" />;
  if (/tundra/.test(land)) return <path {...line} d="M0-26V14M-17-16L17 4M17-16L-17 4M-34 18h68" />;
  return <path {...line} d="M-36 14Q-22-14-6 12Q10-18 36 14M-14 20h30" />;
}

/** The country round about, on a map that somebody has folded too often. */
export function LandMap({ places, picked, onPick }: { places: FarPlace[]; picked?: string; onPick: (key: string) => void }) {
  return (
    <svg className="land-map" viewBox="0 0 1000 640" role="group" aria-label="Map of the far places">
      <defs>
        <radialGradient id="parchment" cx=".5" cy=".45" r=".8"><stop offset="0" stopColor="#ecd9ae" /><stop offset="1" stopColor="#c7a66b" /></radialGradient>
      </defs>
      <rect width="1000" height="640" rx="14" fill="url(#parchment)" />
      <path d="M333 0V640M667 0V640M0 320H1000" stroke="#8a6a3d" strokeOpacity=".22" strokeWidth="3" />
      <path d="M1000 380Q900 420 930 500T880 640H1000z" fill="#8fb4c0" fillOpacity=".55" stroke="#7a5a34" strokeWidth="3" />
      <path d="M470 0Q500 120 440 210T520 400T470 640" fill="none" stroke="#8fb4c0" strokeWidth="9" strokeOpacity=".7" strokeLinecap="round" />
      {places.map((one) => <path key={one.key} d={`M${HOME.x * K} ${HOME.y * K}Q${(HOME.x + one.x) * K / 2 + (one.y - HOME.y) * 1.6} ${(HOME.y + one.y) * K / 2 + (HOME.x - one.x) * 1.6} ${one.x * K} ${one.y * K}`}
        fill="none" stroke={picked === one.key ? "#8c2f1b" : "#7a5a34"} strokeOpacity={picked === one.key ? 1 : one.been ? .7 : .28} strokeWidth={picked === one.key ? 5 : 3} strokeDasharray={one.been && picked !== one.key ? undefined : "2 11"} strokeLinecap="round" />)}
      <g transform={`translate(${HOME.x * K} ${HOME.y * K})`} aria-hidden="true"><path d="M-22 14V-4L0-24 22-4V14zM-6 14V2H6V14M12-14v-12" fill="#f6ead0" stroke="#5b3d1c" strokeWidth="3" strokeLinejoin="round" /><text y="42" textAnchor="middle">home</text></g>
      {places.map((one) => (
        <g key={one.key} className="far-place" data-picked={picked === one.key || undefined} data-won={one.won || undefined} role="button" tabIndex={0} aria-pressed={picked === one.key}
          aria-label={`${one.name}, ${one.miles} miles`} transform={`translate(${one.x * K} ${one.y * K})`} onClick={() => onPick(one.key)}
          onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); onPick(one.key); } }}>
          <circle r="42" fill={picked === one.key ? "#fbf1d8" : "#ecd9ae"} fillOpacity=".9" stroke={picked === one.key ? "#8c2f1b" : "none"} strokeWidth="4" />
          <Country land={one.land} />
          {one.won && <path d="M22-34l5 10 11 2-8 8 2 11-10-5-10 5 2-11-8-8 11-2z" fill="#c8861a" stroke="#5b3d1c" strokeWidth="2" />}
        </g>
      ))}
    </svg>
  );
}

/** The road as a strip: how much of it is behind the party. */
export function RoadStrip({ land, share, back }: { land: string; share: number; back: boolean }) {
  const at = 40 + 920 * Math.max(0, Math.min(1, back ? 1 - share : share));
  return (
    <svg className="road-strip" viewBox="0 0 1000 120" role="img" aria-label={`${Math.round(share * 100)}% of the way`}>
      <rect width="1000" height="120" rx="12" fill="#ecd9ae" />
      {[90, 230, 370, 510, 650, 790, 910].map((x, index) => <g key={x} transform={`translate(${x} ${index % 2 ? 44 : 38}) scale(${index % 2 ? 1 : .8})`} opacity=".5"><Country land={land} /></g>)}
      <path d="M40 92H960" stroke="#7a5a34" strokeOpacity=".45" strokeWidth="4" strokeDasharray="2 12" strokeLinecap="round" />
      <path d={back ? `M960 92H${at}` : `M40 92H${at}`} stroke="#8c2f1b" strokeWidth="5" strokeLinecap="round" />
      <path d="M26 98V84L40 72 54 84V98z" fill="#f6ead0" stroke="#5b3d1c" strokeWidth="3" strokeLinejoin="round" />
      <path d="M960 70l6 13 14 2-10 10 2 14-12-7-12 7 2-14-10-10 14-2z" fill="#c8861a" stroke="#5b3d1c" strokeWidth="2.5" />
      <g transform={`translate(${at} 82) scale(${back ? -1 : 1} 1)`} stroke="#3c2510" strokeWidth="4" strokeLinecap="round" fill="none"><circle cy="-24" r="6" fill="#3c2510" /><path d="M0-16V-2M0-2L-7 12M0-2L8 12M0-12L10-6M12-20V13" /></g>
    </svg>
  );
}
