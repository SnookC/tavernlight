import { Swords } from "lucide-react";
import { weaponsIn } from "../../lib/weapons";

/** Which weapon the hero fights with: the first in the pack. Changeable between fights. */
export function WeaponPicker({ name, entries, inFight, onWield, untrained = [], magic = [] }: {
  name: string;
  untrained?: string[];
  /** Magic weapons with names of their own: "flame tongue rapier", "sun blade". */
  magic?: string[];
  entries: string[];
  inFight: boolean;
  onWield: (item: string) => void | Promise<void>;
}) {
  const weapons = weaponsIn(entries, magic);
  if (weapons.length < 2) return null;
  const id = `wield-${name.replace(/[^a-z0-9]+/gi, "-")}`;
  return (
    <div className="weapon-picker">
      <Swords size={14} aria-hidden="true" />
      <label htmlFor={id}>Fights with</label>
      <select id={id} value={weapons[0]} disabled={inFight}
        title={inFight ? "Change weapons between fights." : undefined}
        onChange={(event) => void onWield(event.target.value)}>
        {weapons.map((weapon) => <option key={weapon} value={weapon}>
          {untrained.includes(weapon.replace(/^\+[1-3]\s+/, "")) ? `${weapon} (untrained: no proficiency bonus)` : weapon}</option>)}
      </select>
    </div>
  );
}
