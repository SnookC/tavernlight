import { Coins, Crown, Hammer, Heart, Scale, Swords, Users, Wheat } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { LandOffer, Realm, RealmHolding, RealmMove } from "../../types";
import { RealmMap } from "./RealmMap";
import { Told } from "../../components/Told";

const gp = (sum: number) => `${sum.toLocaleString("en-US")} gp`;

function useMove(onAct: (move: RealmMove) => Promise<string>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const act = async (move: RealmMove) => {
    setBusy(true); setError("");
    try { await onAct(move); return true; } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); return false; } finally { setBusy(false); }
  };
  return { busy, error, act };
}

function Meter({ icon, name, value }: { icon: React.ReactNode; name: string; value: number }) {
  return <div className="realm-meter" data-low={value < 2.5 || undefined}><span>{icon}{name}</span><div role="meter" aria-label={name} aria-valuemin={0} aria-valuemax={10} aria-valuenow={Math.round(value)}><i style={{ width: `${value * 10}%` }} /></div><b>{Math.round(value)}</b></div>;
}

function Offer({ offer, purse, spoken, disabled, onTake }: { spoken: string; offer: LandOffer; purse: number; disabled: boolean; onTake: (style: "he" | "she") => void }) {
  const [style, setStyle] = useState<"he" | "she">(spoken === "she" ? "she" : "he");
  return (
    <article className="realm-offer">
      <header><strong>{offer.name}</strong><span>{offer.price ? gp(offer.price) : "Free"}</span></header>
      <p>{offer.told}</p>
      <small>{offer.country}. {offer.villages} villages, {offer.folk.toLocaleString("en-US")} people. Love {offer.love}, order {offer.order}, grain {offer.grain}.</small>
      <div className="job-actions">
        <button type="button" className="primary" disabled={disabled || purse < offer.price} onClick={() => onTake(style)}><Crown size={14} aria-hidden="true" />{offer.price ? "Buy it" : "Take it"}</button>
        <label>As <select value={style} onChange={(event) => setStyle(event.target.value as "he" | "she")} aria-label={`Title in ${offer.name}`}><option value="he">Baron, one day</option><option value="she">Baroness, one day</option></select></label>
      </div>
    </article>
  );
}

