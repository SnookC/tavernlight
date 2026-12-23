const SKILL_ABILITY: Record<string, keyof Abilities> = {
  Acrobatics: "dexterity", "Animal Handling": "wisdom", Arcana: "intelligence", Athletics: "strength",
  Deception: "charisma", History: "intelligence", Insight: "wisdom", Intimidation: "charisma",
  Investigation: "intelligence", Medicine: "wisdom", Nature: "intelligence", Perception: "wisdom",
  Performance: "charisma", Persuasion: "charisma", Religion: "intelligence", "Sleight of Hand": "dexterity",
  Stealth: "dexterity", Survival: "wisdom"
};
const ABILITY_ORDER: (keyof Abilities)[] = ["strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"];

type Abilities = { strength: number; dexterity: number; constitution: number; intelligence: number; wisdom: number; charisma: number };
type Sheet = Abilities & { level: number; skills_json: string; saves_json: string };

function list(value: string): string[] {
  try { const parsed: unknown = JSON.parse(value || "[]"); return Array.isArray(parsed) ? parsed.map(String) : []; } catch { return []; }
}
const modifier = (score: number) => Math.floor((score - 10) / 2);
const proficiency = (level: number) => Math.floor((level - 1) / 4) + 2;
const signed = (value: number) => (value < 0 ? `−${Math.abs(value)}` : `+${value}`);
const title = (word: string) => word.charAt(0).toUpperCase() + word.slice(1);

export function skillBonus(character: Sheet, skill: string): number {
  const ability = SKILL_ABILITY[skill] ?? "strength";
  const trained = list(character.skills_json).some((item) => item.toLowerCase() === skill.toLowerCase());
  return modifier(character[ability]) + (trained ? proficiency(character.level) : 0);
}

export type SkillSheet = { bonuses: Record<string, number>; expertise: string[] };

/** Every skill and saving throw with the hero's bonus; trained ones are marked, Expertise starred. */
export function SkillsList({ character, sheet }: { character: Sheet; sheet?: SkillSheet }) {
  const trained = list(character.skills_json).map((item) => item.toLowerCase());
  const expert = (sheet?.expertise ?? []).map((item) => item.toLowerCase());
  const saves = list(character.saves_json).map((item) => item.toLowerCase());
  return (
    <div className="skills-list">
      <ul aria-label="Skills">
        {Object.keys(SKILL_ABILITY).map((skill) => (
          <li key={skill} className={trained.includes(skill.toLowerCase()) ? "proficient" : undefined}>
            <span>{skill}{expert.includes(skill.toLowerCase()) && <abbr title="Expertise: double proficiency"> ★</abbr>}</span>
            <b>{signed(sheet?.bonuses[skill] ?? skillBonus(character, skill))}</b>
          </li>
        ))}
      </ul>
      <ul aria-label="Saving throws">
        {ABILITY_ORDER.map((ability) => {
          const good = saves.includes(ability);
          return (
            <li key={ability} className={good ? "proficient" : undefined}>
              <span>{title(ability)} save</span>
              <b>{signed(modifier(character[ability]) + (good ? proficiency(character.level) : 0))}</b>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
