import {
  Axe, Crosshair, Eye, Flame, HandFist, Leaf, Music, Shield, Sun, Sword, Swords, Target, WandSparkles,
  type LucideIcon
} from "lucide-react";

const ICONS: Record<string, { icon: LucideIcon; tone: string }> = {
  Fighter: { icon: Swords, tone: "#c9a227" },
  Barbarian: { icon: Axe, tone: "#d9663b" },
  Paladin: { icon: Shield, tone: "#e8d27a" },
  Monk: { icon: HandFist, tone: "#7ac6a6" },
  Rogue: { icon: Target, tone: "#9aa3b5" },
  Ranger: { icon: Crosshair, tone: "#6fae5a" },
  Cleric: { icon: Sun, tone: "#f2d16b" },
  Druid: { icon: Leaf, tone: "#5fb36b" },
  Wizard: { icon: WandSparkles, tone: "#8fa8ff" },
  Sorcerer: { icon: Flame, tone: "#ff8a5c" },
  Warlock: { icon: Eye, tone: "#b98cff" },
  Bard: { icon: Music, tone: "#ff9ec7" }
};

/** A small badge for a character's class, so a party reads at a glance. */
export function ClassIcon({ characterClass, size = 16 }: { characterClass: string; size?: number }) {
  const entry = ICONS[characterClass] ?? { icon: Sword, tone: "#c9a227" };
  const Icon = entry.icon;
  return (
    <span className="class-icon" title={characterClass} style={{ color: entry.tone }}>
      <Icon size={size} aria-hidden="true" />
    </span>
  );
}
