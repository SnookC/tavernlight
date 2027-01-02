import { CircleStop, Download, GraduationCap, MoonStar } from "lucide-react";
import type { RehearsalControls } from "../../hooks/useRehearsal";
import { useState } from "react";
import type { RehearsalView, ScenePair } from "../../types";
import { AuditionPanel } from "./Audition";
import { RehearsalShelf } from "./RehearsalShelf";

const LENGTHS = [{ minutes: 30, label: "Half an hour" }, { minutes: 120, label: "Two hours" }, { minutes: 480, label: "All night" }];

export function timeLeft(minutes: number): string {
  if (minutes < 2) return "nearly done";
  if (minutes < 90) return `${minutes} minutes left`;
  return `about ${Math.round(minutes / 30) / 2} hours left`;
}

function Mistakes({ title, scenes, wrong }: { title: string; scenes: number; wrong: [string, number][] }) {
  if (!scenes) return null;
  return <div className="rehearsal-mistakes"><h4>{title}</h4>
    {wrong.length ? <ul>{wrong.slice(0, 6).map(([name, times]) => <li key={name}>
      <span>{name}</span><span className="rehearsal-bar" aria-hidden="true"><i style={{ width: `${Math.max(2, Math.min(100, (times / scenes) * 100))}%` }} /></span>
      <small>{times} of {scenes}</small></li>)}</ul> : <p className="hint">None in {scenes} scenes.</p>}
  </div>;
}

function Lessons({ lessons: all, onSet }: { lessons: RehearsalView["lessons"]; onSet: (number: number, on: boolean) => void }) {
  const lessons = all.filter((one) => one.proved), hopeful = all.filter((one) => !one.proved);
  return <>{hopeful.length > 0 && <div className="rehearsal-lessons"><h4>Helped once</h4>
    <p className="hint">That can be luck. These are used only when they help a second time, on other scenes.</p>
    <ul>{hopeful.map((one) => <li key={one.number}><span>{one.text}</span></li>)}</ul></div>}{lessons.length > 0 && <div className="rehearsal-lessons"><h4>What it has learned</h4><ul>{lessons.map((one) => <li key={one.number}>
    <label><input type="checkbox" checked={one.on} onChange={(event) => onSet(one.number, event.target.checked)} />
      <span><strong>{one.text}</strong><small>{one.name}: {one.numbers ?? `${one.before} of ${one.of} scenes before, ${one.after} after`}{one.own && " · its own idea"}</small></span></label>
  </li>)}</ul></div>}</>;
}

const TOLD_BY = "Told by ";  // a pair from an audition
const often = (times: number): string => ["never", "once", "twice"][times] ?? `${times} times`;

type Judging = { view: RehearsalView; onJudge: RehearsalControls["judge"] };

/** The same scene in two ways. Which is which comes out only after you've chosen. */
function Compare({ view, onJudge }: Judging) {
  const [read, setRead] = useState<ScenePair | null>(null);
  const waiting = view.pairs ?? [], judged = view.judged ?? [];
  const revealed = read && view.revealed?.number === read.number ? view.revealed : null;
  const pair = revealed ? read : waiting[0];
  const told = revealed?.way.startsWith(TOLD_BY) ? revealed.way.slice(TOLD_BY.length) : "";
  if (!pair && !judged.length) return null;
  const judge = (better: "a" | "b" | "same") => { if (pair) { setRead(pair); void onJudge(pair.number, better); } };
  return <div className="rehearsal-compare"><h4>Which one reads better?</h4>
    {pair ? <>
      <p className="hint">One scene, told twice: once as your storyteller does by itself, and once with something that it has learned. Often they begin alike, and then they part. The game can count mistakes, but only you can say what&rsquo;s good.</p>
      <p>You did: <q>{pair.action}</q></p>
      <div className="rehearsal-both">{(["a", "b"] as const).map((side) => <section key={side} aria-label={`Scene ${side.toUpperCase()}`}>
        <h5>{side.toUpperCase()}{revealed && <small>{told ? revealed.changed === side ? told : "Your storyteller" : revealed.changed === side ? "With what it has learned" : "By itself"}</small>}</h5>
        {pair[side].split(/\n+/).filter(Boolean).map((part, index) => <p key={index}>{part}</p>)}</section>)}</div>
      {revealed ? <div className="rehearsal-revealed" role="status">
        {told ? <p>This was an audition: the other one is <strong>{told}</strong>.</p> : <p>What it has learned here: <strong>{revealed.way}</strong></p>}
        {revealed.taken.length > 0 && <p>Taken back before you&rsquo;d have seen it: <q>{revealed.taken.join(" … ")}</q></p>}
        {waiting.length > 0 && <button type="button" className="secondary" onClick={() => setRead(null)}>Next pair</button>}
      </div> : <div className="rehearsal-lengths" role="group" aria-label="Your choice">
        <button type="button" className="secondary" onClick={() => judge("a")}>A is better</button>
        <button type="button" className="secondary" onClick={() => judge("b")}>B is better</button>
        <button type="button" className="secondary" onClick={() => judge("same")}>No difference</button>
      </div>}
    </> : <p className="hint">You&rsquo;ve read them all. The next rehearsal writes new ones.</p>}
    {judged.map((one) => one.way.startsWith(TOLD_BY) ? <p key={one.way} className="hint">So far you liked {one.way.slice(TOLD_BY.length)} better {often(one.changed)}, and your own storyteller {often(one.plain)}.{one.same > 0 && ` There was no difference ${often(one.same)}.`}</p>
      : <p key={one.way} className="hint">{one.way} So far you liked the scene with it better {often(one.changed)}, and the one without it {often(one.plain)}.{one.same > 0 && ` There was no difference ${often(one.same)}.`}
      {one.plain >= 4 && one.plain >= 2 * one.changed && " It seems to do more harm than good: you can turn it off under “What it has learned”."}</p>)}
  </div>;
}

