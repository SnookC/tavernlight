import { useState } from "react";
import { Mic } from "lucide-react";
import { errorMessage, getJson } from "../../lib/api";
import type { ModelSettings, RehearsalAudition } from "../../types";

/** Those that can tell stories: not the one that reads the lore books, and not the one who tells them now. */
export const loadOthers = async (): Promise<string[]> => {
  const { models, chat_model, embed_model } = await getJson<ModelSettings>("/settings/models");
  const reads = (name: string) => /embed|bge-|minilm/i.test(name) || name === embed_model;
  return models.map((one) => one.name).filter((name) => name !== chat_model && !reads(name));
};

const DAY = new Intl.DateTimeFormat("en-US", { month: "long", day: "numeric" });

function Result({ one }: { one: RehearsalAudition }) {
  return <li><strong>{one.model}</strong><small>{DAY.format(new Date(one.when))}, beside {one.beside}</small>
    <p>{one.verdict}</p>
    <table><thead><tr><th scope="col">In {one.scenes} scenes</th><th scope="col">{one.model}</th><th scope="col">{one.beside}</th></tr></thead>
      <tbody>
        <tr><th scope="row">With a mistake</th><td>{one.bad}</td><td>{one.bad_beside}</td></tr>
        <tr><th scope="row">Seconds for a scene</th><td>{one.seconds}</td><td>{one.seconds_beside}</td></tr>
        <tr><th scope="row">Words in a scene</th><td>{one.words}</td><td>{one.words_beside}</td></tr>
        {one.wrong.map(([name, theirs, mine]) => <tr key={name}><th scope="row">{name}</th><td>{theirs}</td><td>{mine}</td></tr>)}
      </tbody></table></li>;
}

/** Is there a better storyteller for this PC? Both tell the same scenes, and then there's something to go by. */
export function AuditionPanel({ auditions, running, onAudition, load = loadOthers }: {
  auditions: RehearsalAudition[];
  running: boolean;
  onAudition: (model: string) => void;
  load?: () => Promise<string[]>;
}) {
  const [others, setOthers] = useState<string[] | null>(null);
  const [error, setError] = useState("");
  const open = async (isOpen: boolean) => {
    if (!isOpen || others) return;
    try { setOthers(await load()); } catch (failure) { setError(errorMessage(failure)); }
  };
  return <div className="rehearsal-audition">
    {auditions.length > 0 && <><h4>Auditions</h4><ul>{auditions.map((one) => <Result key={one.model} one={one} />)}</ul></>}
    {!running && <details onToggle={(event) => void open(event.currentTarget.open)}>
      <summary><Mic size={15} aria-hidden="true" /> Let another storyteller audition</summary>
      <p className="hint">It tells twenty scenes that yours has told as well. You see who makes fewer mistakes and who is faster, and a few pairs to read wait for you under &ldquo;Which one reads better?&rdquo;. It takes about half an hour, and nothing is changed: you choose your storyteller above.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {others?.length === 0 && <p className="hint">No other storyteller is installed on this PC.</p>}
      {others && others.length > 0 && <div className="rehearsal-lengths" role="group" aria-label="Who auditions">
        {others.map((name) => <button type="button" className="secondary" key={name} onClick={() => onAudition(name)}>{name}</button>)}</div>}
    </details>}
  </div>;
}
