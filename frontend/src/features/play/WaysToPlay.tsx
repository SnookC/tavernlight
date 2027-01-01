import { BookOpen, Drama, Flame, LayoutDashboard, Mic, X } from "lucide-react";
import { useState } from "react";
import { Dialog } from "../../components/Dialog";
import type { WayControls } from "../../hooks/useWay";
import { WAYS, type WayKey } from "../../lib/ways";

const ICONS: Record<WayKey, typeof Mic> = { whole: LayoutDashboard, aloud: Mic, storybook: BookOpen, table: Drama };

/** The same game in another light. `onChosen` turns on what goes with it: sounds, a voice, the whole screen. */
export function WaysButton({ ways, onChosen, oneLife, hero = "your hero", onVow }: {
  ways: WayControls; onChosen: (way: WayKey) => void;
  oneLife?: { vowed: boolean; may: boolean; days: number }; hero?: string; onVow?: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const now = WAYS.find((one) => one.key === ways.way)!;
  const Icon = ICONS[ways.way];
  return <>
    <button type="button" className="secondary" onClick={() => setOpen(true)} title={`Ways to play: ${now.name}`}><Icon size={16} aria-hidden="true" /> <span>Ways to play</span></button>
    {open && <Dialog titleId="ways-title" onClose={() => setOpen(false)} className="ways-dialog">
      <header><h2 id="ways-title">Ways to play</h2><button type="button" className="icon-button" aria-label="Close" onClick={() => setOpen(false)}><X size={18} aria-hidden="true" /></button></header>
      <p>It&rsquo;s the same story and the same rules. Only how you sit at the table is different, and you can change it in the middle of a scene.</p>
      <div className="ways">{WAYS.map((one) => {
        const Mark = ICONS[one.key];
        return <button type="button" key={one.key} className={one.key === ways.way ? "way chosen" : "way"} aria-pressed={one.key === ways.way}
          onClick={() => { ways.choose({ way: one.key }); setOpen(false); onChosen(one.key); }}>
          <Mark size={24} aria-hidden="true" /><strong>{one.name}</strong><span>{one.told}</span><small>{one.does}</small></button>;
      })}</div>
      <fieldset className="way-words"><legend>In whose words</legend>
        {([["you", "“You open the door.”", "As it's told at a table"], ["i", "“I open the door.”", "As in a diary"]] as const).map(([key, shown, told]) => <label key={key}>
          <input type="radio" name="way-words" checked={ways.words === key} onChange={() => ways.choose({ words: key })} /><span><strong>{shown}</strong><small>{told}</small></span></label>)}
      </fieldset>
      {oneLife?.vowed ? <p className="one-life"><Flame size={18} aria-hidden="true" /> <span><strong>One life.</strong> Day {oneLife.days}. {hero} is still here.</span></p>
        : oneLife?.may && onVow && <div className="one-life"><Flame size={18} aria-hidden="true" /><span><strong>One life</strong> No moves taken back and no scene told again. When {hero} dies, the story&rsquo;s over, and it gets
          its last page. The vow belongs to the first level, and nobody can take it back.</span>
          <button type="button" className="secondary" onClick={() => { if (window.confirm(`One life for ${hero}? This can't be undone.`)) void onVow(); }}>Take the vow</button></div>}
    </Dialog>}
  </>;
}