/** The storyteller practises on a copy of the game, and learns from its own mistakes. */
export function RehearsalPanel({ rehearsal }: { rehearsal: RehearsalControls }) {
  const { view, error } = rehearsal;
  if (!view) return null;
  const done = view.began && !view.running;
  const found = view.began ? view.findings.length : view.last?.findings ?? 0;
  return <section className="settings-section rehearsal" aria-labelledby="rehearsal-title">
    <div><h3 id="rehearsal-title"><GraduationCap size={18} aria-hidden="true" /> Rehearsals</h3>
      <p>Your storyteller can practice while you&rsquo;re away. It plays evenings with made-up heroes on a copy of the game, counts its mistakes, and tries out what helps
        against them. What helps twice, it remembers. Your own adventures are never touched, and if you play in the meantime, or another game needs the graphics card, it waits.</p></div>
    {view.running ? <div className="rehearsal-now">
      <p role="status"><strong>{view.doing || "Rehearsing"}</strong><span>{timeLeft(view.left)}</span></p>
      <p className="hint">{view.evenings} evenings, {view.turns} turns, {view.learned.length} learned so far. Leave the game open. The PC stays awake, and the screen may go dark.</p>
      <button type="button" className="secondary" onClick={() => void rehearsal.stop()}><CircleStop size={15} aria-hidden="true" /> Stop</button>
    </div> : <div className="rehearsal-lengths" role="group" aria-label="Rehearse for how long">
      {LENGTHS.map((one) => <button type="button" className="secondary" key={one.minutes} onClick={() => void rehearsal.start(one.minutes)}>
        {one.minutes === 480 && <MoonStar size={15} aria-hidden="true" />} {one.label}</button>)}
    </div>}
    {error && <p className="error" role="alert">{error}</p>}
    {done && <p>{view.ended} {view.evenings} evenings and {view.turns} turns. {view.learned.length ? `It learned ${view.learned.length === 1 ? "one thing" : `${view.learned.length} things`}.` : "Nothing new that helps was found this time."}{view.jobs_taken ? ` It took ${view.jobs_taken === 1 ? "one job" : `${view.jobs_taken} jobs`} and saw ${view.jobs ?? 0} through to the money.` : ""}</p>}
    <Lessons lessons={view.lessons} onSet={(number, on) => void rehearsal.setLesson(number, on)} />
    <Compare view={view} onJudge={rehearsal.judge} />
    <AuditionPanel auditions={view.auditions ?? []} running={view.running} onAudition={(model) => void rehearsal.audition(model)} />
    <RehearsalShelf stories={view.stories ?? []} />
    <Mistakes title="Mistakes in rehearsal, before the game mended them" scenes={view.scenes} wrong={view.wrong} />
    <Mistakes title="And in your own games" scenes={view.yours.scenes} wrong={view.yours.wrong} />
    {(done || view.last) && <><p className="hint">{found ? `${found === 1 ? "One thing" : `${found} things`} turned up that a lesson can't mend. It's all in the report, for whoever builds the game.` : "Nothing turned up that a lesson can't mend."}</p>
      <a className="secondary rehearsal-report" href="/api/rehearsal/report" download="rehearsal-report.md"><Download size={15} aria-hidden="true" /> Save the report</a></>}
  </section>;
}
