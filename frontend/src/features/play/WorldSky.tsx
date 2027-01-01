/** What each of the other worlds looks like, seen through its door. */

const many = (count: number, spread: number, seed: number) => Array.from({ length: count }, (_, index) => ({ x: (index * 137.5 + seed * 61) % 1000, y: (index * 71.3 + seed * 29) % spread, r: 1 + ((index * 7 + seed) % 5) / 2 }));

function Meadow() {
  return <>
    <rect width="1000" height="220" fill="#1f3a3d" /><rect width="1000" height="220" fill="url(#world-glow)" />
    <circle cx="760" cy="70" r="42" fill="#fbe7b0" /><circle cx="760" cy="70" r="62" fill="#fbe7b0" opacity=".16" />
    {[60, 210, 340, 520, 660, 880].map((x, index) => <g key={x} transform={`translate(${x} 200)`}><path d={`M0 0C-14-50 ${index % 2 ? 26 : -26}-90 0-${130 + index * 8 % 40}`} stroke="#2b1c33" strokeWidth="15" fill="none" strokeLinecap="round" /><circle cy={-130 - index * 8 % 40} r="46" fill={["#d4679a", "#5fb0a2", "#c98bd8"][index % 3]} opacity=".85" /><circle cx="26" cy={-112 - index * 8 % 40} r="30" fill={["#e48fb5", "#7ecabb", "#dca8e8"][index % 3]} opacity=".8" /></g>)}
    <path d="M0 184Q160 158 330 182T680 178T1000 186V220H0z" fill="#3c6b3f" />
    {many(26, 150, 3).map((one, index) => <circle key={index} cx={one.x} cy={one.y + 40} r={one.r + .6} fill="#ffe9a8" />)}
    {[420, 470, 500].map((x, index) => <g key={x} transform={`translate(${x} ${192 + index * 3})`}><path d="M0 0V-12" stroke="#f4ead2" strokeWidth="5" /><path d="M-13-11Q0-28 13-11z" fill="#d6453f" /><circle cx="-4" cy="-16" r="2" fill="#fff" /><circle cx="5" cy="-15" r="1.6" fill="#fff" /></g>)}
  </>;
}
function Street() {
  return <>
    <rect width="1000" height="220" fill="#3a3c42" /><circle cx="210" cy="56" r="26" fill="#6b6d74" />
    {[0, 130, 250, 390, 520, 660, 790, 910].map((x, index) => <g key={x} transform={`translate(${x} 196)`}><path d={`M0 0V-${78 + index * 23 % 60}L55-${112 + index * 23 % 60} 110-${78 + index * 23 % 60}V0z`} fill={index % 2 ? "#24262b" : "#2b2d33"} /><rect x="24" y="-56" width="16" height="22" fill={index === 5 ? "#f2cf7a" : "#3d4047"} /><rect x="66" y="-56" width="16" height="22" fill="#3d4047" /></g>)}
    <rect y="194" width="1000" height="26" fill="#1c1d21" />
    {[100, 330, 560, 850].map((x, index) => <g key={x} transform={`translate(${x} 196)`}><path d="M0 0V-62M-9-62H9" stroke="#55575e" strokeWidth="5" /><circle cy="-70" r="9" fill={index === 3 ? "#f2cf7a" : "#4a4c53"} /></g>)}
    <g transform="translate(790 196)" stroke="#8a8c93" strokeWidth="4" fill="none" strokeLinecap="round"><circle cy="-34" r="6" fill="#8a8c93" /><path d="M0-27V-9M0-9L-6 6M0-9L7 6M0-22L14-26M14-4V-62" /></g>
  </>;
}
function Gears() {
  const wheel = (x: number, y: number, r: number, teeth: number, color: string) => <g key={`${x}`} transform={`translate(${x} ${y})`}><g className="world-wheel" style={{ animationDuration: `${r / 2}s` }}>{Array.from({ length: teeth }, (_, index) => <rect key={index} x={-r * .1} y={-r * 1.14} width={r * .2} height={r * .3} fill={color} transform={`rotate(${index * 360 / teeth})`} />)}<circle r={r} fill={color} /><circle r={r * .62} fill="#2c2015" /><path d={`M${-r * .9} 0H${r * .9}M0 ${-r * .9}V${r * .9}`} stroke={color} strokeWidth={r * .14} /><circle r={r * .18} fill={color} /></g></g>;
  return <><rect width="1000" height="220" fill="#2c2015" />{wheel(130, 130, 108, 18, "#a87531")}{wheel(318, 70, 62, 12, "#c99a4b")}{wheel(470, 168, 84, 16, "#8a5c26")}{wheel(640, 78, 70, 14, "#b98539")}{wheel(800, 160, 92, 16, "#a06d2c")}{wheel(944, 54, 56, 11, "#d2a65a")}</>;
}
function Hall() {
  return <>
    <rect width="1000" height="220" fill="#3a1d12" /><path d="M0 0H1000V34L500 4 0 34z" fill="#1f0f09" />
    {[90, 290, 490, 690, 890].map((x) => <g key={x}><rect x={x} y="22" width="22" height="180" fill="#5a2f1a" /><path d={`M${x - 16} 72h54`} stroke="#8c4a26" strokeWidth="6" /><circle cx={x + 11} cy="66" r="10" fill="#ffc35a" /><circle cx={x + 11} cy="66" r="26" fill="#ffc35a" opacity=".2" /></g>)}
    {[190, 390, 590, 790].map((x, index) => <g key={x} transform={`translate(${x} 78)`}><circle r="24" fill={["#8c2f1b", "#2f5d7a", "#6b7f2a", "#7a3a6b"][index]} stroke="#d9a441" strokeWidth="5" /><circle r="6" fill="#d9a441" /></g>)}
    <rect y="168" width="1000" height="12" fill="#a8693a" /><rect y="180" width="1000" height="40" fill="#241109" />
    {many(17, 1, 2).map((one, index) => <g key={index} transform={`translate(${30 + index * 58} 168)`}><circle cy="-22" r="9" fill="#e0b088" /><path d="M-14 0Q-12-16 0-16T14 0z" fill={["#8c2f1b", "#39617c", "#7f8f3a", "#8a5c26"][index % 4]} />{index % 3 === 0 && <path d="M12-4L24-34" stroke="#e0b088" strokeWidth="5" strokeLinecap="round" />}{index % 3 === 0 && <path d="M18-48h13v13h-13z" fill="#d9a441" />}</g>)}
  </>;
}
function Desks() {
  return <>
    <rect width="1000" height="220" fill="#4a0f16" /><path d="M500 30L0 220H1000z" fill="#6d1a22" /><path d="M500 30L380 220H620z" fill="#8f2630" />
    {[0, 1, 2, 3].map((row) => [-1, 1].map((side) => { const size = .5 + row * .32, x = 500 + side * (110 + row * 108), y = 92 + row * 36; return <g key={`${row}${side}`} transform={`translate(${x} ${y}) scale(${size})`}><path d="M-40 0H40V-22H-40z" fill="#2a0a0d" /><path d="M-46-22H46V-28H-46z" fill="#3d1014" /><circle cy="-48" r="11" fill="#d98c76" /><path d="M-9-56l-5-12 9 6M9-56l5-12-9 6" fill="#d98c76" /><path d="M-17-28Q-14-38 0-38T17-28z" fill="#1a1a22" /><path d="M22-28v-16" stroke="#ffd98a" strokeWidth="3" /><path d="M14-50h16l-4 9h-8z" fill="#5fae7c" /></g>; }))}
    <rect x="478" y="34" width="44" height="58" rx="3" fill="#d9a441" /><rect x="484" y="40" width="32" height="52" fill="#25070a" />
  </>;
}
function Fish() {
  const fish = (x: number, y: number, size: number, turn: number, color: string) => <g key={`${x}-${y}`} transform={`translate(${x} ${y}) rotate(${turn}) scale(${size})`}><path d="M-26 0Q0-20 22 0Q0 20-26 0zM22 0L38-12V12z" fill={color} /><circle cx="-13" cy="-3" r="3" fill="#14141c" /></g>;
  return <>
    <rect width="1000" height="220" fill="#2b2350" />
    {["#4a2f7a", "#2f6a7a", "#7a2f5d", "#6a7a2f"].map((color, index) => <path key={color} d={`M${-60 + index * 260} ${40 + index * 30}q130-90 240 10t260 20`} stroke={color} strokeWidth={46 - index * 6} fill="none" opacity=".55" strokeLinecap="round" />)}
    {[[90, 180, 1.1, 8, "#f38ba8"], [230, 150, .9, -24, "#94e2d5"], [360, 190, 1.3, 190, "#f9e2af"], [520, 170, 1, 14, "#89b4fa"], [660, 196, 1.2, -10, "#fab387"], [790, 158, .8, 150, "#a6e3a1"], [920, 186, 1.1, 6, "#cba6f7"]].map(([x, y, size, turn, color]) => fish(x as number, y as number, size as number, turn as number, color as string))}
    <g transform="translate(450 84) rotate(-14)"><path d="M-28 30V-8L0-34 28-8V30z" fill="#f4ead2" stroke="#14141c" strokeWidth="4" /><rect x="-8" y="6" width="16" height="24" fill="#8c2f1b" /></g>
    <g transform="translate(700 64) rotate(200)"><path d="M0 0V-20" stroke="#8c5a2b" strokeWidth="7" /><circle cy="-38" r="25" fill="#6f9a4a" /></g>
    <g transform="translate(180 62)"><path d="M0-34V34M-34 0H34" stroke="#f9e2af" strokeWidth="5" /><circle r="22" fill="none" stroke="#f9e2af" strokeWidth="5" /></g>
  </>;
}
function Towers() {
  return <>
    <rect width="1000" height="220" fill="#7a230d" /><rect y="90" width="1000" height="130" fill="#c4501a" opacity=".55" /><circle cx="500" cy="196" r="120" fill="#ffb347" opacity=".5" />
    {[40, 130, 220, 330, 430, 560, 660, 760, 850, 940].map((x, index) => { const tall = 78 + index * 47 % 86; return <g key={x} transform={`translate(${x} 206)`}><path d={`M-17 0L-11-${tall}H11L17 0z`} fill={index % 2 ? "#3d1207" : "#4d1a0a"} /><path d={`M-22-${tall}Q-20-${tall + 30} 0-${tall + 46}Q20-${tall + 30} 22-${tall}z`} fill={index % 3 ? "#d9a441" : "#e8c169"} /><path d={`M0-${tall + 46}v-14`} stroke="#e8c169" strokeWidth="3" /><rect x="-4" y={-tall + 18} width="8" height="15" rx="4" fill="#ffd98a" /></g>; })}
    <rect y="204" width="1000" height="16" fill="#2b0c05" />
    {many(22, 90, 5).map((one, index) => <path key={index} d={`M${one.x} ${one.y + 20}q5-9 0-16q-8 9 0 16`} fill="#ffc35a" opacity=".8" />)}
  </>;
}
function Stars() {
  return <>
    <rect width="1000" height="220" fill="#1a1f33" /><path d="M0 150Q250 60 500 130T1000 70V150Q750 190 500 168T0 210z" fill="#aab6d3" opacity=".28" /><path d="M0 120Q300 40 560 110T1000 40" stroke="#dfe6f7" strokeWidth="3" fill="none" opacity=".5" />
    {many(60, 210, 1).map((one, index) => <circle key={index} cx={one.x} cy={one.y + 5} r={one.r} fill="#eef2ff" opacity={.5 + index % 3 * .25} />)}
    <g transform="translate(250 150) rotate(-8)" fill="#7d89a8"><path d="M-150 30Q-120-26-46-24Q-10-60 40-38L60-8Q120-20 168 22Q60 52-150 30z" /><path d="M8-40q16-14 30 0" fill="none" stroke="#4c5673" strokeWidth="4" /></g>
    {[196, 214, 236].map((x, index) => <path key={x} d={`M${x} ${120 - index * 4}v-10l8-8 8 8v10z`} fill="#f6ead0" />)}
    <g transform="translate(790 120)"><path d="M-50 20H40L54 0" stroke="#f6ead0" strokeWidth="6" fill="none" strokeLinecap="round" /><circle cx="-12" cy="-18" r="8" fill="#f6ead0" /><path d="M-12-10V12L10 16M-10 0L20-6L74-46" stroke="#f6ead0" strokeWidth="5" fill="none" strokeLinecap="round" strokeLinejoin="round" /><path d="M74-46V60" stroke="#cdd6f4" strokeWidth="1.6" /><circle cx="74" cy="64" r="5" fill="#f9e2af" /><path d="M-44 20V4H-30V20z" fill="#d9a441" /></g>
  </>;
}
const SKIES: Record<string, () => React.JSX.Element> = { meadow: Meadow, street: Street, gears: Gears, hall: Hall, desks: Desks, fish: Fish, towers: Towers, stars: Stars };

export function WorldSky({ sky, label, small = false }: { sky: string; label: string; small?: boolean }) {
  const Sky = SKIES[sky] ?? Stars;
  return (
    <svg className={small ? "world-sky world-sky-small" : "world-sky"} viewBox="0 0 1000 220" preserveAspectRatio="xMidYMid slice" role="img" aria-label={label}>
      <defs><radialGradient id="world-glow" cx=".76" cy=".3" r=".7"><stop offset="0" stopColor="#f6c9d8" stopOpacity=".55" /><stop offset="1" stopColor="#1f3a3d" stopOpacity="0" /></radialGradient></defs>
      <Sky />
    </svg>
  );
}
