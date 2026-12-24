import { Handshake } from "lucide-react";
import { useEffect, useState } from "react";
import type { Offer } from "../../types";

/** What somebody in the scene has offered for things in the pack: take it, or ask for more once. */
export function OffersCard({ offers, disabled = false, onAccept, onHaggle }: {
  offers: Offer[];
  disabled?: boolean;
  onAccept: (item: string) => Promise<string>;
  onHaggle: (item: string) => Promise<string>;
}) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const standing = offers.map((offer) => offer.item).join("|");
  useEffect(() => { setError(""); if (standing) setNote(""); }, [standing]);
  const act = async (what: (item: string) => Promise<string>, item: string) => {
    setBusy(true);
    setError("");
    try { setNote(await what(item)); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  if (offers.length === 0 && !note && !error) return null;
  return (
    <section className="offers-card" aria-label="Offers on the table">
      {offers.length > 0 && <><h3><Handshake size={15} aria-hidden="true" /> On the table</h3>
      <ul>
        {offers.map((offer) => <li key={offer.item}>
          <span>{offer.who.charAt(0).toUpperCase() + offer.who.slice(1)} offers <b>{offer.price}</b> for {offer.item}{offer.count > 1 && !offer.item.includes(" and ") ? ` (${offer.count})` : ""}</span>
          <button type="button" className="secondary" disabled={disabled || busy} aria-label={`Sell ${offer.item} for ${offer.price}`}
            onClick={() => void act(onAccept, offer.item)}>Sell</button>
          {offer.haggled ? <small>Last word on the price</small>
            : <button type="button" className="link-button" disabled={disabled || busy} aria-label={`Ask for more: ${offer.item}`}
              title="A Persuasion check (DC 13), once for each offer" onClick={() => void act(onHaggle, offer.item)}>Ask for more</button>}
        </li>)}
      </ul></>}
      <p role="status" className="market-note">{note}</p>
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
