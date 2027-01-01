import type { Realm, War } from "../../types";

type Season = Realm["season"];
const SKY: Record<Season, [string, string]> = { spring: ["#9cc3d8", "#e8ead0"], summer: ["#86b7d6", "#f5e4b5"], autumn: ["#a89fb0", "#eec89a"], winter: ["#b7c4d0", "#eef2f5"] };
const GROUND: Record<Season, [string, string]> = { spring: ["#a9c47a", "#7d9a52"], summer: ["#d5c377", "#a9964b"], autumn: ["#c99a5b", "#94693a"], winter: ["#eef2f5", "#c2cdd6"] };
const INK = "#3a2a18";
/** Where each of the five moments happens, seen from behind one's own people: across, and how far from the line. */
const AT: Record<War["at"], [number, number]> = { left: [190, 0], middle: [500, 0], right: [810, 0], front: [500, -24], behind: [500, 150] };
/** Where the thing itself is, when the moment has one. */
const THERE: Record<string, [number, number]> = { mill_fire: [884, 452], cook: [836, 462], wounded: [150, 482], friends_come: [846, 164] };

/** A few hundred people, drawn as the two dozen that one can see. */
function Ranks({ count, color, seed, y, facing, heart }: { count: number; color: string; seed: number; y: number; facing: 1 | -1; heart: number }) {
  const shown = Math.max(6, Math.min(39, Math.round(Math.sqrt(count) * 2.1)));
  const perRow = 13, rows = Math.ceil(shown / perRow);
  const people = Array.from({ length: shown }, (_, index) => {
    const row = Math.floor(index / perRow), inRow = row === rows - 1 ? shown - row * perRow : perRow;
    const wobble = Math.sin((index + 1) * 12.9898 + seed) * 43758.5453, off = wobble - Math.floor(wobble);
    const loose = 1 + (10 - heart) * 0.12; // who'd rather be somewhere else doesn't stand so straight
    return { x: 500 + (index % perRow - (inRow - 1) / 2) * 62 + (off - 0.5) * 20 * loose, y: y + facing * row * 27 + (off - 0.5) * 9 * loose, tall: off > 0.55 };
  });
  return <g>{people.sort((a, b) => a.y - b.y).map((one, index) => (
    <g key={index} transform={`translate(${one.x.toFixed(1)} ${one.y.toFixed(1)})`} stroke={INK} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round">
      <path d={`M${facing * 7} 2L${facing * 8} ${one.tall ? -40 : -30}`} fill="none" strokeWidth="2.4" />
      <path d="M-7 0L-5-16H5L7 0z" fill={color} /><circle cy="-21" r="5" fill="#f0cfa5" />
      <path d="M-5.5-23Q0-31 5.5-23z" fill="#9aa4ad" />
    </g>))}</g>;
}

function Flag({ x, y, color, high = 86, down = false, children }: { x: number; y: number; color: string; high?: number; down?: boolean; children?: React.ReactNode }) {
  return (
    <g transform={`translate(${x} ${y})${down ? " rotate(38)" : ""}`} stroke={INK} strokeWidth="2.6" strokeLinejoin="round">
      <path d={`M0 0V-${high}`} fill="none" strokeWidth="4" strokeLinecap="round" />
      <g className="war-flag"><path d={`M0-${high}Q22-${high + 9} 40-${high}T76-${high - 2}L70-${high - 22} 76-${high - 44}Q56-${high - 50} 38-${high - 44}T0-${high - 42}z`} fill={color} />{children}</g>
    </g>
  );
}

const emblem = { fill: "#f4ead2", stroke: INK, strokeWidth: 2, strokeLinejoin: "round", strokeLinecap: "round" } as const;
function Arms({ arms }: { arms: string }) {
  if (/snail/.test(arms)) return <g transform="translate(36 -70)" {...emblem}><path d="M-17 11H15Q19 2 14-7" fill="none" strokeWidth="4" stroke="#f4ead2" /><circle r="10" /><path d="M0 0q5-5 5 0t-8 3-3-8 11-1" fill="none" /></g>;
  if (/bell/.test(arms)) return <path transform="translate(36 -71)" d="M-11 10Q-9 6-8-3Q-7-13 0-13T8-3Q9 6 11 10z" {...emblem} />;
  return <path transform="translate(36 -71)" d="M-18 11Q-8-15 2 0Q10-8 18 11z" {...emblem} />;
}

