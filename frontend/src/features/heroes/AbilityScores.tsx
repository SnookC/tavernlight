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
type Mode = "recommended" | "standard" | "points" | "roll";

/** What each score costs when scores are bought (2024 rules: 27 points, 8 to 15 before increases). */
export const COSTS: Record<number, number> = { 8: 0, 9: 1, 10: 2, 11: 3, 12: 4, 13: 5, 14: 7, 15: 9 };
export const POINTS = 27;
const LOWEST = Object.fromEntries(ABILITIES.map(([key]) => [key, 8])) as Scores;

export const pointsSpent = (scores: Scores) => Object.values(scores).reduce((sum, value) => sum + COSTS[value]!, 0);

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
  const [bought, setBought] = useState<Scores>(LOWEST);

  useEffect(() => {
    if (mode === "recommended") return onChange(null);
    if (mode === "points") return onChange(pointsSpent(bought) <= POINTS ? bought : "incomplete");
    if (ABILITIES.some(([key]) => picked[key] === undefined) || pool.length !== 6) return onChange("incomplete");
    onChange(Object.fromEntries(ABILITIES.map(([key]) => [key, pool[picked[key]!]!])) as Scores);
  }, [mode, pool, picked, bought, onChange]);

  function choose(next: Mode) {
    setMode(next);
    setPicked({});
    setPool(next === "standard" ? [...STANDARD_SET] : []);
  }

  const used = new Set(Object.values(picked));
  const left = POINTS - pointsSpent(bought);
  return (
    <div className="ability-scores">
      <label>
        <span>Ability scores</span>
        <select aria-label="How to set ability scores" value={mode} onChange={(event) => choose(event.target.value as Mode)}>
          <option value="recommended">Recommended for my class</option>
          <option value="standard">Arrange the standard set (15, 14, 13, 12, 10, 8)</option>
          <option value="points">Buy them with 27 points (8 to 15)</option>
          <option value="roll">Roll 4d6, drop the lowest (once)</option>
        </select>
      </label>
      {mode === "roll" && pool.length === 0 && (
        <button type="button" className="secondary" onClick={() => setPool(Array.from({ length: 6 }, () => rollAbility()))}>
          <Dices size={16} aria-hidden="true" /> Roll my scores
        </button>
      )}
      {mode === "points" && <>
        <div className="ability-scores-grid">
          {ABILITIES.map(([key, label]) => (
            <label key={key}>
              <span>{label}</span>
              <select aria-label={label} value={bought[key]} onChange={(event) => setBought({ ...bought, [key]: Number(event.target.value) })}>
                {Object.entries(COSTS).map(([value, cost]) => (
                  <option key={value} value={value} disabled={cost - COSTS[bought[key]]! > left}>{value} ({cost} pts)</option>
                ))}
              </select>
            </label>
          ))}
        </div>
        <small className="hint" role="status">{left} of {POINTS} points left.</small>
      </>}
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