/** Somebody with a hat in both hands. */
export function PetitionCard({ realm, disabled = false, onAct }: { realm: Realm; disabled?: boolean; onAct: (move: RealmMove) => Promise<string> }) {
  const { busy, error, act } = useMove(onAct);
  const card = realm.card;
  if (!card) return null;
  return (
    <section className="petition-card" data-crisis={card.crisis || undefined} aria-label={card.title}>
      <header><small>{realm.name} · {card.crisis ? "this can't wait" : "somebody would like a word"}</small><strong>{card.title}</strong></header>
      <p className="petition-who">{card.who.charAt(0).toUpperCase() + card.who.slice(1)}.</p>
      <p className="voyage-told"><Told>{card.told}</Told></p>
      <div className="chase-moves">{card.ways.map((way, index) => (
        <button key={way.label} type="button" className="secondary" disabled={disabled || busy || !way.can} title={way.can ? undefined : "The coffers haven't got it"} onClick={() => void act({ do: "answer", way: index })}><span><Told>{way.label}</Told></span>{way.how && <small>{way.how}</small>}</button>))}</div>
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}

/** The chair, and everything that comes with it. */
export function RealmPanel({ holding, spoken = "", disabled = false, onAct }: { spoken?: string; holding: RealmHolding; disabled?: boolean; onAct: (move: RealmMove) => Promise<string> }) {
  const { busy, error, act } = useMove(onAct);
  const [sum, setSum] = useState("");
  const [name, setName] = useState<string | null>(null);
  const [leaving, setLeaving] = useState(false);
  const [marching, setMarching] = useState(false);
  const { land, offers, purse } = holding;
  const stop = disabled || busy;
  if (!land) return (
    <section className="rail-panel realm-panel">
      <PanelTitle id="realm" icon={<Crown size={16} aria-hidden="true" />}>A land of your own</PanelTitle>
      <p>There are three to be had just now. Each comes with a chair, a steward, and everybody who lives there.</p>
      {offers.map((offer) => <Offer key={`${offer.key} ${spoken}`} spoken={spoken} offer={offer} purse={purse} disabled={stop} onTake={(style) => void act({ do: "take", what: `${offer.key}:${style}` })} />)}
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
  const amount = Math.max(0, Math.floor(Number(sum.replaceAll(",", "")) || 0));
  const closed = stop || !land.here;
  const open = land.works.filter((work) => !work.stands), stands = land.works.length - open.length;
  return (
    <section className="rail-panel realm-panel">
      <PanelTitle id="realm" icon={<Crown size={16} aria-hidden="true" />}>{land.title} of {land.name}</PanelTitle>
      <RealmMap realm={land} />
      <div className="realm-meters">
        <Meter icon={<Heart size={14} aria-hidden="true" />} name="Love" value={land.love} />
        <Meter icon={<Scale size={14} aria-hidden="true" />} name="Order" value={land.order} />
        <Meter icon={<Wheat size={14} aria-hidden="true" />} name="Grain" value={land.grain} />
      </div>
      <p className="realm-mood">{land.mood}.</p>
      <p className="realm-sums"><span><Users size={14} aria-hidden="true" />{land.folk.toLocaleString("en-US")} people</span><span><Coins size={14} aria-hidden="true" />{gp(land.gold)} in the coffers, about {gp(land.week)} a week</span></p>
      {!land.here && <p className="panel-help">You're a long way from any messenger. Things can be settled when you're back among people.</p>}
      {land.war && <p className="realm-war" style={{ "--foe": land.war.color } as React.CSSProperties}><Swords size={15} aria-hidden="true" /><span><strong>War with {land.war.short}</strong>, about {land.war.why}. {land.war.stage === "letter" ? "There's a letter to answer, beside the story." : land.war.stage === "ready" ? `They'll be here in ${land.war.weeks} ${land.war.weeks === 1 ? "week" : "weeks"}. What you do until then is beside the story.` : land.war.stage === "field" ? "They're here." : "It's over, and somebody has to count."}</span></p>}
      {land.here && <PetitionCard realm={land} disabled={disabled} onAct={onAct} />}
      {land.fight && <p className="panel-help">It has come to blows. What comes of it goes by who wins.</p>}
      <fieldset className="realm-tax" disabled={closed}><legend>Taxes</legend>{land.taxes.map((tax) => <button key={tax.key} type="button" className={tax.key === land.tax ? "primary" : "secondary"} aria-pressed={tax.key === land.tax} title={tax.note} onClick={() => void act({ do: "tax", what: tax.key })}>{tax.name}</button>)}</fieldset>
      <div className="realm-gold">
        <label>Gold <input inputMode="numeric" value={sum} placeholder="0" aria-label="How much gold" onChange={(event) => setSum(event.target.value)} /></label>
        <button type="button" className="secondary" disabled={closed || !amount || amount > land.gold} onClick={() => void act({ do: "gold", gold: amount }).then((done) => { if (done) setSum(""); })}>Take out</button>
        <button type="button" className="secondary" disabled={closed || !amount || amount > purse} onClick={() => void act({ do: "gold", gold: -amount }).then((done) => { if (done) setSum(""); })}>Put in</button>
      </div>
      <h4><Hammer size={14} aria-hidden="true" /> Built: {stands} of {land.works.length}</h4>
      {land.building && <p className="realm-building">{land.building.name}: {land.building.left} {land.building.left === 1 ? "week" : "weeks"} to go.</p>}
      <ul className="realm-works">{open.map((work) => <li key={work.key}><div><strong>{work.name}</strong><small>{work.does}. {work.weeks} weeks.</small></div><button type="button" className="secondary" disabled={closed || Boolean(land.building) || land.gold < work.price || land.building?.key === work.key} aria-label={`Build ${work.name.toLowerCase()} for ${gp(work.price)}`} onClick={() => void act({ do: "build", what: work.key })}>{gp(work.price)}</button></li>)}</ul>
      {land.next && <p className="panel-help">{land.next.title}, with {land.next.folk.toLocaleString("en-US")} people and {land.next.works} things built.</p>}
      {land.log.length > 0 && <details className="realm-log"><summary>What's been going on</summary><ol className="chase-log">{land.log.map((line, index) => <li key={index}><Told>{line}</Told></li>)}</ol></details>}
      {!land.war && Boolean(land.peace) && <p className="panel-help">There's a paper that says peace with {land.neighbor}, for {land.peace} more {land.peace === 1 ? "week" : "weeks"}.</p>}
      {land.may_march && (marching
        ? <p className="war-early">A letter to {land.neighbor}, about something small, and in four weeks a war. Love −1. <button type="button" className="secondary" disabled={closed} onClick={() => void act({ do: "war", what: "declare" }).then(() => setMarching(false))}>Send it</button> <button type="button" className="link-button" onClick={() => setMarching(false)}>No</button></p>
        : <button type="button" className="link-button" disabled={closed} onClick={() => setMarching(true)}>Go to war with {land.neighbor}</button>)}
      <div className="realm-foot">
        {name === null ? <button type="button" className="link-button" disabled={closed} onClick={() => setName(land.name)}>Call it something else</button>
          : <form onSubmit={(event) => { event.preventDefault(); void act({ do: "name", what: name }).then((done) => { if (done) setName(null); }); }}><input value={name} maxLength={40} aria-label="The name of your land" onChange={(event) => setName(event.target.value)} /><button type="submit" className="secondary" disabled={closed}>Call it that</button></form>}
        <button type="button" className="link-button" disabled={closed} onClick={() => void act({ do: "style", what: land.style === "she" ? "he" : "she" })}>{land.style === "she" ? "Baron, not baroness" : "Baroness, not baron"}</button>
        {leaving ? <span>Give it back to the crown, for good? <button type="button" className="link-button" disabled={closed} onClick={() => void act({ do: "give_back" })}>Yes</button> <button type="button" className="link-button" onClick={() => setLeaving(false)}>No</button></span>
          : <button type="button" className="link-button" disabled={closed} onClick={() => setLeaving(true)}>Give it back</button>}
      </div>
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
