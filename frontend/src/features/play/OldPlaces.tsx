import { Landmark } from "lucide-react";
import { PanelTitle } from "../../components/PanelTitle";
import type { OldPlace } from "../../types";

/** The dungeons that people speak of. Whoever goes finds the same rooms every time. */
export function OldPlaces({ places, disabled = false, onSay }: { places: OldPlace[]; disabled?: boolean; onSay: (words: string) => void }) {
  if (!places.length) return null;
  return (
    <section className="rail-panel old-places">
      <PanelTitle id="old-places" icon={<Landmark size={16} aria-hidden="true" />}>Old places</PanelTitle>
      <p className="panel-help">Dungeons that people speak of. The game draws the map as you explore, room by room, and what waits there suits your party.</p>
      <ul className="job-list">
        {places.map((place) => (
          <li key={place.title}>
            <strong>{place.title}</strong>
            <p>“{place.rumour}”</p>
            <small>{place.begun ? "You've been there, and it isn't finished." : `Takes ${place.length}.`}</small>
            <span className="job-actions"><button type="button" className="secondary" disabled={disabled} aria-label={`${place.begun ? "Go back there" : "Set out"}: ${place.title}`} onClick={() => onSay(place.say)}>{place.begun ? "Go back there" : "Set out"}</button></span>
          </li>
        ))}
      </ul>
    </section>
  );
}
