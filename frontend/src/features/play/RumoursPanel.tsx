import { Ear } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";

/** Leads the hero could chase. Following one only fills in your next move; you can change it. */
export function RumoursPanel({ rumours, onListen, onFollow, disabled = false, alone = false }: {
  rumours: string[];
  onListen: () => Promise<void> | void;
  onFollow: (move: string) => void;
  disabled?: boolean;
  /** Out in the wild with nobody to gossip with. */
  alone?: boolean;
}) {
  const [listening, setListening] = useState(false);
  const label = rumours.length ? "Listen for new rumours" : "Listen for rumours";
  return (
    <section className="rail-panel rumours-panel">
      <PanelTitle id="rumours" icon={<Ear size={16} aria-hidden="true" />}>Rumours</PanelTitle>
      <p className="panel-help">{alone ? "There's nobody out here to hear a rumour from. Try a town, an inn or a traveller."
        : "Need a lead? Hear what people are saying around here. Rumours can be wrong."}</p>
      {rumours.length > 0 && <ul className="rumour-list">
        {rumours.map((lead) => <li key={lead}>
          <span>{lead}</span>
          <button type="button" className="link-button" aria-label={`Follow: ${lead}`} disabled={disabled}
            onClick={() => onFollow(`I look into the rumour: ${lead}`)}>Follow</button>
        </li>)}
      </ul>}
      <button type="button" className="secondary" disabled={disabled || listening || alone}
        onClick={async () => { setListening(true); try { await onListen(); } finally { setListening(false); } }}>
        {listening ? "Listening..." : label}
      </button>
    </section>
  );
}
