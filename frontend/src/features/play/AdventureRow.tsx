import { useState } from "react";
import type { CampaignDetail, PlotPull } from "../../types";

/** The adventure in the Journal: which one, how far along, how firmly the GM steers, and what's next. */
export function AdventureRow({ adventure, disabled = false, onSetPlotPull, onTurnThePage, onChoose }: {
  adventure: NonNullable<CampaignDetail["adventure"]> | null;
  disabled?: boolean;
  onSetPlotPull?: (pull: PlotPull) => Promise<void>;
  onTurnThePage?: () => Promise<void>;
  onChoose?: () => void;
}) {
  const [asking, setAsking] = useState(false);
  const ready = adventure?.story !== undefined;
  return (
    <>
      <span>{adventure ? adventure.book : "Free play"}
        {ready && <small> {adventure?.finished ? "finished" : `part ${adventure?.part} of ${adventure?.parts}`}</small>}</span>
      {adventure && !adventure.finished && (
        <label>
          <span>Plot pull</span>
          <select aria-label="Plot pull" value={adventure.pull}
            onChange={(event) => void onSetPlotPull?.(event.target.value as PlotPull)}>
            <option value="loose">Loose: roam freely</option>
            <option value="normal">Normal</option>
            <option value="firm">Firm: stay on the story</option>
          </select>
        </label>
      )}
      {ready && !adventure?.finished && onTurnThePage && (asking
        ? <span className="quest-give-up" role="group" aria-label="Turn the page">
          <small>Only if this part is over and the GM hasn't noticed.</small>
          <button type="button" className="secondary" onClick={() => setAsking(false)}>Stay here</button>
          <button type="button" className="secondary" disabled={disabled}
            onClick={() => { setAsking(false); void onTurnThePage(); }}>Go on to the next part</button>
        </span>
        : <button type="button" className="link-button" onClick={() => setAsking(true)}>Is the story stuck?</button>)}
      {onChoose && <button type="button" className="link-button" disabled={disabled} onClick={onChoose}>
        {adventure && !adventure.finished ? "Choose another adventure" : "Choose an adventure"}</button>}
    </>
  );
}
