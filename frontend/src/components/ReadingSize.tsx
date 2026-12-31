import { ambienceOn, setAmbience } from "../lib/ambience";
import { useState } from "react";
import { diceSoundOn, setDiceSound } from "./DiceTray";

const KEY = "tavernlight.readingSize";
const SIZES = [
  { id: "smaller", label: "Smaller", scale: "0.9" },
  { id: "normal", label: "Normal", scale: "1" },
  { id: "larger", label: "Larger", scale: "1.15" },
  { id: "largest", label: "Largest", scale: "1.3" }
] as const;
type SizeId = (typeof SIZES)[number]["id"];

function saved(): SizeId {
  try {
    const value = localStorage.getItem(KEY);
    return SIZES.some((size) => size.id === value) ? (value as SizeId) : "normal";
  } catch {
    return "normal";
  }
}

function apply(id: SizeId) {
  const size = SIZES.find((item) => item.id === id) ?? SIZES[1];
  document.documentElement.style.setProperty("--story-scale", size.scale);
}

/** Call once at startup so the story opens at the size the player chose. */
export function applySavedReadingSize() {
  apply(saved());
}

export function ReadingSize() {
  const [current, setCurrent] = useState<SizeId>(saved);
  function choose(id: SizeId) {
    setCurrent(id);
    apply(id);
    try { localStorage.setItem(KEY, id); } catch { /* storage unavailable: still applied for now */ }
  }
  return (
    <fieldset className="reading-size">
      <legend>Story text size</legend>
      {SIZES.map((size) => (
        <label key={size.id} className={current === size.id ? "chosen" : undefined}>
          <input type="radio" name="reading-size" value={size.id} checked={current === size.id}
            onChange={() => choose(size.id)} />
          <span>{size.label}</span>
        </label>
      ))}
    </fieldset>
  );
}

export function DiceSoundToggle() {
  const [on, setOn] = useState(diceSoundOn);
  return (
    <label className="dice-sound-toggle">
      <input type="checkbox" checked={on} onChange={(event) => { setOn(event.target.checked); setDiceSound(event.target.checked); }} />
      <span>Dice sound</span>
    </label>
  );
}

export function AmbienceToggle() {
  const [on, setOn] = useState(ambienceOn);
  return (
    <label className="dice-sound-toggle" title="The weather, the sea, birds and crickets, a fire, a crowd, drips in caves, and drums under a fight">
      <input type="checkbox" checked={on} onChange={(event) => { setOn(event.target.checked); setAmbience(event.target.checked); }} />
      <span>Ambient sound</span>
    </label>
  );
}
