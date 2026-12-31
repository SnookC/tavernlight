import { memo, type ReactNode } from "react";
import { seeded, type SceneTheme, type Weather } from "../../lib/battleScene";

/* The ground a fight happens on, drawn from simple shapes: a far wall or horizon above, a floor
   below, and clutter that suits the place. The same place always looks the same. */

const W = 600, H = 260, HORIZON = 92;
type Look = { sky: [string, string]; ground: [string, string]; far: string; near: string; detail: string };

const LOOKS: Record<SceneTheme, Look> = {
  forest: { sky: ["#24433f", "#3d6150"], ground: ["#3c5a34", "#253a22"], far: "#1f3a30", near: "#162a21", detail: "#5d7d44" },
  road: { sky: ["#3f5f83", "#8aa6b5"], ground: ["#6a7a48", "#434f2e"], far: "#4c6551", near: "#3b4f3c", detail: "#8c9a5c" },
  mountain: { sky: ["#41587d", "#94a3b8"], ground: ["#6d6a68", "#45444a"], far: "#4d5569", near: "#3a3f4d", detail: "#8a8784" },
  snow: { sky: ["#5b7899", "#b9cad8"], ground: ["#dbe5ee", "#9db1c6"], far: "#8ba2ba", near: "#5c7189", detail: "#ffffff" },
  desert: { sky: ["#5d7ea3", "#e3c08c"], ground: ["#d1a563", "#96713d"], far: "#bb8d50", near: "#8d6636", detail: "#e8c98a" },
  swamp: { sky: ["#2b3a33", "#56664a"], ground: ["#3d4a30", "#232c1e"], far: "#26332a", near: "#1a241d", detail: "#6d7d43" },
  shore: { sky: ["#446b94", "#a8c5d6"], ground: ["#c9b283", "#8f7a52"], far: "#2f6383", near: "#25506c", detail: "#e6d6a9" },
  ship: { sky: ["#3f6288", "#9dbccd"], ground: ["#8a6440", "#573c25"], far: "#2f6383", near: "#4a321f", detail: "#a67c52" },
  graveyard: { sky: ["#2b2f4a", "#5c5f7c"], ground: ["#404a3d", "#262d27"], far: "#2a3040", near: "#1c212b", detail: "#8a8f98" },
  town: { sky: ["#3b5479", "#93a3b4"], ground: ["#74706a", "#47444a"], far: "#4a4a5e", near: "#35364a", detail: "#8f8a82" },
  tavern: { sky: ["#4a3122", "#5c3e2a"], ground: ["#6d4a2f", "#41291a"], far: "#38241a", near: "#2a1a12", detail: "#8c6239" },
  castle: { sky: ["#3c3f52", "#4a4e63"], ground: ["#5c5a66", "#35343f"], far: "#2c2e3e", near: "#252635", detail: "#767482" },
  dungeon: { sky: ["#2d2f3b", "#383a47"], ground: ["#474750", "#292a33"], far: "#20222c", near: "#191a23", detail: "#5d5d69" },
  crypt: { sky: ["#28333a", "#33424a"], ground: ["#3f4c4c", "#232c2f"], far: "#1c262b", near: "#151d21", detail: "#63766f" },
  cave: { sky: ["#2a2530", "#38313f"], ground: ["#4b424e", "#2a2430"], far: "#1e1a25", near: "#17131d", detail: "#64586a" },
  fire: { sky: ["#3b1013", "#8d2d18"], ground: ["#4a2321", "#241013"], far: "#2a0d10", near: "#1c080b", detail: "#ff7a33" },
  deep: { sky: ["#2f8a9c", "#1d5f7d"], ground: ["#5d7f78", "#2c4a55"], far: "#1b5670", near: "#143f56", detail: "#3f9a78" },
  library: { sky: ["#3a2a26", "#4b372e"], ground: ["#5f4433", "#38271e"], far: "#2a1d19", near: "#1f1512", detail: "#8c6239" },
  sky: { sky: ["#3f77b5", "#b9d6ea"], ground: ["#eef4fa", "#a9c0d8"], far: "#d5e4f1", near: "#c2d6e8", detail: "#ffffff" },
  pit: { sky: ["#1c1420", "#3a2524"], ground: ["#cfa468", "#8a6233"], far: "#2c1d22", near: "#54331f", detail: "#e6c38a" }
};
const WALLED = new Set<SceneTheme>(["tavern", "castle", "dungeon", "crypt", "cave", "library"]);

