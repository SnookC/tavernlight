import { BookHeart } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";

/** The end of the tale, when the player says so: one last page, and a hero to keep for another. */
export function EndingPanel({ hero, ready, ended, disabled = false, onEnd, onKeep, onBook }: {
  hero: string;
  /** Enough has happened for a tale to end. */
  ready: boolean;
  ended: boolean;
  disabled?: boolean;
  onEnd: (wish: string) => Promise<string>;
  onKeep: () => Promise<string>;
  /** The whole tale as a book to keep. */
  onBook?: () => Promise<void>;
}) {
  const [wish, setWish] = useState("");
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState<"" | "end" | "keep" | "book">("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const act = async (what: "end" | "keep" | "book", run: () => Promise<string>) => {
    setBusy(what);
    setError("");
    try { setNote(await run()); setSure(false); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy("");
  };
  return (
    <section className="rail-panel ending-panel">
      <PanelTitle id="ending" icon={<BookHeart size={16} aria-hidden="true" />}>The end of the tale</PanelTitle>
      <p className="panel-help">{ended
        ? "The last page is written, at the end of your story. Nobody stops you from playing on."
        : ready ? "When you feel the story is told, the GM writes its last page: what became of you, your companions and the people you met."
          : "One day this tale will be told. Then you'll find its ending here."}</p>
      {ready && <>
        <label>
          <span>What would you like for {hero}? (optional)</span>
          <input value={wish} maxLength={300} placeholder="An inn by the sea. Peace, at last. One more secret."
            onChange={(event) => setWish(event.target.value)} />
        </label>
        <span className="job-actions">
          {sure
            ? <><button type="button" className="secondary" disabled={disabled || Boolean(busy)} onClick={() => void act("end", async () => { await onEnd(wish); return "The last page is in the story."; })}>
              {busy === "end" ? "Writing the last page…" : "Yes, write the last page"}</button>
              <button type="button" className="link-button" disabled={Boolean(busy)} onClick={() => setSure(false)}>Not yet</button></>
            : <button type="button" className="secondary" disabled={disabled || Boolean(busy)} onClick={() => setSure(true)}>{ended ? "Write another ending" : "End the tale"}</button>}
          <button type="button" className="link-button" disabled={disabled || Boolean(busy)} title="Level, gear, gold and feats go along"
            onClick={() => void act("keep", onKeep)}>Keep {hero} for another adventure</button>
          {onBook && <button type="button" className="link-button" disabled={Boolean(busy)} title="A page for your browser, with chapters, portraits and the people in it"
            onClick={() => void act("book", async () => { await onBook(); return "The book is in your Downloads."; })}>Download the book</button>}
        </span>
      </>}
      <p className="market-note" role="status">{note}</p>
      {error && <p className="error-text" role="alert">{error}</p>}
    </section>
  );
}
