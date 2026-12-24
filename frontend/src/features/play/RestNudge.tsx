import { BedDouble, Hourglass, Leaf, Store, Swords } from "lucide-react";
import { useState } from "react";

const REST = /\b(?:short|long) rest\b|\b(?:take|have|get) (?:a |some )?(?:short |long |quick )?rest\b|\b(?:i|we) (?:sit and )?rest\b|\bmake camp\b|\bcamp for the night\b|\bsleep (?:for|until|through)\b|\bcatch (?:my|our) breath\b/i;

/** True when a typed move asks to rest, which the story alone can't do for hit points. */
export function wantsRest(move: string): boolean {
  return REST.test(move);
}

/** Typing "I take a short rest" only tells the story; this offers the real rest beside it. */
export function RestNudge({ move, disabled = false, onRest }: {
  move: string;
  disabled?: boolean;
  onRest: (kind: "short" | "long", hitDice?: number) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  if (!wantsRest(move)) return null;
  const rest = async (kind: "short" | "long") => {
    setBusy(true);
    try { await onRest(kind, kind === "short" ? 1 : undefined); } finally { setBusy(false); }
  };
  return (
    <div className="rest-nudge" role="note">
      <span>Hit points come back only with a rest, not by telling the story. Rest now?</span>
      <button type="button" className="secondary" disabled={disabled || busy} onClick={() => void rest("short")}>
        <Hourglass size={14} aria-hidden="true" />Short rest (1 hour)
      </button>
      <button type="button" className="secondary" disabled={disabled || busy} onClick={() => void rest("long")}>
        <BedDouble size={14} aria-hidden="true" />Long rest (the night)
      </button>
    </div>
  );
}

const MARKET = /\b(?:buy|buys|buying|purchase|sell|sells|selling|shop for|trade for)\b(?! (?:time|a moment|us|me|some time)\b)/i;

/** True when a typed move is shopping, which the Market does at fair prices. */
export function wantsMarket(move: string): boolean {
  return MARKET.test(move);
}

/** Shopping typed as a move: offer the Market, which takes the coin and hands over the goods.
 *  Away from any shop, offer to go looking for one. */
export function MarketNudge({ move, disabled = false, onOpen, onLook }: {
  move: string;
  disabled?: boolean;
  /** Set only where somebody is selling. */
  onOpen?: () => void;
  onLook?: () => void;
}) {
  if (!wantsMarket(move)) return null;
  if (!onOpen) return onLook ? (
    <div className="rest-nudge" role="note">
      <span>You're not at a shop. The Market opens once you're with someone who sells.</span>
      <button type="button" className="secondary" disabled={disabled} onClick={onLook}>
        <Store size={14} aria-hidden="true" />Look for a shop
      </button>
    </div>
  ) : null;
  return (
    <div className="rest-nudge" role="note">
      <span>Shopping is quickest at the Market: it takes the right coin and puts the goods in your pack.</span>
      <button type="button" className="secondary" disabled={disabled} onClick={onOpen}>
        <Store size={14} aria-hidden="true" />Open the Market
      </button>
    </div>
  );
}

const FORAGE = /\bforag\w*|\b(?:hunt|look|search|gather) (?:for|around for) (?:food|game|berries|something to eat|water)\b|\bsomething to eat\b/i;

/** True when a typed move looks for food, which Forage rolls for and adds to the pack. */
export function wantsForage(move: string): boolean {
  return FORAGE.test(move);
}

/** Looking for food typed as a move: offer Forage, which rolls Survival and finds rations. */
export function ForageNudge({ move, disabled = false, onForage }: {
  move: string;
  disabled?: boolean;
  onForage: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  if (!wantsForage(move)) return null;
  return (
    <div className="rest-nudge" role="note">
      <span>Forage rolls Survival once a day and puts any food you find in your pack.</span>
      <button type="button" className="secondary" disabled={disabled || busy}
        onClick={() => { setBusy(true); void onForage().finally(() => setBusy(false)); }}>
        <Leaf size={14} aria-hidden="true" />Forage (Survival check)
      </button>
    </div>
  );
}

const WIELD = /\b(?:equip|wield|unsheathe|swap to|switch to|draw) (?:my |the |a |an |his |her )?(?:\w+ )?(?:sword|shortsword|longsword|greatsword|rapier|scimitar|dagger|daggers|axe|greataxe|handaxe|mace|maul|hammer|warhammer|club|quarterstaff|staff|spear|glaive|halberd|pike|whip|bow|shortbow|longbow|crossbow|sling|shield|weapon|blade)s?\b/i;

/** True when a typed move changes weapons, which the Party sheet's weapon picker does. */
export function wantsWield(move: string): boolean {
  return WIELD.test(move);
}

/** Changing weapons typed as a move: the fights use the weapon picked on the Party sheet. */
export function WieldNudge({ move, onOpen }: { move: string; onOpen: () => void }) {
  if (!wantsWield(move)) return null;
  return (
    <div className="rest-nudge" role="note">
      <span>Fights use the weapon picked on the Party sheet. Change it there so your attacks follow.</span>
      <button type="button" className="secondary" onClick={onOpen}>
        <Swords size={14} aria-hidden="true" />Open the Party sheet
      </button>
    </div>
  );
}