export const BattleGround = memo(function BattleGround({ theme, place, dark, weather }: {
  theme: SceneTheme; place: string; dark: number; weather: Weather;
}) {
  const look = LOOKS[theme];
  const random = seeded(`${theme}:${place}`);
  const between = (low: number, high: number) => low + random() * (high - low);
  const many = (count: number, draw: (index: number) => ReactNode) => Array.from({ length: count }, (_, index) => draw(index));
  const lit = `glow-${theme}`;

  const pine = (x: number, base: number, size: number, fill: string, key: string) => (
    <path key={key} fill={fill} d={`M${x} ${base - size}l${size * 0.3} ${size * 0.42}h-${size * 0.12}l${size * 0.24} ${size * 0.38}h-${size * 0.34}v${size * 0.2}h-${size * 0.16}v-${size * 0.2}h-${size * 0.34}l${size * 0.24}-${size * 0.38}h-${size * 0.12}z`} />
  );
  const oak = (x: number, base: number, size: number, fill: string, key: string) => (
    <g key={key} fill={fill}><rect x={x - size * 0.06} y={base - size * 0.5} width={size * 0.12} height={size * 0.5} />
      <circle cx={x} cy={base - size * 0.66} r={size * 0.3} /><circle cx={x - size * 0.22} cy={base - size * 0.52} r={size * 0.2} />
      <circle cx={x + size * 0.24} cy={base - size * 0.54} r={size * 0.21} /></g>
  );
  const bareTree = (x: number, base: number, size: number, fill: string, key: string) => (
    <path key={key} stroke={fill} strokeWidth={size * 0.07} fill="none" strokeLinecap="round"
      d={`M${x} ${base}V${base - size * 0.8}M${x} ${base - size * 0.4}l${size * 0.3}-${size * 0.3}M${x} ${base - size * 0.55}l-${size * 0.28}-${size * 0.24}M${x + size * 0.16} ${base - size * 0.56}l${size * 0.02}-${size * 0.2}`} />
  );
  const rock = (x: number, y: number, size: number, key: string, fill = look.detail) => (
    <g key={key}><ellipse cx={x} cy={y + size * 0.08} rx={size * 1.15} ry={size * 0.28} fill="#000" opacity=".22" />
      <path d={`M${x - size} ${y}l${size * 0.35}-${size * 0.6} ${size * 0.6}-${size * 0.18} ${size * 0.7} ${size * 0.36} ${size * 0.35} ${size * 0.42}z`} fill={fill} />
      <path d={`M${x - size * 0.65} ${y - size * 0.6}l${size * 0.6}-${size * 0.18} ${size * 0.2} ${size * 0.3}-${size * 0.5} ${size * 0.2}z`} fill="#fff" opacity=".12" /></g>
  );
  const peaks = (height: number, fill: string, key: string, cap?: string) => {
    let x = -40; const tops: [number, number, number][] = [];
    while (x < W + 40) { const width = between(90, 170); tops.push([x, width, between(height * 0.6, height)]); x += width * 0.62; }
    return <g key={key}>{tops.map(([left, width, high], index) => <g key={index}>
      <path fill={fill} d={`M${left} ${HORIZON}l${width / 2}-${high} ${width / 2} ${high}z`} />
      {cap && <path fill={cap} opacity=".8" d={`M${left + width / 2} ${HORIZON - high}l${width * 0.13} ${high * 0.26}-${width * 0.08}-${high * 0.06}-${width * 0.06} ${high * 0.08}-${width * 0.06}-${high * 0.09}-${width * 0.07} ${high * 0.07}z`} />}
    </g>)}</g>;
  };
  const hills = (lift: number, fill: string, key: string) => (
    <path key={key} fill={fill} d={`M0 ${HORIZON}C${between(60, 140)} ${HORIZON - lift} ${between(180, 240)} ${HORIZON - lift * 0.2} ${W / 2} ${HORIZON - lift * 0.6}S${between(440, 520)} ${HORIZON - lift * 1.2} ${W} ${HORIZON - lift * 0.4}V${HORIZON + 6}H0z`} />
  );
  const tufts = (count: number, key: string) => many(count, (index) => {
    const x = between(8, W - 8), y = between(HORIZON + 14, H - 6);
    return <path key={`${key}${index}`} stroke={look.detail} strokeWidth="1.6" strokeLinecap="round" opacity=".75"
      d={`M${x} ${y}l-3-7M${x} ${y}v-9M${x} ${y}l3.4-7`} fill="none" />;
  });
  const slabs = (rows: number, key: string) => many(rows, (row) => {
    const y = HORIZON + ((H - HORIZON) * (row / rows) ** 1.35);
    return <line key={`${key}${row}`} x1="0" x2={W} y1={y} y2={y} stroke="#000" strokeOpacity=".22" strokeWidth="1.4" />;
  }).concat(many(13, (index) => (
    <line key={`${key}v${index}`} x1={W / 2 + (index - 6) * 46} y1={HORIZON} x2={W / 2 + (index - 6) * 118} y2={H} stroke="#000" strokeOpacity=".2" strokeWidth="1.4" />
  )));
  const bricks = () => many(6, (row) => <g key={`b${row}`}>
    <line x1="0" x2={W} y1={row * 16} y2={row * 16} stroke="#000" strokeOpacity=".2" />
    {many(13, (index) => <line key={index} x1={index * 50 + (row % 2) * 25} x2={index * 50 + (row % 2) * 25} y1={row * 16} y2={row * 16 + 16} stroke="#000" strokeOpacity=".2" />)}
  </g>);
  const arch = (x: number, key: string) => (
    <path key={key} fill={look.far} d={`M${x - 22} ${HORIZON}V48a22 26 0 0 1 44 0V${HORIZON}z`} />
  );
  const flame = (x: number, y: number, key: string) => (
    <g key={key}><circle cx={x} cy={y} r="42" fill={`url(#${lit})`} className="battle-flicker" />
      <path fill="#6b4a2b" d={`M${x - 2} ${y + 3}h4l-1 14h-2z`} />
      <path fill="#ffb347" d={`M${x} ${y - 9}c5 5 5 8 0 13-5-5-5-8 0-13z`} /><path fill="#fff1b8" d={`M${x} ${y - 3}c2 2 2 4 0 6-2-2-2-4 0-6z`} /></g>
  );
  const pillar = (x: number, key: string) => (
    <g key={key} fill={look.near}><rect x={x - 9} y="0" width="18" height={HORIZON + 8} /><rect x={x - 14} y={HORIZON + 2} width="28" height="9" rx="2" /><rect x={x - 13} y="6" width="26" height="7" rx="2" /></g>
  );
  const tombstone = (x: number, y: number, size: number, key: string) => (
    <g key={key}><ellipse cx={x} cy={y} rx={size * 0.8} ry={size * 0.18} fill="#000" opacity=".25" />
      <path fill={look.detail} d={`M${x - size * 0.42} ${y}v-${size * 0.8}a${size * 0.42} ${size * 0.42} 0 0 1 ${size * 0.84} 0v${size * 0.8}z`} />
      <path stroke="#000" strokeOpacity=".3" strokeWidth="1.5" d={`M${x} ${y - size * 0.95}v${size * 0.5}M${x - size * 0.16} ${y - size * 0.78}h${size * 0.32}`} /></g>
  );
  const house = (x: number, width: number, high: number, key: string) => (
    <g key={key}><path fill={random() > 0.5 ? look.far : look.near} d={`M${x} ${HORIZON + 2}V${HORIZON - high}l${width / 2}-${high * 0.5} ${width / 2} ${high * 0.5}V${HORIZON + 2}z`} />
      {many(2, (index) => random() > 0.35 && <rect key={index} x={x + width * (0.2 + index * 0.4)} y={HORIZON - high * 0.72} width={width * 0.18} height={high * 0.28} fill="#ffd27a" opacity=".85" />)}</g>
  );
  const pool = (x: number, y: number, size: number, fill: string, key: string) => (
    <g key={key}><ellipse cx={x} cy={y} rx={size} ry={size * 0.28} fill={fill} opacity=".8" /><ellipse cx={x - size * 0.2} cy={y - size * 0.05} rx={size * 0.4} ry={size * 0.06} fill="#fff" opacity=".16" /></g>
  );

  const paint: Record<SceneTheme, () => ReactNode> = {
    forest: () => <>{many(17, (i) => pine(i * 38 + between(-12, 12), HORIZON + 4, between(58, 92), look.far, `f${i}`))}
      {many(8, (i) => (random() > 0.5 ? oak : pine)(i * 84 + between(-16, 16), HORIZON + 10, between(64, 100), look.near, `n${i}`))}
      {tufts(34, "t")}{many(3, (i) => rock(between(20, W - 20), between(HORIZON + 24, H - 12), between(6, 12), `r${i}`, "#6d7468"))}</>,
    road: () => <>{hills(46, look.far, "h1")}{hills(24, look.near, "h2")}
      <path fill="#a08a5e" opacity=".75" d={`M${W * 0.44} ${HORIZON + 2}C${W * 0.4} 140 ${W * 0.36} 190 ${W * 0.2} ${H}H${W * 0.8}C${W * 0.66} 190 ${W * 0.56} 140 ${W * 0.53} ${HORIZON + 2}z`} />
      {many(3, (i) => oak(between(20, W - 20), HORIZON + 6, between(34, 54), look.near, `o${i}`))}{tufts(28, "t")}
      {many(4, (i) => rock(between(20, W - 20), between(HORIZON + 24, H - 10), between(5, 10), `r${i}`))}</>,
    mountain: () => <>{peaks(88, look.far, "p1", "#e7edf5")}{peaks(46, look.near, "p2")}
      {many(9, (i) => rock(between(10, W - 10), between(HORIZON + 14, H - 6), between(7, 19), `r${i}`))}</>,
    snow: () => <>{peaks(84, look.far, "p1", "#ffffff")}{many(9, (i) => pine(i * 74 + between(-20, 20), HORIZON + 6, between(40, 70), look.near, `f${i}`))}
      {many(7, (i) => <ellipse key={`d${i}`} cx={between(0, W)} cy={between(HORIZON + 16, H)} rx={between(40, 90)} ry={between(4, 9)} fill="#fff" opacity=".55" />)}
      {many(4, (i) => rock(between(20, W - 20), between(HORIZON + 24, H - 12), between(6, 13), `r${i}`, "#8494a8"))}</>,
    desert: () => <><circle cx={between(120, 480)} cy="30" r="17" fill="#fff3cf" opacity=".9" />{hills(34, look.far, "h1")}{hills(16, look.near, "h2")}
      {many(7, (i) => <path key={`w${i}`} fill="none" stroke={look.detail} strokeWidth="2" opacity=".6" d={`M${between(0, 480)} ${between(HORIZON + 16, H - 10)}q20-6 40 0t40 0`} />)}
      {many(4, (i) => rock(between(20, W - 20), between(HORIZON + 24, H - 12), between(6, 14), `r${i}`, "#b38b57"))}</>,
    swamp: () => <>{many(12, (i) => bareTree(i * 54 + between(-14, 14), HORIZON + 6, between(52, 86), i % 2 ? look.far : look.near, `b${i}`))}
      {many(6, (i) => pool(between(30, W - 30), between(HORIZON + 22, H - 16), between(34, 74), "#33513f", `p${i}`))}{tufts(30, "t")}</>,
    shore: () => <><rect x="0" y={HORIZON - 26} width={W} height="42" fill={look.far} />
      {many(9, (i) => <path key={`w${i}`} stroke="#dff1fa" strokeWidth="1.6" opacity=".55" fill="none" d={`M${between(0, 540)} ${between(HORIZON - 20, HORIZON + 10)}q8-5 16 0t16 0`} />)}
      <path fill="#dff1fa" opacity=".7" d={`M0 ${HORIZON + 14}q50-8 100 0t100 0 100 0 100 0 100 0 100 0v5q-50-8-100 0t-100 0-100 0-100 0-100 0-100 0z`} />
      {many(6, (i) => rock(between(20, W - 20), between(HORIZON + 30, H - 10), between(5, 13), `r${i}`, "#8c8577"))}</>,
    ship: () => <><rect x="0" y={HORIZON - 34} width={W} height="40" fill={look.far} />
      <rect x="0" y={HORIZON - 12} width={W} height="7" fill={look.near} />{many(21, (i) => <rect key={`p${i}`} x={i * 30} y={HORIZON - 12} width="4" height="16" fill={look.near} />)}
      <rect x={W * 0.5 - 8} y="0" width="16" height={HORIZON + 24} fill={look.near} /><path d={`M${W * 0.5} 6L${W * 0.78} ${HORIZON - 12}M${W * 0.5} 6L${W * 0.22} ${HORIZON - 12}`} stroke={look.near} strokeWidth="2" />
      {slabs(9, "s")}</>,
    graveyard: () => <><circle cx={between(90, 500)} cy="28" r="15" fill="#e8e6d6" opacity=".9" />{hills(30, look.far, "h")}
      {many(5, (i) => bareTree(i * 130 + between(-20, 40), HORIZON + 6, between(56, 88), look.near, `b${i}`))}
      {many(12, (i) => tombstone(i * 50 + between(10, 36), HORIZON + 12 + (i % 3) * 7, between(13, 20), `t${i}`))}{tufts(20, "g")}</>,
    town: () => <>{many(9, (i) => house(i * 68 - between(4, 14), between(56, 80), between(34, 56), `h${i}`))}
      {many(64, (i) => <ellipse key={`c${i}`} cx={between(0, W)} cy={between(HORIZON + 10, H)} rx={between(5, 10)} ry={between(2, 3.6)} fill="#000" opacity=".12" />)}
      {many(2, (i) => <g key={`k${i}`} fill="#5b4330"><rect x={i ? W - 48 : 16} y={HORIZON + 8} width="24" height="20" rx="3" /><rect x={i ? W - 50 : 14} y={HORIZON + 14} width="28" height="3" fill="#2f2219" /></g>)}</>,
    tavern: () => <>{many(7, (i) => <rect key={`b${i}`} x={i * 98 - 4} y="0" width="11" height={HORIZON} fill={look.far} />)}<rect x="0" y="0" width={W} height="9" fill={look.near} />
      {many(3, (i) => <g key={`w${i}`}><rect x={90 + i * 196} y="24" width="42" height="36" fill="#ffd27a" opacity=".8" /><path stroke={look.near} strokeWidth="3" d={`M${111 + i * 196} 24v36M${90 + i * 196} 42h42`} /></g>)}
      {slabs(8, "s")}{[60, 300, 540].map((x) => flame(x, 34, `l${x}`))}
      {many(3, (i) => <g key={`t${i}`}><ellipse cx={60 + i * 240} cy={HORIZON + 22} rx="32" ry="9" fill={look.near} /><ellipse cx={60 + i * 240} cy={HORIZON + 18} rx="32" ry="9" fill={look.detail} /><rect x={54 + i * 240} y={HORIZON + 8} width="6" height="9" fill="#d9b26a" /></g>)}</>,
    castle: () => <>{bricks()}{slabs(9, "s")}{[70, 210, 390, 530].map((x) => pillar(x, `p${x}`))}
      {[140, 300, 460].map((x) => <path key={x} fill={x === 300 ? "#8c3b4a" : "#4a5c94"} d={`M${x - 15} 12h30v48l-15-10-15 10z`} />)}{[70, 530].map((x) => flame(x, 48, `f${x}`))}</>,
    dungeon: () => <>{bricks()}{[120, 300, 480].map((x) => arch(x, `a${x}`))}{slabs(9, "s")}{[210, 390].map((x) => flame(x, 46, `f${x}`))}
      {many(4, (i) => rock(between(20, W - 20), between(HORIZON + 20, H - 10), between(4, 9), `r${i}`))}
      {many(5, (i) => <path key={`c${i}`} stroke="#000" strokeOpacity=".3" fill="none" d={`M${between(20, 560)} ${between(HORIZON + 14, H - 20)}l12 5 6 9 14 3`} />)}</>,
    crypt: () => <>{bricks()}{[90, 300, 510].map((x) => arch(x, `a${x}`))}{slabs(9, "s")}
      {[195, 405].map((x) => <g key={x}><rect x={x - 34} y={HORIZON - 4} width="68" height="18" rx="2" fill={look.detail} /><rect x={x - 38} y={HORIZON - 9} width="76" height="8" rx="2" fill="#7d9187" /></g>)}{[90, 510].map((x) => flame(x, 60, `f${x}`))}</>,
    cave: () => <><path fill={look.near} d={`M0 0H${W}V30${many(12, (i) => `L${W - i * 50 - 25} ${30 + between(8, 46)}L${W - i * 50 - 50} 26`).join("")}z`} />
      {many(8, (i) => <path key={`g${i}`} fill={look.far} d={`M${i * 78 + between(-10, 10)} ${HORIZON + 6}l14-${between(20, 48)} 15 ${between(24, 46)}z`} />)}
      {many(3, (i) => pool(between(60, W - 60), between(HORIZON + 26, H - 18), between(28, 58), "#2f5566", `p${i}`))}
      {many(9, (i) => rock(between(10, W - 10), between(HORIZON + 14, H - 6), between(6, 15), `r${i}`))}
      {many(6, (i) => <path key={`m${i}`} fill="#7ee0d2" opacity=".85" d={`M${between(20, 570)} ${HORIZON + between(0, 14)}l3-9 3 9zm6 0l2.5-6 2.5 6z`} />)}</>,
    fire: () => <>{peaks(80, look.far, "p1", "#ff8a3c")}{peaks(40, look.near, "p2")}
      {many(8, (i) => <path key={`l${i}`} stroke={look.detail} strokeWidth={between(2, 4.5)} strokeLinecap="round" fill="none" className="battle-flicker" d={`M${between(0, 540)} ${between(HORIZON + 12, H - 14)}l${between(12, 26)} ${between(2, 10)} ${between(8, 20)}-${between(2, 8)} ${between(14, 30)} ${between(3, 12)}`} />)}
      {many(6, (i) => rock(between(10, W - 10), between(HORIZON + 16, H - 8), between(7, 16), `r${i}`, "#4e2a28"))}</>,
    deep: () => <>{many(5, (i) => <path key={`l${i}`} fill="#d8fbff" opacity=".08" d={`M${60 + i * 120} 0h${between(20, 44)}l${between(30, 70)} ${H}h-${between(70, 120)}z`} />)}
      {hills(52, look.far, "h1")}{hills(26, look.near, "h2")}
      {many(18, (i) => { const x = i * 34 + between(-10, 10), tall = between(34, 92), sway = between(5, 13), y = HORIZON + between(4, 40);
        return <path key={`k${i}`} stroke={i % 3 ? look.detail : "#2c7a68"} strokeWidth={between(3, 6)} strokeLinecap="round" fill="none" opacity=".85" className="battle-sway"
          d={`M${x} ${y}q${sway}-${tall * 0.25} 0-${tall * 0.5}t0-${tall * 0.5}`} />; })}
      {many(5, (i) => <path key={`c${i}`} stroke={["#e07a6a", "#d9a05b", "#b06ac0"][i % 3]} strokeWidth="4" strokeLinecap="round" fill="none" opacity=".9"
        d={`M${between(20, W - 20)} ${between(HORIZON + 30, H - 10)}v-14m0 6l-8-9m8 4l8-10m-8 5l-3-12`} />)}
      {many(7, (i) => rock(between(10, W - 10), between(HORIZON + 24, H - 8), between(6, 15), `r${i}`, "#5b7a80"))}
      {many(26, (i) => <circle key={`b${i}`} cx={between(10, W - 10)} cy={between(8, H - 30)} r={between(1.4, 4.6)} fill="none" stroke="#e5fbff" strokeWidth="1.1" opacity=".6" />)}
      {many(6, (i) => { const x = between(30, W - 30), y = between(16, HORIZON - 8); return <path key={`f${i}`} fill="#f4c46a" opacity=".8" d={`M${x} ${y}q7-6 14 0q-7 6-14 0zm0 0l-6-4v8z`} />; })}</>,
    library: () => <>{many(6, (shelf) => <g key={`s${shelf}`}><rect x={shelf * 102 + 4} y="6" width="90" height={HORIZON - 4} fill={look.near} />
      {many(3, (row) => <g key={row}><rect x={shelf * 102 + 9} y={12 + row * 27} width="80" height="23" fill={look.far} />
        {many(11, (book) => { const tall = between(13, 21); return <rect key={book} x={shelf * 102 + 11 + book * 7} y={35 + row * 27 - tall} width={between(4, 6.4)} height={tall}
          fill={["#8c3b3b", "#3f5f83", "#5a7a4a", "#a5813f", "#6b4a7a", "#7a5a43"][Math.floor(between(0, 6))]} />; })}</g>)}</g>)}
      {slabs(8, "s")}<ellipse cx={W / 2} cy={HORIZON + 88} rx="190" ry="44" fill="#7a2f3a" opacity=".55" /><ellipse cx={W / 2} cy={HORIZON + 88} rx="164" ry="35" fill="none" stroke="#d9b26a" strokeWidth="2" opacity=".5" />
      {[100, 508].map((x) => flame(x, 58, `f${x}`))}
      {many(5, (i) => <rect key={`p${i}`} x={between(20, W - 40)} y={between(HORIZON + 16, H - 14)} width="13" height="9" fill="#efe3c4" opacity=".75" transform={`rotate(${between(-25, 25)} ${W / 2} ${H})`} />)}</>,
    sky: () => <><circle cx={between(120, 480)} cy="26" r="17" fill="#fff7d6" opacity=".95" />
      {many(9, (i) => <g key={`c${i}`} fill={i % 2 ? look.far : look.near} opacity=".9">{many(4, (n) => <ellipse key={n} cx={i * 74 + n * 20 - 20} cy={HORIZON - 4 - (n % 2) * 9} rx={between(20, 34)} ry={between(10, 18)} />)}</g>)}
      {many(14, (i) => <ellipse key={`d${i}`} cx={between(0, W)} cy={between(HORIZON + 14, H)} rx={between(40, 100)} ry={between(5, 11)} fill={look.detail} opacity=".6" />)}
      {many(4, (i) => { const x = between(40, W - 40), y = between(14, 60); return <path key={`v${i}`} stroke="#3b5479" strokeWidth="1.6" fill="none" d={`M${x} ${y}q5-6 9 0q5-6 9 0`} />; })}</>,
    pit: () => <>{many(3, (row) => <g key={`c${row}`}><rect x="0" y={10 + row * 22} width={W} height="24" fill={row % 2 ? "#241820" : look.far} />
        {many(27 + row, (seat) => { const x = seat * (W / (26 + row)) + between(-6, 6), y = 25 + row * 22 - between(0, 5), size = 5.4 + row * 0.9, up = random() > 0.8;
          return <g key={seat} fill={["#8c5a5f", "#5d6d8a", "#6f7d56", "#a07a48", "#76587f", "#4f6f70"][Math.floor(between(0, 6))]} opacity={0.6 + row * 0.16}>
            <path d={`M${x - size * 1.5} ${y + 17}q0-12 ${size * 1.5}-12t${size * 1.5} 12z`} /><circle cx={x} cy={y} r={size} fill={["#caa07c", "#8f6a4c", "#e0bd9a", "#7d8f62"][Math.floor(between(0, 4))]} />
            {up && <path d={`M${x + size} ${y + 7}l${size * 0.8}-${size * 2.8}`} stroke="#caa07c" strokeWidth="3" strokeLinecap="round" />}</g>; })}</g>)}
      <rect x="0" y={HORIZON - 17} width={W} height="22" fill={look.near} />{many(26, (i) => <line key={`p${i}`} x1={i * 24} x2={i * 24} y1={HORIZON - 17} y2={HORIZON + 5} stroke="#000" strokeOpacity=".35" />)}
      <rect x="0" y={HORIZON - 19} width={W} height="4" fill="#7a5130" />
      <ellipse cx={W / 2} cy={HORIZON + 84} rx="268" ry="66" fill="none" stroke={look.detail} strokeWidth="5" opacity=".45" />
      {many(26, (i) => <path key={`r${i}`} stroke="#6d4a24" strokeOpacity=".35" strokeWidth="2" strokeLinecap="round" fill="none" d={`M${between(20, W - 50)} ${between(HORIZON + 16, H - 8)}q${between(8, 18)}-4 ${between(20, 36)} 0`} />)}
      {[84, 300, 516].map((x) => <g key={`l${x}`}><path stroke="#6b4a2b" strokeWidth="2" d={`M${x} 0v16`} />{flame(x, 26, `f${x}`)}</g>)}</>
  };

  return (
    <svg className="battle-ground" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`sky-${theme}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={look.sky[0]} /><stop offset="1" stopColor={look.sky[1]} /></linearGradient>
        <linearGradient id={`ground-${theme}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={look.ground[0]} /><stop offset="1" stopColor={look.ground[1]} /></linearGradient>
        <radialGradient id={lit}><stop offset="0" stopColor="#ffb85c" stopOpacity=".55" /><stop offset="1" stopColor="#ffb85c" stopOpacity="0" /></radialGradient>
        <radialGradient id="battle-edge" cx=".5" cy=".55" r=".75"><stop offset=".55" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity=".5" /></radialGradient>
      </defs>
      <rect width={W} height={HORIZON + 2} fill={`url(#sky-${theme})`} />
      <rect y={HORIZON} width={W} height={H - HORIZON} fill={`url(#ground-${theme})`} />
      {paint[theme]()}
      {WALLED.has(theme) && <rect y={HORIZON} width={W} height="10" fill="#000" opacity=".22" />}
      {dark > 0 && <rect width={W} height={H} fill={dark > 0.3 ? "#060a24" : "#2a1430"} opacity={dark} />}
      {(weather === "rain" || weather === "storm") && <g className="battle-rain" stroke="#cfe3ff" strokeWidth="1.2" opacity=".42">
        {many(weather === "storm" ? 80 : 48, (i) => { const x = between(-20, W + 40), y = between(-H, H); return <line key={i} x1={x} y1={y} x2={x - 6} y2={y + 17} />; })}</g>}
      {weather === "snow" && <g className="battle-snow" fill="#fff" opacity=".8">{many(60, (i) => <circle key={i} cx={between(0, W)} cy={between(-H, H)} r={between(1, 2.4)} />)}</g>}
      {weather === "fog" && <g fill="#dfe6ee" opacity=".22" className="battle-fog">{many(6, (i) => <ellipse key={i} cx={between(0, W)} cy={between(70, H - 20)} rx={between(110, 210)} ry={between(14, 26)} />)}</g>}
      <rect width={W} height={H} fill="url(#battle-edge)" />
    </svg>
  );
});
