import { Anchor, Bell, Bird, Crown, Eye, Fish, Flame, Hand, Hammer, Heart, Key, Lightbulb, Moon, Skull, Star, Sun, Sword, TreePine, Waves, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import type { PuzzleView } from "../../types";

const SIGNS: Record<string, LucideIcon> = {
  sun: Sun, moon: Moon, star: Star, wave: Waves, flame: Flame, crown: Crown, eye: Eye, tree: TreePine, key: Key, sword: Sword,
  bird: Bird, fish: Fish, skull: Skull, hand: Hand, heart: Heart, bell: Bell
};
const TURN: Record<string, number> = { north: 0, east: 90, south: 180, west: 270 };

export type PuzzleMove = { do: "move" | "hint" | "force"; move?: string | number | number[] | string[] };

function Sign({ name, size = 22 }: { name: string; size?: number }) {
  const Icon = SIGNS[name] ?? Anchor;
  return <Icon size={size} aria-hidden="true" />;
}

/** The device that keeps the chest in this room shut. The game knows the answer; the storyteller doesn't. */
export function PuzzleCard({ puzzle, disabled = false, onAct }: {
  puzzle: PuzzleView; disabled?: boolean; onAct: (move: PuzzleMove) => Promise<string>;
}) {
  const { kind, shown, state } = puzzle;
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [words, setWords] = useState("");
  const [picked, setPicked] = useState<number[]>([]);
  const [dials, setDials] = useState<string[]>(["sun", "sun", "sun", "sun"]);
  const [faces, setFaces] = useState<string[]>(["north", "north", "north", "north"]);
  useEffect(() => { setPicked([]); setWords(""); }, [puzzle.attempt, state.past.length]);
  const act = async (move: PuzzleMove) => {
    setBusy(true); setError("");
    try { setNote(await onAct(move)); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  const off = disabled || busy || Boolean(puzzle.watched);
  const next = (list: readonly string[], one: string) => list[(list.indexOf(one) + 1) % list.length]!;
  return (
    <section className="puzzle" aria-label={puzzle.title}>
      <header><h3>{puzzle.title}</h3><small>It keeps {puzzle.chest} shut.</small></header>
      <p>{puzzle.watched ? "Somebody here is awake, and won't stand by while you try it." : puzzle.ask}</p>
      {kind === "riddle" && <>
        <blockquote>{shown.text}</blockquote>
        <form className="puzzle-answer" onSubmit={(event) => { event.preventDefault(); if (words.trim()) void act({ do: "move", move: words.trim() }); }}>
          <input aria-label="Your answer" value={words} maxLength={120} placeholder="Your answer" disabled={off} onChange={(event) => setWords(event.target.value)} />
          <button type="submit" className="secondary" disabled={off || !words.trim()}>Say it</button>
        </form>
        {state.past.length > 0 && <p className="puzzle-past">Not: {state.past.map((one) => String(one.tried)).join(", ")}</p>}
      </>}
      {kind === "levers" && <div className="puzzle-levers" role="group" aria-label="The levers">
        {(state.now as boolean[]).map((up, index) => <button key={index} type="button" data-up={up || undefined} disabled={off}
          aria-label={`Lever ${index + 1}, ${up ? "up" : "down"}`} onClick={() => void act({ do: "move", move: index })}><i /><span>{index + 1}</span></button>)}
      </div>}
      {kind === "dials" && <>
        <div className="puzzle-dials" role="group" aria-label="The dials">
          {dials.map((one, index) => <button key={index} type="button" disabled={off} aria-label={`Dial ${index + 1}: ${one}. Turn it`}
            onClick={() => setDials(dials.map((old, at) => at === index ? next(shown.signs!, old) : old))}><Sign name={one} size={30} /><small>{one}</small></button>)}
          <button type="button" className="secondary" disabled={off} onClick={() => void act({ do: "move", move: dials })}>Press</button>
        </div>
        {state.past.length > 0 && <ol className="puzzle-grains" aria-label="What you've tried">
          {state.past.map((one, index) => <li key={index}><span>{(one.tried as string[]).map((sign, at) => <Sign key={at} name={sign} size={18} />)}</span>
            <span className="sr-only">{(one.tried as string[]).join(", ")}: </span>{one.white} white, {one.grey} gray</li>)}
        </ol>}
      </>}
      {kind === "scales" && <>
        <div className="puzzle-stones" role="group" aria-label={`Stones to balance ${shown.goal}`}>
          {shown.stones!.map((stone) => <button key={stone} type="button" aria-pressed={picked.includes(stone)} disabled={off}
            onClick={() => setPicked(picked.includes(stone) ? picked.filter((one) => one !== stone) : [...picked, stone])}>{stone}</button>)}
          <button type="button" className="secondary" disabled={off || picked.length === 0} onClick={() => void act({ do: "move", move: picked })}>Put them on</button>
        </div>
        {state.past.length > 0 && <ol className="puzzle-grains" aria-label="What you've tried">{state.past.map((one, index) => <li key={index}>{(one.tried as number[]).join(" + ")}: {one.said}</li>)}</ol>}
      </>}
      {kind === "statues" && <>
        <ul className="puzzle-verse">{shown.verse!.map((line) => <li key={line}>{line}</li>)}</ul>
        <div className="puzzle-statues" role="group" aria-label="The statues, seen from above: north is up">
          {shown.statues!.map((who, index) => <button key={who} type="button" disabled={off} aria-label={`${who} looks ${faces[index]}. Turn it`}
            onClick={() => setFaces(faces.map((old, at) => at === index ? next(shown.sides!, old) : old))}>
            <i style={{ transform: `rotate(${TURN[faces[index]!] ?? 0}deg)` }}>▲</i><b>{who.replace("The ", "")}</b><small>{faces[index]}</small></button>)}
          <button type="button" className="secondary" disabled={off} onClick={() => void act({ do: "move", move: faces })}>Step back</button>
        </div>
      </>}
      {kind === "floor" && <>
        <p className="puzzle-carved">Over the way in: {shown.words!.map((one, index) => <span key={one} data-done={index < (state.now as number) || undefined}>{one}{index < shown.words!.length - 1 ? "; " : "."}</span>)}</p>
        <div className="puzzle-floor" role="group" aria-label="The floor">
          {[...shown.rows!.keys()].reverse().map((row) => <div key={row} data-next={row === state.now || undefined}>
            {shown.rows![row]!.map((sign, tile) => {
              const sunk = (state.past[0]?.sunk ?? []).some(([at, which]) => at === row && which === tile);
              return <button key={sign} type="button" disabled={off || row !== state.now || sunk} data-sunk={sunk || undefined}
                aria-label={`Row ${row + 1}: ${sign}${sunk ? ", sunk" : ""}`} onClick={() => void act({ do: "move", move: tile })}><Sign name={sign} /></button>;
            })}
          </div>)}
        </div>
      </>}
      <p role="status" className="puzzle-said">{note || state.said}</p>
      {puzzle.hint && <p className="puzzle-hint"><Lightbulb size={14} aria-hidden="true" /> {puzzle.hint}</p>}
      {error && <p role="alert" className="error-text">{error}</p>}
      <footer>
        <small>{kind === "levers" ? `${state.left} pulls` : `${state.left} ${state.left === 1 ? "mistake" : "mistakes"}`} until it goes off.</small>
        {!puzzle.hint && puzzle.can_hint && <button type="button" className="link-button" disabled={off} title="An Intelligence check, once for each device" onClick={() => void act({ do: "hint" })}><Lightbulb size={14} aria-hidden="true" />Study it ({puzzle.hint_skill}, DC {puzzle.hint_dc})</button>}
        <button type="button" className="link-button" disabled={off} title="A failure sets it off" onClick={() => void act({ do: "force" })}><Hammer size={14} aria-hidden="true" />Break it open (Athletics, DC {puzzle.force_dc})</button>
      </footer>
    </section>
  );
}
