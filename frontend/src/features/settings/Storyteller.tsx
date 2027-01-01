import { BrainCircuit, Check, CircleStop, Download } from "lucide-react";
import { useState } from "react";
import type { StorytellerControls } from "../../hooks/useStoryteller";
import type { StorytellerChoice, StorytellerView } from "../../types";

export function gigabytes(bytes: number): string {
  const size = bytes / 1e9;
  return size >= 10 ? `${Math.round(size)} GB` : size >= 0.95 ? `${size.toFixed(1)} GB` : `${Math.max(1, Math.round(size * 1000))} MB`;
}

export function howLong(seconds: number | null): string {
  if (seconds === null) return "";
  if (seconds < 50) return "less than a minute left";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return minutes <= 1 ? "about a minute left" : `about ${minutes} minutes left`;
  const hours = Math.round(minutes / 30) / 2;
  return hours === 1 ? "about an hour left" : `about ${hours} hours left`;
}

function Choices({ choices, chosen, onChoose }: {
  choices: StorytellerChoice[]; chosen: string; onChoose: (key: string) => void;
}) {
  return <fieldset className="teller-choices"><legend className="sr-only">Which storyteller</legend>
    {choices.map((one) => <label key={one.key} className={one.key === chosen ? "chosen" : undefined}>
      <input type="radio" name="storyteller" value={one.key} checked={one.key === chosen} onChange={() => onChoose(one.key)} />
      <span><strong>{one.name}{one.best && <em>Best for this PC</em>}</strong>
        <span>{one.told}</span>
        {one.warning && <span className="teller-warning">{one.warning}</span>}
        <small>{one.here ? "It's here already" : `${gigabytes(one.bring)} to bring, once`}{!one.fits && " · there isn't enough room on the disk"}</small></span>
    </label>)}
  </fieldset>;
}

function Coming({ coming, onHalt }: { coming: NonNullable<StorytellerView["coming"]>; onHalt: () => void }) {
  const percent = coming.total ? Math.min(100, Math.floor((coming.done / coming.total) * 100)) : 0;
  const counting = coming.step === "engine" || coming.step === "model";
  return <div className="teller-coming">
    <p role="status"><strong>{coming.told}…</strong>
      {counting && <span>{gigabytes(coming.done)} of {gigabytes(coming.total)}{coming.left !== null && `, ${howLong(coming.left)}`}</span>}</p>
    <progress max={100} value={counting ? percent : undefined} aria-label="How much of the storyteller is here" />
    <button type="button" className="secondary" onClick={onHalt}><CircleStop size={15} aria-hidden="true" /> Stop for now</button>
  </div>;
}

/** Shown where the game begins, as long as there's nobody to tell the story. */
export function StorytellerCard({ teller, onHeroes }: { teller: StorytellerControls; onHeroes: () => void }) {
  const { view } = teller;
  const [picked, setPicked] = useState("");
  if (!view || view.state === "ready" || view.state === "elsewhere") return null;
  if (view.state === "asleep") {
    return <section className="teller-card" aria-label="Your storyteller"><p role="status"><BrainCircuit size={18} aria-hidden="true" /> The storyteller is waking up…</p></section>;
  }
  const best = view.choices.find((one) => one.best)?.key ?? "small";
  const chosen = view.choices.find((one) => one.key === (picked || best));
  return <section className="teller-card" aria-labelledby="teller-title">
    <header><BrainCircuit size={22} aria-hidden="true" /><h2 id="teller-title">{view.state === "coming" ? "Your storyteller is on its way" : "Your table needs a storyteller"}</h2></header>
    {view.state === "coming" && view.coming
      ? <><Coming coming={view.coming} onHalt={() => void teller.halt()} />
        <p className="hint">You can leave the game open and do something else, or <button type="button" className="link-button" onClick={onHeroes}>make your hero</button> in the meantime.</p></>
      : <>
        <p>It&rsquo;s the AI that plays your Game Master. It lives on this PC: nothing that you write leaves it, and there&rsquo;s nothing to pay.
          {view.card ? ` Your graphics card is the ${view.card.name}, with ${view.card.gigabytes} GB.` : " There's no graphics card here that could help."}</p>
        {view.failed && <p className="error" role="alert">{view.failed}</p>}
        {teller.error && <p className="error" role="alert">{teller.error}</p>}
        {view.can_bring && chosen ? <>
          <Choices choices={view.choices} chosen={chosen.key} onChoose={setPicked} />
          <button type="button" className="primary" disabled={!chosen.fits} onClick={() => void teller.bring(chosen.key)}>
            <Download size={16} aria-hidden="true" /> {view.failed ? "Try again" : chosen.here ? "Use it" : `Bring it here (${gigabytes(chosen.bring)})`}</button>
        </> : <p>Install Ollama from ollama.com and start it. The game finds it by itself.</p>}
      </>}
  </section>;
}

/** In the settings: another one, whenever you like. */
export function StorytellerSettings({ teller }: { teller: StorytellerControls }) {
  const { view } = teller;
  const [picked, setPicked] = useState("");
  if (!view || view.state === "elsewhere" || !view.choices.length) return null;
  const now = view.choices.find((one) => one.model === view.model);
  const chosen = view.choices.find((one) => one.key === picked) ?? now ?? view.choices.find((one) => one.best);
  if (!chosen) return null;
  const same = now?.key === chosen.key && chosen.here;
  return <section className="settings-section teller-settings">
    <div><h3>Your storyteller</h3><p>{view.card ? `${view.card.name}, ${view.card.gigabytes} GB` : "No graphics card that could help"}{view.own ? " · the game's own engine" : ""}</p></div>
    {view.state === "coming" && view.coming ? <Coming coming={view.coming} onHalt={() => void teller.halt()} /> : <>
      <Choices choices={view.choices} chosen={chosen.key} onChoose={setPicked} />
      {view.note && <p className="hint">{view.note}</p>}
      {(teller.error || view.failed) && <p className="error" role="alert">{teller.error || view.failed}</p>}
      <button type="button" className="primary" disabled={same || !chosen.fits || !view.can_bring && !chosen.here} onClick={() => void teller.bring(chosen.key)}>
        {same ? <><Check size={16} aria-hidden="true" /> This one tells your story</> : chosen.here ? "Use this one" : <><Download size={16} aria-hidden="true" /> Bring it and use it ({gigabytes(chosen.bring)})</>}</button>
      {view.own ? view.theirs && <p className="hint">The game runs it with an engine of its own. <button type="button" className="link-button" onClick={() => void teller.goBack()}>Go back to Ollama</button></p>
        : view.state === "ready" && view.can_bring && <p className="hint">It runs in your Ollama. If that makes trouble, the game can <button type="button" className="link-button" onClick={() => void teller.bring(now?.key ?? chosen.key, true)}>bring an engine of its own</button> (about 2 GB, with the same storytellers).</p>}
    </>}
  </section>;
}
