import { CircleStop, Download, GraduationCap, MoonStar } from "lucide-react";
import type { RehearsalControls } from "../../hooks/useRehearsal";
import type { RehearsalView } from "../../types";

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
      <span><strong>{one.text}</strong><small>{one.name}: {one.before} of {one.of} scenes before, {one.after} after{one.own && " · its own idea"}</small></span></label>
  </li>)}</ul></div>}</>;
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
        against them. What helps twice, it remembers. Your own adventures are never touched, and if you play in the meantime, it waits.</p></div>
    {view.running ? <div className="rehearsal-now">
      <p role="status"><strong>{view.doing || "Rehearsing"}</strong><span>{timeLeft(view.left)}</span></p>
      <p className="hint">{view.evenings} evenings, {view.turns} turns, {view.learned.length} learned so far. Leave the game open. The PC stays awake, and the screen may go dark.</p>
      <button type="button" className="secondary" onClick={() => void rehearsal.stop()}><CircleStop size={15} aria-hidden="true" /> Stop</button>
    </div> : <div className="rehearsal-lengths" role="group" aria-label="Rehearse for how long">
      {LENGTHS.map((one) => <button type="button" className="secondary" key={one.minutes} onClick={() => void rehearsal.start(one.minutes)}>
        {one.minutes === 480 && <MoonStar size={15} aria-hidden="true" />} {one.label}</button>)}
    </div>}
    {error && <p className="error" role="alert">{error}</p>}
    {done && <p>{view.ended} {view.evenings} evenings and {view.turns} turns. {view.learned.length ? `It learned ${view.learned.length === 1 ? "one thing" : `${view.learned.length} things`}.` : "Nothing new that helps was found this time."}</p>}
    <Lessons lessons={view.lessons} onSet={(number, on) => void rehearsal.setLesson(number, on)} />
    <Mistakes title="Mistakes in rehearsal, before the game mended them" scenes={view.scenes} wrong={view.wrong} />
    <Mistakes title="And in your own games" scenes={view.yours.scenes} wrong={view.yours.wrong} />
    {(done || view.last) && <><p className="hint">{found ? `${found === 1 ? "One thing" : `${found} things`} turned up that a lesson can't mend. It's all in the report, for whoever builds the game.` : "Nothing turned up that a lesson can't mend."}</p>
      <a className="secondary rehearsal-report" href="/api/rehearsal/report" download="rehearsal-report.md"><Download size={15} aria-hidden="true" /> Save the report</a></>}
  </section>;
}
