import { useCallback, useEffect, useState } from "react";
import { Store, X } from "lucide-react";
import { Dialog } from "../../components/Dialog";

export type MarketView = {
  open: boolean;
  reason: string | null;
  /** The shop's name, and whether it buys gear (an inn doesn't). */
  place?: string;
  buys?: boolean;
  stock: { item: string; price: string; price_cp: number; shelf: string; bundle: number; available?: boolean }[];
  /** What each magic item on the shelf does. */
  notes?: Record<string, string>;
  heroes: {
    id: number;
    name: string;
    purse: string;
    purse_cp: number;
    able: boolean;
    sellable: { item: string; count: number; each: string; in_use?: boolean }[];
    /** Armour, shields and weapons on sale that this hero isn't trained to use. */
    untrained?: string[];
  }[];
};

const SHELVES = ["All", "Magic", "Potions", "Supplies", "Weapons", "Armour", "Services"];

/** Buy what this shop has at Player's Handbook prices, and sell gear back for half. */
export function MarketDialog({ load, onBuy, onSell, onClose }: {
  load: () => Promise<MarketView>;
  onBuy: (heroId: number, item: string, quantity: number) => Promise<string>;
  onSell: (heroId: number, item: string, quantity: number) => Promise<string>;
  onClose: () => void;
}) {
  const [view, setView] = useState<MarketView | null>(null);
  const [heroId, setHeroId] = useState<number | null>(null);
  const [mode, setMode] = useState<"buy" | "sell">("buy");
  const [shelf, setShelf] = useState("All");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    const next = await load();
    setView(next);
    setHeroId((current) => current ?? next.heroes.find((hero) => hero.able)?.id ?? null);
  }, [load]);

  useEffect(() => { void refresh().catch((reason: unknown) => setError(String((reason as Error)?.message ?? reason))); }, [refresh]);

  const hero = view?.heroes.find((entry) => entry.id === heroId) ?? null;
  const trade = async (act: typeof onBuy, item: string) => {
    if (!hero) return;
    setBusy(true);
    setError("");
    try {
      setNote(await act(hero.id, item, 1));
      await refresh();
    } catch (reason: unknown) {
      setError(String((reason as Error)?.message ?? reason));
    } finally {
      setBusy(false);
    }
  };
  const closed = !view?.open;
  const inn = view !== null && view.buys === false;
  const shelves = SHELVES.filter((name) => name === "All" || view?.stock.some((entry) => entry.shelf === name));

  return (
    <Dialog titleId="market-title" onClose={onClose} className="confirm-dialog market-dialog">
      <div className="modal-head"><div><span className="eyebrow">{view?.place || "Trading"}</span>
        <h2 id="market-title"><Store size={18} aria-hidden="true" /> {inn && !closed ? "Inn" : "Market"}</h2></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close the market"><X size={17} /></button></div>
      {!view && !error && <p className="dialog-copy">Looking over the goods...</p>}
      {view?.reason && <p className="dialog-copy market-closed">{view.reason}</p>}
      {view && <>
        <div className="market-controls">
          <label className="rest-dice-field"><span>Shopping for</span>
            <select value={heroId ?? ""} onChange={(event) => { setHeroId(Number(event.target.value)); setConfirming(null); }}>
              {view.heroes.filter((entry) => entry.able).map((entry) =>
                <option key={entry.id} value={entry.id}>{entry.name}</option>)}
            </select></label>
          {!inn && <div className="market-modes" role="group" aria-label="Buy or sell">
            <button type="button" className="secondary" aria-pressed={mode === "buy"} onClick={() => { setMode("buy"); setConfirming(null); }}>Buy</button>
            <button type="button" className="secondary" aria-pressed={mode === "sell"} onClick={() => { setMode("sell"); setConfirming(null); }}>Sell</button>
          </div>}
        </div>
        {hero && <p className="market-purse">{hero.name}'s purse: {hero.purse}</p>}
        {mode === "buy" && <>
          {shelves.length > 2 && <label className="rest-dice-field"><span>Shelf</span>
            <select value={shelf} onChange={(event) => setShelf(event.target.value)}>
              {shelves.map((name) => <option key={name} value={name}>{name}</option>)}
            </select></label>}
          <ul className="market-list" aria-label="For sale" tabIndex={0}>
            {view.stock.filter((entry) => shelf === "All" || entry.shelf === shelf).map((entry) => {
              const short = !hero || hero.purse_cp < entry.price_cp;
              const label = entry.bundle > 1 ? `${entry.item} (${entry.bundle})` : entry.item;
              const untrained = Boolean(hero?.untrained?.includes(entry.item));
              const asking = confirming === `buy:${entry.item}`;
              return <li key={entry.item}>
                <span>{label}
                  {view.notes?.[entry.item] && <small className="market-magic"> {view.notes[entry.item]}</small>}
                  {untrained && !asking && <small className="market-untrained"> Not trained</small>}
                  {asking && hero && <small className="market-warning"> {hero.name} isn't trained for this: it won't help {hero.name} in a fight.</small>}</span>
                <span className="market-price">{entry.price}</span>
                <button type="button" className="secondary" disabled={busy || short || !(entry.available ?? !closed)}
                  aria-label={`${asking ? "Yes, buy" : "Buy"} ${entry.item}, ${entry.price}${untrained && !asking ? ", not trained" : ""}`}
                  title={short ? "Not enough coin" : undefined}
                  onClick={() => {
                    if (untrained && !asking) { setConfirming(`buy:${entry.item}`); return; }
                    setConfirming(null);
                    void trade(onBuy, entry.item);
                  }}>{asking ? "Buy anyway" : "Buy"}</button>
              </li>;
            })}
          </ul>
        </>}
        {mode === "sell" && <>
          <p className="dialog-copy">The market pays half the shop price, magic items included. Gems and odd finds are sold through the story: tell the GM who you're selling to.</p>
          {hero && hero.sellable.length === 0 && <p className="dialog-copy">{hero.name} has nothing the market buys.</p>}
          <ul className="market-list" aria-label="To sell" tabIndex={0}>
            {hero?.sellable.map((entry) => {
              const asking = confirming === entry.item;
              return <li key={entry.item}>
                <span>{entry.count > 1 ? `${entry.item} (${entry.count})` : entry.item}
                  {asking && <small className="market-warning"> {hero.name} is using this.</small>}</span>
                <span className="market-price">{entry.each} each</span>
                <button type="button" className="secondary" disabled={busy || closed}
                  aria-label={`${asking ? "Yes, sell" : "Sell"} one ${entry.item} for ${entry.each}`}
                  onClick={() => {
                    if (entry.in_use && !asking) { setConfirming(entry.item); return; }
                    setConfirming(null);
                    void trade(onSell, entry.item);
                  }}>{asking ? "Sell anyway" : "Sell"}</button>
              </li>;
            })}
          </ul>
        </>}
      </>}
      <p role="status" className="market-note">{note}</p>
      {error && <p className="error-text" role="alert">{error}</p>}
      <div className="modal-actions"><button type="button" className="secondary" onClick={onClose}>Done</button></div>
    </Dialog>
  );
}