/** What's different about this moment: the weather, a fire, nine hundred sheep. */
function Scene({ name, line }: { name: string; line: number }) {
  const ink = { stroke: INK, strokeWidth: 2.4, strokeLinejoin: "round", strokeLinecap: "round" } as const;
  if (name === "fog") return <g className="war-drift">{[[200, 190, 420], [700, 236, 460], [360, 288, 520], [820, 330, 380], [180, 356, 360]].map(([x, y, w]) => <ellipse key={y} cx={x} cy={y} rx={w! / 2} ry="26" fill="#fff" opacity=".62" />)}</g>;
  if (name === "arrows") return <g stroke={INK} strokeWidth="2.6" strokeLinecap="round" className="war-arrows">{Array.from({ length: 34 }, (_, at) => { const x = 50 + ((at * 263) % 900), y = 24 + ((at * 113) % 200); return <path key={at} d={`M${x} ${y}l-9 30m-4-6l4 7 7-4M${x - 3} ${y - 3}l6 5`} fill="none" />; })}</g>;
  if (name === "mill_fire") return <g transform="translate(884 500)" {...ink}><path d="M-22 0L-15-66H15L22 0z" fill="#d8c8a4" /><path d="M0-66L-38-98M0-66L38-98M0-66L-34-34M0-66L34-34" strokeWidth="7" stroke="#6b4421" /><g className="war-flame"><path d="M-26-50Q-40-86-16-104Q-20-84-4-92Q-8-128 16-142Q10-112 30-100Q46-76 24-48Q0-32-26-50z" fill="#e8772e" stroke="#8c2f1b" /><path d="M-10-54Q-18-76 0-86Q0-74 8-76Q20-62 8-50Q0-46-10-54z" fill="#ffd66b" stroke="none" /></g><path d="M10-150q30-20 12-50t24-50" fill="none" stroke="#55504c" strokeWidth="16" opacity=".4" /></g>;
  if (name === "sheep") return <g>{Array.from({ length: 26 }, (_, at) => <g key={at} transform={`translate(${130 + ((at * 283) % 740)} ${line - 18 + ((at * 29) % 46)}) scale(${at % 2 ? -0.8 : 0.8} .8)`} {...ink}><ellipse rx="17" ry="11" fill="#f7f3ea" /><circle cx="17" cy="-5" r="6" fill="#3f3a36" /><path d="M-8 9v9M8 9v9" /></g>)}</g>;
  if (name === "bridge") return <g {...ink}><path d={`M-10 ${line - 16}Q250 ${line + 14} 500 ${line}T1010 ${line - 8}V${line + 34}Q750 ${line + 22} 500 ${line + 40}T-10 ${line + 26}z`} fill="#7fb0c4" stroke="#4f7f94" /><path d={`M440 ${line + 54}V${line - 14}Q500 ${line - 40} 560 ${line - 14}V${line + 54}z`} fill="#c9ad7d" /><path d={`M440 ${line - 14}v-16M470 ${line - 26}v-16M530 ${line - 26}v-16M560 ${line - 14}v-16M440 ${line - 28}Q500 ${line - 56} 560 ${line - 28}`} fill="none" /><g transform={`translate(500 ${line + 8})`}><path d="M-16 8V-6H14V8M-10 8V0M9 8V0" fill="#efe7d6" /><path d="M14-6l8-9 5 3-6 9zM21-15q-2-8-8-8" fill="#efe7d6" /></g></g>;
  if (name === "orchard") return <g {...ink}>{[90, 160, 232, 300, 124, 198, 268].map((x, at) => <g key={x} transform={`translate(${x} ${line + (at > 3 ? 30 : 4)})`}><path d="M0 0V-14" strokeWidth="4" /><circle cy="-25" r="15" fill="#7fa350" /><circle cx="-5" cy="-27" r="2.6" fill="#b4451f" stroke="none" /><circle cx="6" cy="-20" r="2.6" fill="#b4451f" stroke="none" /></g>)}</g>;
  if (name === "friends_come") return <g transform="translate(846 176)" {...ink}>{[-60, -38, -16, 8, 30, 52].map((x, at) => <g key={x} transform={`translate(${x} ${Math.abs(x) / 9}) scale(.72)`}><path d="M-7 2L-5-16H5L7 2z" fill="#7a5b9c" /><circle cy="-21" r="5" fill="#f0cfa5" />{at % 2 === 0 && <path d="M6-10l10-16" />}</g>)}</g>;
  if (name === "horse" ) return <g transform={`translate(640 ${line - 62}) scale(1.5)`} {...ink}><path d="M-20-6l-3 20M-13-5l1 19M11-5l-2 19M17-7l5 20" strokeWidth="5" stroke="#5a3d26" /><path d="M-25-17Q-34-12-31 2" fill="none" strokeWidth="5" stroke="#3a2a18" /><path d="M-25-13Q-25-22-14-22H10Q16-23 20-33L26-42 30-38 38-31Q39-26 34-26L28-28Q25-14 20-6Q16-1 8-3H-16Q-25-3-25-13z" fill="#7b5638" /><path d="M22-37Q15-30 13-22" fill="none" strokeWidth="4" stroke="#3a2a18" /><path d="M-7-20L-6-42H6L7-20z" fill="#8f98a3" /><path d="M0-20L3-8" strokeWidth="5" stroke="#8f98a3" /><circle cy="-48" r="6.5" fill="#8f98a3" /><path d="M0-54q-4-14-15-10" fill="none" stroke="#b4451f" strokeWidth="4" /><path d="M9-32L30-62" strokeWidth="3" /></g>;
  if (name === "mud" || name === "bog") return <g fill="#6b4d2e" opacity=".55">{[[160, 6], [300, 24], [120, 36], [name === "bog" ? 830 : 220, 20], [name === "bog" ? 760 : 380, 2], [880, 34]].map(([x, y], at) => <ellipse key={at} cx={x} cy={line + y!} rx={52 + (at % 3) * 16} ry="10" />)}</g>;
  if (name === "cook") return <g transform="translate(836 476)" {...ink}><path d="M-26-4Q-26-30 0-30T26-4Q20 12 0 12T-26-4z" fill="#3f3f46" /><path d="M-30-28H30" strokeWidth="5" /><path d="M-14-40q-7-9 0-17t0-17M6-42q-7-9 0-17t0-17" fill="none" stroke="#fff" opacity=".8" strokeWidth="4" /><path d="M-18 14l-8 12M18 14l8 12M0 14v14" /><path d="M-9 30q9-16 18 0z" fill="#e8772e" stroke="none" /></g>;
  if (name === "wounded") return <g transform="translate(150 480)" {...ink}><path d="M-90 0V-22H110V0z" fill="#b9a37d" /><path d="M-60-22V0M-30-11H0M20-22V0M50-11H90M-90-11H-60" />{[-64, -16, 32, 80].map((x) => <g key={x} transform={`translate(${x} 22)`}><path d="M-18 0H14" strokeWidth="9" stroke="#3d6a9c" /><circle cx="20" r="5" fill="#f0cfa5" /></g>)}</g>;
  if (name === "parley") return <g transform={`translate(500 ${line - 4})`} {...ink}><path d="M-7 2L-5-18H5L7 2z" fill="#9aa4ad" /><circle cy="-24" r="6" fill="#f0cfa5" /><path d="M9 2V-54" /><path d="M9-54h30l-5 11 5 11H9z" fill="#fff" /></g>;
  return null;
}

