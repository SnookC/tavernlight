import { useEffect, useState } from "react";
import type { SpellCard } from "../../types";

export type SpellChoice = { prepared?: string[]; cantrips?: string[]; book?: string[]; arcana?: string[] };

const REACTION_LINES: Record<string, string> = {
  shield: "Shield goes up by itself when it turns a hit aside",
  counterspell: "Counterspell answers a foe's spell by itself",
  hellish_rebuke: "Hellish Rebuke answers a wound by itself"
};
const levelName = (level: number) => (level === 0 ? "Cantrips" : `Level ${level}`);

/** Tick a spell: it takes an open place, or pushes out one the game had filled in. */
export function toggleSpell(ready: string[], chosen: string[], key: string, limit: number): { ready: string[]; chosen: string[] } {
  if (ready.includes(key)) {
    return { ready: ready.filter((one) => one !== key), chosen: chosen.filter((one) => one !== key) };
  }
  let kept = ready;
  if (kept.length >= limit) {
    const loose = [...kept].reverse().find((one) => !chosen.includes(one));
    if (!loose) return { ready, chosen };
    kept = kept.filter((one) => one !== loose);
  }
  return { ready: [...kept, key], chosen: [...chosen, key] };
}

export function SpellBook({ name, characterClass, card, inFight, onChoose, onReaction, onCopy }: {
  name: string;
  characterClass: string;
  card: SpellCard;
  inFight: boolean;
  onChoose: (choice: SpellChoice) => Promise<void>;
  onReaction: (spell: string, on: boolean) => Promise<void>;
  onCopy: (spell: string) => Promise<void>;
}) {
  const wizard = card.book_size > 0;
  const [prepared, setPrepared] = useState({ ready: card.prepared, chosen: card.chosen });
  const [cantrips, setCantrips] = useState({ ready: card.cantrips, chosen: card.chosen });
  useEffect(() => {
    setPrepared({ ready: card.prepared, chosen: card.chosen });
    setCantrips({ ready: card.cantrips, chosen: card.chosen });
  }, [card]);
  const levels = [...new Set(card.options.map((option) => option.level))].sort((a, b) => a - b);
  const pagesLeft = Math.max(0, card.book_size - card.book_chosen.filter((key) => card.book.includes(key)).length);
  const byLevel = (level: number) => card.options.filter((option) => option.level === level);
  const picked = (list: string[], cantrip: boolean) =>
    list.filter((key) => (card.options.find((option) => option.key === key)?.level === 0) === cantrip);
  const dirtyPrepared = prepared.ready.join() !== card.prepared.join();
  const dirtyCantrips = cantrips.ready.join() !== card.cantrips.join();
  const save = () => void onChoose({
    ...(dirtyPrepared ? { prepared: picked(prepared.chosen, false).filter((key) => !card.arcana.includes(key)) } : {}),
    ...(dirtyCantrips ? { cantrips: picked(cantrips.chosen, true) } : {})
  });
  return (
    <details className="spell-book"><summary>Spells</summary>
      <p className="spell-count">
        <strong>{prepared.ready.length} of {card.prepared_limit} ready</strong>
        {card.cantrip_limit > 0 && <span>{cantrips.ready.length} of {card.cantrip_limit} cantrips</span>}
        {wizard && <span>{card.book.length} in the spellbook</span>}
      </p>
      {card.changes > 0
        ? <small>{card.changes >= 99 ? "Rested: choose any spells you like for today." : `You can swap ${card.changes} chosen spell${card.changes === 1 ? "" : "s"}.`}</small>
        : <small>{card.when} Spells the game filled in for you can always be replaced.</small>}
      {levels.map((level) => {
        const cantrip = level === 0;
        const arcanum = characterClass === "Warlock" && level > 5;
        const state = cantrip ? cantrips : prepared;
        const setState = cantrip ? setCantrips : setPrepared;
        const limit = cantrip ? card.cantrip_limit : card.prepared_limit;
        return <fieldset key={level}><legend>{levelName(level)}{arcanum ? " (once a day)" : ""}</legend>
          <ul>{byLevel(level).map((option) => {
            const always = card.always.includes(option.key);
            const inBook = !wizard || cantrip || card.book.includes(option.key);
            const on = always || (arcanum ? card.arcana.includes(option.key) : state.ready.includes(option.key));
            const locked = inFight || always || (on && card.chosen.includes(option.key) && state.chosen.includes(option.key) && card.changes <= 0);
            const words = <><strong>{option.name}</strong>{option.tags.length > 0 && <em>{option.tags.join(" · ")}</em>}
              <span>{option.text}{always ? " Always ready: it takes no place." : ""}</span></>;
            return <li key={option.key} data-on={on || undefined}>
              {inBook
                ? <label><input type="checkbox" checked={on} disabled={locked}
                    onChange={() => arcanum
                      ? void onChoose({ arcana: [...card.arcana.filter((key) => card.options.find((one) => one.key === key)?.level !== level), option.key] })
                      : setState((current) => toggleSpell(current.ready, current.chosen, option.key, limit))} />
                    <span className="spell-words">{words}</span></label>
                : <div className="spell-page"><span className="spell-words">{words}</span>
                    {pagesLeft > 0 && !inFight && <button type="button" className="secondary" aria-label={`Write ${option.name} in the spellbook`}
                      onClick={() => void onChoose({ book: [...card.book_chosen.filter((key) => card.book.includes(key)), option.key] })}>Write it in</button>}</div>}
            </li>;
          })}</ul>
        </fieldset>;
      })}
      {(dirtyPrepared || dirtyCantrips) && !inFight && (
        <button type="button" className="spell-save" onClick={save}>Save these spells</button>
      )}
      {card.scrolls.length > 0 && !inFight && <div className="spell-scrolls">
        {card.scrolls.map((scroll) => <button type="button" className="secondary" key={scroll.key} onClick={() => void onCopy(scroll.key)}>
          Copy {scroll.name} from its scroll ({scroll.price} gp)</button>)}
        <small>An Arcana check decides if {name} can make sense of it. The scroll is used up either way.</small>
      </div>}
      {Object.keys(card.reactions).length > 0 && <fieldset aria-label="Reactions"><legend>Reactions</legend>
        <ul>{Object.entries(card.reactions).map(([key, on]) => <li key={key}><label>
          <input type="checkbox" checked={on} onChange={() => void onReaction(key, !on)} />
          <span className="spell-words">{REACTION_LINES[key] ?? key}, for a spell slot</span></label></li>)}</ul>
      </fieldset>}
    </details>
  );
}
