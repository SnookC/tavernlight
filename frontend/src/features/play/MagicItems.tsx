import { useState } from "react";
import { Sparkles } from "lucide-react";

export interface MagicItem {
  note: string;
  rarity: string;
  kind: string;
  /** Only on items that ask for attunement. */
  attuned?: boolean;
  /** Why this hero can't attune to it, or "". */
  barred?: string;
  charges?: number;
  most_charges?: number;
  use?: "drink" | "study" | "";
}

export interface MagicCard {
  attuned: string[];
  most: number;
  items: Record<string, MagicItem>;
  boosted: Record<string, number>;
  working: { name: string; note: string }[];
  temp_hp: number;
}

const capitalise = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** A hero's magic: what each thing does, attunement (three at most), and potions and books to use. */
export function MagicItems({ name, card, inFight, onAttune, onUse }: {
  name: string;
  card: MagicCard;
  inFight: boolean;
  onAttune: (item: string, on: boolean) => void | Promise<void>;
  onUse: (item: string) => void | Promise<void>;
}) {
  const [asking, setAsking] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const items = Object.entries(card.items);
  if (items.length === 0 && card.working.length === 0 && card.temp_hp === 0) return null;
  const full = card.attuned.length >= card.most;
  const wait = inFight ? "Not in the middle of a fight." : undefined;
  const run = async (act: () => void | Promise<void>) => {
    setBusy(true);
    setAsking(null);
    try { await act(); } finally { setBusy(false); }
  };
  return (
    <details className="magic-items">
      <summary>Magic items ({items.length})</summary>
      <p className="magic-slots"><Sparkles size={14} aria-hidden="true" /> <span>Attuned to {card.attuned.length} of {card.most}</span></p>
      {(card.working.length > 0 || card.temp_hp > 0) && (
        <ul className="magic-working" aria-label={`Working on ${name} now`}>
          {card.working.map((item) => <li key={item.name}>{capitalise(item.name)}: {item.note}.</li>)}
          {card.temp_hp > 0 && <li>{card.temp_hp} temporary hit points: they take the next blows first.</li>}
        </ul>
      )}
      <ul className="magic-list" aria-label={`${name}'s magic items`}>
        {items.map(([key, item]) => (
          <li key={key} data-rarity={item.rarity}>
            <div>
              <strong>{capitalise(key)}</strong>
              <small>{item.note}</small>
              {item.most_charges !== undefined && <small>{item.charges} of {item.most_charges} charges left.</small>}
              {item.attuned === false && item.barred && <small className="magic-barred">{item.barred}</small>}
            </div>
            {item.attuned === true && (
              <button type="button" className="secondary" disabled={busy || inFight} title={wait}
                aria-label={`End attunement to ${key}`} onClick={() => void run(() => onAttune(key, false))}>Let go</button>
            )}
            {item.attuned === false && !item.barred && (
              <button type="button" className="primary" disabled={busy || inFight || full}
                title={wait ?? (full ? "Three is the most anyone can manage. Let one go first." : "Takes an hour's quiet")}
                aria-label={`Attune to ${key}`} onClick={() => void run(() => onAttune(key, true))}>Attune</button>
            )}
            {item.use === "drink" && (
              <button type="button" className="primary" disabled={busy || inFight} title={inFight ? "Drink it from the fight's own actions." : undefined}
                aria-label={`Drink ${key}`} onClick={() => void run(() => onUse(key))}>{key.startsWith("oil") ? "Use" : "Drink"}</button>
            )}
            {item.use === "study" && (asking === key
              ? <button type="button" className="primary" disabled={busy || inFight} aria-label={`Yes, spend six days with ${key}`}
                  onClick={() => void run(() => onUse(key))}>Spend 6 days</button>
              : <button type="button" className="secondary" disabled={busy || inFight} title={wait}
                  aria-label={`Study ${key}`} onClick={() => setAsking(key)}>Study</button>)}
          </li>
        ))}
      </ul>
    </details>
  );
}
