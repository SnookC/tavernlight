import { useState } from "react";
import { BookOpen, X } from "lucide-react";
import { Dialog } from "../../components/Dialog";
import type { ReadyStory } from "../../types";
import { loadStories, StoryShelf, useStories } from "../campaigns/StoryShelf";

/** Bring a ready-made adventure into the campaign being played. */
export function AdventureDialog({ playing, leaving, load = loadStories, onTakeUp, onClose }: {
  playing: number | null;
  /** The unfinished adventure that would be left behind. */
  leaving: string | null;
  load?: () => Promise<ReadyStory[]>;
  onTakeUp: (number: number) => Promise<void>;
  onClose: () => void;
}) {
  const stories = useStories(load);
  const [chosen, setChosen] = useState<ReadyStory | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const takeUp = async () => {
    if (!chosen) return;
    setBusy(true);
    setError("");
    try { await onTakeUp(chosen.number); onClose(); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); setBusy(false); }
  };
  return (
    <Dialog titleId="adventure-title" onClose={onClose} className="confirm-dialog market-dialog adventure-dialog">
      <div className="modal-head"><div><span className="eyebrow">Your story so far stays</span>
        <h2 id="adventure-title"><BookOpen size={18} aria-hidden="true" /> Choose an adventure</h2></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close the adventures"><X size={17} /></button></div>
      <p className="panel-help">The GM brings it to you wherever you are, in the next few scenes. Foes are matched to your party, so any of them can be played at any level.</p>
      <StoryShelf stories={stories} chosen={chosen?.number ?? null} playing={playing} onChoose={setChosen} />
      {chosen && leaving && <p className="hint" role="note">This leaves {leaving} unfinished.</p>}
      {error && <p className="error-text" role="alert">{error}</p>}
      <div className="modal-actions"><button type="button" className="secondary" onClick={onClose}>Not now</button>
        <button type="button" className="primary inline-primary" disabled={!chosen || busy} onClick={() => void takeUp()}>
          {chosen ? `Begin ${chosen.title}` : "Begin"}</button></div>
    </Dialog>
  );
}
