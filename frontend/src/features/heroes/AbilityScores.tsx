import { Dices } from "lucide-react";
import { useEffect, useState } from "react";

export const STANDARD_SET = [15, 14, 13, 12, 10, 8] as const;
const ABILITIES = [
  ["strength", "Strength"],
  ["dexterity", "Dexterity"],
  ["constitution", "Constitution"],
  ["intelligence", "Intelligence"],
  ["wisdom", "Wisdom"],
  ["charisma", "Charisma"]
] as const;
type Ability = (typeof ABILITIES)[number][0];
export type Scores = Record<Ability, number>;
type Mode = "recommended" | "standard" | "roll";

/** One ability score the D&D way: roll four d6 and keep the best three. */
export function rollAbility(random: () => number = Math.random): number {
  const dice = Array.from({ length: 4 }, () => Math.floor(random() * 6) + 1).sort((a, b) => b - a);
  return dice[0]! + dice[1]! + dice[2]!;
}

/**
 * Choose how a new hero's ability scores are set. Reports null for the class's recommended
 * scores, a full set once every ability has a number, or "incomplete" while arranging.
 */
export function AbilityScores({ onChange }: { onChange: (scores: Scores | null | "incomplete") => void }) {
  const [mode, setMode] = useState<Mode>("recommended");
  const [pool, setPool] = useState<number[]>([]);
  const [picked, setPicked] = useState<Partial<Record<Ability, number>>>({});

  useEffect(() => {
    if (mode === "recommended") return onChange(null);
    if (ABILITIES.some(([key]) => picked[key] === undefined) || pool.length !== 6) return onChange("incomplete");
    onChange(Object.fromEntries(ABILITIES.map(([key]) => [key, pool[picked[key]!]!])) as Scores);
  }, [mode, pool, picked, onChange]);

  function choose(next: Mode) {
    setMode(next);
    setPicked({});
    setPool(next === "standard" ? [...STANDARD_SET] : []);
  }

  const used = new Set(Object.values(picked));
  return (
    <div className="ability-scores">
      <label>
        <span>Ability scores</span>
        <select aria-label="How to set ability scores" value={mode} onChange={(event) => choose(event.target.value as Mode)}>
          <option value="recommended">Recommended for my class</option>
          <option value="standard">Arrange the standard set (15, 14, 13, 12, 10, 8)</option>
          <option value="roll">Roll 4d6, drop the lowest (once)</option>
        </select>
      </label>
      {mode === "roll" && pool.length === 0 && (
        <button type="button" className="secondary" onClick={() => setPool(Array.from({ length: 6 }, () => rollAbility()))}>
          <Dices size={16} aria-hidden="true" /> Roll my scores
        </button>
      )}
      {mode !== "recommended" && pool.length === 6 && (
        <div className="ability-scores-grid">
          {ABILITIES.map(([key, label]) => (
            <label key={key}>
              <span>{label}</span>
              <select aria-label={label} value={picked[key] ?? ""}
                onChange={(event) => setPicked({ ...picked, [key]: event.target.value === "" ? undefined : Number(event.target.value) })}>
                <option value="">–</option>
                {pool.map((value, index) => (
                  <option key={index} value={index} disabled={used.has(index) && picked[key] !== index}>{value}</option>
                ))}
              </select>
            </label>
          ))}
        </div>
      )}
      {mode !== "recommended" && <small className="hint">Your background's increases are added on top.</small>}
    </div>
  );
}
