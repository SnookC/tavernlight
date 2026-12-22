import { useEffect, useState } from "react";
import { errorMessage } from "../../lib/api";

export interface HealOption {
  healer_id: number;
  healer: string;
  method: string;
  label: string;
  cost: string;
  self_only: boolean;
}

type Hero = { id: number; name: string; current_hp: number; max_hp: number };

/** Healing between fights: potions, healing spells and Lay on Hands, with what each costs. */
export function PatchUp({ heroes, load, onHeal }: {
  heroes: Hero[];
  load: () => Promise<HealOption[]>;
  onHeal: (healerId: number, method: string, targetId: number) => Promise<string>;
}) {
  const [options, setOptions] = useState<HealOption[]>([]);
  const [targets, setTargets] = useState<Record<string, number>>({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const wounded = heroes.filter((hero) => hero.current_hp < hero.max_hp);
  const hpKey = heroes.map((hero) => `${hero.id}:${hero.current_hp}`).join(",");

  useEffect(() => {
    let live = true;
    if (!wounded.length) { setOptions([]); return; }
    load().then((items) => { if (live) setOptions(items); }).catch(() => { if (live) setOptions([]); });
    return () => { live = false; };
  }, [hpKey, load]);

  const rows = options
    .map((option) => {
      const choices = option.self_only ? wounded.filter((hero) => hero.id === option.healer_id) : wounded;
      return { option, choices };
    })
    .filter((row) => row.choices.length > 0);
  if (!message && (!wounded.length || !rows.length)) return null;

  async function heal(option: HealOption, targetId: number) {
    setBusy(true);
    try {
      setMessage(await onHeal(option.healer_id, option.method, targetId));
    } catch (error) {
      setMessage(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="patch-up">
      <h3>Patch up</h3>
      {wounded.length > 0 && <p className="muted">Heal between fights without resting. It costs the same as in a fight.</p>}
      {wounded.length === 0 && <p className="muted">Everyone is at full health.</p>}
      <ul>
        {rows.map(({ option, choices }) => {
          const key = `${option.healer_id}-${option.method}`;
          const picked = targets[key];
          const chosen = picked !== undefined && choices.some((hero) => hero.id === picked) ? picked : choices[0]!.id;
          return (
            <li key={key}>
              <button type="button" className="secondary" disabled={busy} aria-label={`${option.healer}: ${option.label}`}
                onClick={() => void heal(option, chosen)}>
                {option.healer}: {option.label}
              </button>
              {!option.self_only && (
                <select aria-label={`Who ${option.healer} heals with ${option.label}`} value={chosen}
                  onChange={(event) => setTargets({ ...targets, [key]: Number(event.target.value) })}>
                  {choices.map((hero) => (
                    <option key={hero.id} value={hero.id}>{hero.name} ({hero.current_hp}/{hero.max_hp})</option>
                  ))}
                </select>
              )}
              <small>{option.cost}</small>
            </li>
          );
        })}
      </ul>
      {message && <p role="status">{message}</p>}
    </div>
  );
}
