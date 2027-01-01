import { BookOpen, Feather, Skull, UserPlus } from "lucide-react";
import { useState } from "react";
import type { FallenHero, Hero } from "../types";
import { ReviveOffer, type ReviveOption } from "./ReviveOffer";

/**
 * Shown when the player's hero has died. The world keeps going: the player
 * picks someone from their hero library to carry the story on.
 */
export function FallenPanel({ fallen, heroes, partyNames, pending, onChoose, onOpenHeroes, revive, oneLife, friends = [], onPlayAs }: {
  /** Companions who are still on their feet: one of them can go on with the story. */
  friends?: { id: number; name: string; level: number; character_class: string }[];
  onPlayAs?: (characterId: number) => Promise<void>;
  /** There's nobody to carry it on: it was one life. */
  oneLife?: { days: number; ended: boolean; onEnd?: () => Promise<unknown>; onBook?: () => void };
  revive?: { load: () => Promise<ReviveOption[]>; onRevive: (fallenId: number, casterId: number) => Promise<string> };
  fallen: FallenHero[];
  heroes: Hero[];
  partyNames: string[];
  pending: boolean;
  onChoose: (heroId: number) => Promise<void>;
  onOpenHeroes: () => void;
}) {
  // In a party wipe the companions may be written down after the hero: name the hero.
  const last = [...fallen].reverse().find((dead) => dead.role === "protagonist") ?? fallen[fallen.length - 1];
  const [writing, setWriting] = useState(false);
  const taken = new Set(partyNames.map((name) => name.toLocaleLowerCase()));
  const available = heroes.filter((hero) => !taken.has(hero.name.toLocaleLowerCase())
    && !fallen.some((dead) => dead.name.toLocaleLowerCase() === hero.name.toLocaleLowerCase()));
  return (
    <section className="fallen-panel" aria-labelledby="fallen-title">
      <Skull size={28} aria-hidden="true" />
      <h2 id="fallen-title">{last ? `${last.name} has fallen` : "Your hero has fallen"}</h2>
      {last && <p className="fallen-cause">{last.cause} <span>({last.place})</span></p>}
      {revive && <ReviveOffer key={fallen.length} load={revive.load} onRevive={revive.onRevive} />}
      {oneLife ? <>
        <p className="hint">It was one life, and it lasted {oneLife.days} {oneLife.days === 1 ? "day" : "days"}. Nobody takes {last ? `${last.name.split(" ")[0]}'s` : "their"} place. {oneLife.ended ? "The last page is written." : "There's one page left to write."}</p>
        <div className="fallen-last">
          {!oneLife.ended && oneLife.onEnd && <button type="button" className="primary" disabled={writing}
            onClick={async () => { setWriting(true); try { await oneLife.onEnd?.(); } finally { setWriting(false); } }}><Feather size={16} aria-hidden="true" /> {writing ? "Writing it…" : "Read the last page"}</button>}
          {oneLife.onBook && <button type="button" className="secondary" onClick={oneLife.onBook}><BookOpen size={16} aria-hidden="true" /> Keep the story as a book</button>}
        </div></> : <>
      <p className="hint">Their story is now part of this world's history. Who arrives to carry it on?</p>
      {onPlayAs && friends.length > 0 && <>
        <p className="fallen-who">Somebody who was there</p>
        <div className="fallen-choices">{friends.map((friend) => (
          <button type="button" key={friend.id} disabled={pending} onClick={() => void onPlayAs(friend.id)}>
            <strong>{friend.name}</strong>
            <span>Level {friend.level} {friend.character_class}, and knew {last ? last.name.split(" ")[0] : "them"}</span>
          </button>))}
        </div>
        <p className="fallen-who">Or somebody new</p>
      </>}
      <div className="fallen-choices">
        {available.map((hero) => (
          <button type="button" key={hero.id} disabled={pending} onClick={() => void onChoose(hero.id)}>
            <strong>{hero.name}</strong>
            <span>Level {hero.level} {hero.ancestry} {hero.character_class}</span>
          </button>
        ))}
        {available.length === 0 && <p className="hint">Everyone in your hero library is in the party or has fallen.</p>}
      </div>
      <button type="button" className="secondary" onClick={onOpenHeroes}><UserPlus size={16} /> Make a new hero</button></>}
    </section>
  );
}
