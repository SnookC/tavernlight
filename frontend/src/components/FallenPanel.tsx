import { Skull, UserPlus } from "lucide-react";
import type { FallenHero, Hero } from "../types";
import { ReviveOffer, type ReviveOption } from "./ReviveOffer";

/**
 * Shown when the player's hero has died. The world keeps going: the player
 * picks someone from their hero library to carry the story on.
 */
export function FallenPanel({ fallen, heroes, partyNames, pending, onChoose, onOpenHeroes, revive }: {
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
  const taken = new Set(partyNames.map((name) => name.toLocaleLowerCase()));
  const available = heroes.filter((hero) => !taken.has(hero.name.toLocaleLowerCase())
    && !fallen.some((dead) => dead.name.toLocaleLowerCase() === hero.name.toLocaleLowerCase()));
  return (
    <section className="fallen-panel" aria-labelledby="fallen-title">
      <Skull size={28} aria-hidden="true" />
      <h2 id="fallen-title">{last ? `${last.name} has fallen` : "Your hero has fallen"}</h2>
      {last && <p className="fallen-cause">{last.cause} <span>({last.place})</span></p>}
      {revive && <ReviveOffer key={fallen.length} load={revive.load} onRevive={revive.onRevive} />}
      <p className="hint">Their story is now part of this world's history. Who arrives to carry it on?</p>
      <div className="fallen-choices">
        {available.map((hero) => (
          <button type="button" key={hero.id} disabled={pending} onClick={() => void onChoose(hero.id)}>
            <strong>{hero.name}</strong>
            <span>Level {hero.level} {hero.ancestry} {hero.character_class}</span>
          </button>
        ))}
        {available.length === 0 && <p className="hint">Everyone in your hero library is in the party or has fallen.</p>}
      </div>
      <button type="button" className="secondary" onClick={onOpenHeroes}><UserPlus size={16} /> Make a new hero</button>
    </section>
  );
}