/** The field, from behind one's own people: theirs beyond, yours on this side, and between them the line. */
export function BattleField({ war, season, country, title }: { war: War; season: Season; country: string; title: string }) {
  const [light, dark] = GROUND[season], [high, low] = SKY[season];
  const coming = war.stage === "ready"; // they're still a few hills away
  const near = coming ? 4 - Math.max(0, Math.min(4, war.weeks)) : 0;
  const line = 318 - (coming ? 0 : (war.line / war.rout) * 72); // forward is away from you
  const foes = Number(war.foes.replace(/\D/g, "")) || 100;
  const over = war.stage === "over", lost = war.result === "lost", won = war.result === "won" || war.result === "duel";
  const [atX, atY] = AT[war.at], there = THERE[war.scene ?? ""];
  const hill = war.mine ? "M-20 250Q220 60 500 74T1020 250V700H-20z" : "M-20 236Q260 176 520 206T1020 228V700H-20z";
  const where = war.line > 0 ? `${war.line} ahead` : war.line < 0 ? `${-war.line} behind` : "even";
  return (
    <figure className="battle-field" data-season={season}>
      <svg viewBox="0 0 1000 520" role="img" aria-label={`${coming ? "Before the war with" : "The field against"} ${war.short}: ${war.men.toLocaleString("en-US")} of yours, ${war.foes} of theirs, and the line is ${where}.`}>
        <defs>
          <linearGradient id="war-sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={high} /><stop offset="1" stopColor={low} /></linearGradient>
          <linearGradient id="war-ground" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={light} /><stop offset="1" stopColor={dark} /></linearGradient>
        </defs>
        <rect width="1000" height="520" rx="14" fill="url(#war-sky)" />
        {[[140, 70, 1], [620, 52, 0.8], [860, 96, 1.1]].map(([x, y, size]) => <path key={x} transform={`translate(${x} ${y}) scale(${size})`} d="M-60 12Q-58-10-34-10Q-26-30 0-24Q22-34 36-12Q60-12 60 12z" fill="#fff" opacity=".5" />)}
        <path d="M-20 240L90 150 190 220 320 130 450 226 600 140 730 224 880 128 1020 236V600H-20z" fill={dark} opacity=".45" />
        <path d={hill} fill="url(#war-ground)" stroke={INK} strokeOpacity=".35" strokeWidth="2.5" />
        {country === "swamp" && [[130, 300], [880, 330], [330, 500]].map(([x, y]) => <g key={x}><ellipse cx={x} cy={y} rx="78" ry="17" fill="#7ea9b8" opacity=".75" /><path d={`M${x! - 30} ${y}v-28M${x! - 20} ${y}v-20M${x! + 34} ${y}v-26`} stroke="#4e6a30" strokeWidth="4" strokeLinecap="round" /></g>)}
        {country === "grassland" && Array.from({ length: 42 }, (_, at) => <path key={at} d={`M${18 + at * 24} ${486 + (at * 37) % 30}q3-16 0-26`} stroke={dark} strokeWidth="3.4" strokeLinecap="round" fill="none" />)}
        {country === "hills" && [[90, 420], [930, 440], [250, 290]].map(([x, y]) => <g key={x} transform={`translate(${x} ${y})`} stroke={INK} strokeWidth="2"><ellipse rx="17" ry="11" fill="#f7f3ea" /><circle cx="17" cy="-5" r="6" fill="#3f3a36" /><path d="M-8 9v9M8 9v9" /></g>)}
        {!over && !coming && <path className="war-line" d={`M40 ${line}Q270 ${line - 16} 500 ${line}T960 ${line}`} fill="none" stroke="#fff6dc" strokeOpacity=".75" strokeWidth="5" strokeDasharray="4 16" strokeLinecap="round" />}
        <g className="war-side" style={{ transform: coming || won ? `translate(${290 - near * 20}px, ${won ? 96 : 92 + near * 6}px) scale(${0.4 + near * 0.04})` : `translateY(${line - 318 + (lost ? 40 : 0)}px)`, opacity: won ? 0.75 : 1 }}>
          <Flag x={430} y={252} color={war.color} high={92} down={won}><Arms arms={war.arms} /></Flag>
          <Ranks count={foes} color={war.color} seed={7} y={284} facing={-1} heart={war.theirs ?? 6} />
        </g>
        {war.stage === "field" && war.scene && <Scene name={war.scene} line={line} />}
        <g className="war-side" style={{ transform: `translateY(${lost ? 130 : line - 318}px)`, opacity: lost ? 0.35 : 1 }}>
          {war.has.includes("ditch") && <g stroke={INK} strokeWidth="3.6" strokeLinecap="round">{Array.from({ length: 19 }, (_, at) => <path key={at} d={`M${92 + at * 45} 348l10-24`} />)}</g>}
          <Ranks count={war.men} color="#3d6a9c" seed={3} y={382} facing={1} heart={war.heart} />
          <Flag x={566} y={440} color="#3d6a9c" high={104} down={lost}><path d="M28-92l8 9 8-13 8 13 8-9v17H28z" fill="#f5d88a" strokeWidth="2" /></Flag>
        </g>
        {war.stage === "field" && war.round > 0 && !war.fight && <g className="war-here" transform={there ? `translate(${there[0]} ${there[1]})` : `translate(${atX} ${line + atY + 8})`}><circle r="38" fill="none" stroke="#fff6dc" strokeWidth="5" /><circle r="38" fill="none" stroke="#b4451f" strokeWidth="2.5" /></g>}
        {season === "winter" && Array.from({ length: 46 }, (_, at) => <circle key={at} cx={(at * 173) % 1000} cy={(at * 97) % 520} r={2 + (at % 3)} fill="#fff" opacity=".85" />)}
      </svg>
      <figcaption>{title}</figcaption>
    </figure>
  );
}
