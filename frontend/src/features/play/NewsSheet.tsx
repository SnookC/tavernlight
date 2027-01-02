import { Newspaper } from "lucide-react";
import { useState } from "react";
import { Dialog } from "../../components/Dialog";
import { PanelTitle } from "../../components/PanelTitle";
import type { News, Sheet } from "../../types";

/** The town's own sheet, for two coppers. What you've been doing is in it, as told by somebody who wasn't there. */
export function NewsPanel({ news, onBuy, disabled }: { news: News | null | undefined; onBuy: () => Promise<Sheet>; disabled?: boolean }) {
  const [reading, setReading] = useState<Sheet | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!news || !(news.sale || news.sheet)) return null;
  const buy = async () => {
    setBusy(true);
    setError("");
    try { setReading(await onBuy()); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  return <section className="rail-panel">
    <PanelTitle id="news" icon={<Newspaper size={16} aria-hidden="true" />}>{news.sale?.title ?? news.sheet?.title}</PanelTitle>
    {news.sale && <>
      <p className="news-teaser">A boy is shouting: “{news.sale.headline}!”</p>
      <button type="button" className="secondary" disabled={disabled || busy} onClick={() => void buy()}>Buy it ({news.sale.price})</button>
    </>}
    {news.sheet && <button type="button" className="link-button" onClick={() => setReading(news.sheet)}>{news.sale ? "Read the last one again" : "Read it again"}</button>}
    {error && <p role="alert" className="error-text">{error}</p>}
    {reading && <NewsDialog sheet={reading} onClose={() => setReading(null)} />}
  </section>;
}

export function NewsDialog({ sheet, onClose }: { sheet: Sheet; onClose: () => void }) {
  const [lead, ...others] = sheet.stories;
  return <Dialog titleId="news-title" onClose={onClose} className="news-dialog">
    <article className="news-sheet">
      <header>
        <h2 id="news-title">{sheet.title}</h2>
        <p><span>No. {sheet.number}</span><em>{sheet.motto}</em><span>Two coppers</span></p>
      </header>
      {lead && <section className="news-lead"><h3>{lead.headline}</h3><p>{lead.text}</p></section>}
      <div className="news-columns">
        {others.map((one) => <section key={one.headline}><h4>{one.headline}</h4><p>{one.text}</p></section>)}
        {sheet.wanted.length > 0 && <section><h4>WORK TO BE HAD</h4>{sheet.wanted.map((one) => <p key={one}>{one}</p>)}</section>}
        <section><h4>SMALL NOTICES</h4>{sheet.notices.map((one) => <p key={one}>{one}</p>)}</section>
        <section><h4>A LETTER TO THE EDITOR</h4><p>{sheet.letter.text}</p><p className="news-signed">{sheet.letter.signed}</p></section>
        <section><h4>{sheet.advice.headline}</h4><p>{sheet.advice.text}</p></section>
        <section><h4>THE WEATHER</h4><p>Today: {sheet.weather}. Tomorrow: we'll see.</p></section>
      </div>
      <button type="button" className="secondary" data-dialog-initial-focus onClick={onClose}>Fold it up</button>
    </article>
  </Dialog>;
}
