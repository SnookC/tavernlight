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
  /** What traders say about prices in places the party has been. */
  road?: string[];
  heroes: {
    id: number;
    name: string;
    purse: string;
    purse_cp: number;
    able: boolean;
    sellable: { item: string; count: number; each: string; in_use?: boolean; note?: string }[];
    /** Armour, shields and weapons on sale that this hero isn't trained to use. */
    untrained?: string[];
  }[];
};

const SHELVES = ["All", "Magic", "Poisons", "Potions", "Supplies", "Gear", "Packs", "Tools", "Weapons", "Armour", "Stables", "Trade goods", "Services", "Spells cast for you"];
const AMOUNTS = [1, 2, 3, 5, 10, 20, 50];

/** Buy what this shop has at Player's Handbook prices, sell gear back for half, and trade goods
 * for what they are worth here this week. */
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
  const [amount, setAmount] = useState(1);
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
  const trade = async (act: typeof onBuy, item: string, count: number) => {
    if (!hero) return;
    setBusy(true);
    setError("");
    try {
      setNote(await act(hero.id, item, count));
      await refresh();
    } catch (reason: unknown) {
      setError(String((reason as Error)?.message ?? reason));
    } finally {
      setBusy(false);
    }
  };
  const closed = !view?.open;
  const inn = view !== null && view.buys === false;
  const trading = Boolean(view?.stock.some((entry) => entry.shelf === "Trade goods"));
  const amountField = !inn && <label className="rest-dice-field"><span>How many</span>
    <select value={amount} onChange={(event) => setAmount(Number(event.target.value))}>
      {AMOUNTS.map((count) => <option key={count} value={count}>{count}</option>)}
    </select></label>;
  const road = trading && Boolean(view?.road?.length) && <details className="market-road">
    <summary>Word from the road</summary>
    <ul>{view?.road?.map((line) => <li key={line}>{line}</li>)}</ul></details>;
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
          <div className="market-pick">
            {shelves.length > 2 && <label className="rest-dice-field"><span>Shelf</span>
              <select value={shelf} onChange={(event) => setShelf(event.target.value)}>
                {shelves.map((name) => <option key={name} value={name}>{name}</option>)}
              </select></label>}
            {amountField}
          </div>
          {shelf === "Trade goods" && <p className="dialog-copy">Buy where it's cheap, sell where it's dear. Prices change from town to town and every week, and each place only has so much. What you just bought fetches no more around the corner: give it two days.</p>}
          {shelf === "Spells cast for you" && <p className="dialog-copy">The temple casts these for coin, on whoever you're shopping for, at the 2024 prices.</p>}
          {(shelf === "Trade goods" || shelf === "All") && road}
          <ul className="market-list" aria-label="For sale" tabIndex={0}>
            {view.stock.filter((entry) => shelf === "All" || entry.shelf === shelf).map((entry) => {
              const single = entry.shelf === "Services" || entry.shelf === "Spells cast for you";
              const count = single ? 1 : amount;
              const short = !hero || hero.purse_cp < entry.price_cp * count;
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
                  aria-label={`${asking ? "Yes, buy" : "Buy"} ${count > 1 ? `${count} ` : ""}${entry.item}, ${entry.price}${count > 1 ? " each" : ""}${untrained && !asking ? ", not trained" : ""}`}
                  title={short ? "Not enough coin" : undefined}
                  onClick={() => {
                    if (untrained && !asking) { setConfirming(`buy:${entry.item}`); return; }
                    setConfirming(null);
                    void trade(onBuy, entry.item, count);
                  }}>{asking ? "Buy anyway" : entry.shelf === "Spells cast for you" ? "Have it cast" : count > 1 ? `Buy ${count}` : "Buy"}</button>
              </li>;
            })}
          </ul>
        </>}
        {mode === "sell" && <>
          <p className="dialog-copy">The market pays half the shop price, magic items included. Gems and odd finds are sold through the story: tell the GM who you're selling to.{trading && " Trade goods go for what they're worth here this week."}</p>
          <div className="market-pick">{amountField}</div>
          {road}
          {hero && hero.sellable.length === 0 && <p className="dialog-copy">{hero.name} has nothing the market buys.</p>}
          <ul className="market-list" aria-label="To sell" tabIndex={0}>
            {hero?.sellable.map((entry) => {
              const asking = confirming === entry.item;
              const count = Math.min(amount, entry.count);
              return <li key={entry.item}>
                <span>{entry.count > 1 ? `${entry.item} (${entry.count})` : entry.item}
                  {entry.note && <small className="market-magic"> {entry.note}</small>}
                  {asking && <small className="market-warning"> {hero.name} is using this.</small>}</span>
                <span className="market-price">{entry.each} each</span>
                <button type="button" className="secondary" disabled={busy || closed}
                  aria-label={`${asking ? "Yes, sell" : "Sell"} ${count > 1 ? count : "one"} ${entry.item} for ${entry.each}${count > 1 ? " each" : ""}`}
                  onClick={() => {
                    if (entry.in_use && !asking) { setConfirming(entry.item); return; }
                    setConfirming(null);
                    void trade(onSell, entry.item, count);
                  }}>{asking ? "Sell anyway" : count > 1 ? `Sell ${count}` : "Sell"}</button>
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
