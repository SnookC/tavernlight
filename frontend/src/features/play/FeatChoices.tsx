import { useState } from "react";
import { actionName } from "../../lib/resources";
import type { Character, FeatChoices } from "../../types";

const ABILITY_NAMES = ["strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"] as const;
const KIND_NAMES: [string, string][] = [["general", "General feats"], ["boon", "Epic boons"], ["origin", "Origin feats"]];

export type TakeFeat = (characterId: number, feat: string, ability: string) => Promise<void>;
export type PickSkill = (characterId: number, skill: string, expertise: boolean) => Promise<void>;

function pendingIncrease(character: Character): number {
  try {
    return Number(JSON.parse(character.resources_json || "{}").ability_increase_pending ?? 0);
  } catch {
    return 0;
  }
}

/** Everything a hero still has to choose: an origin feat, an ability increase or feat, skills. */
export function LevelChoices({ character, choices, onSpend, onTakeFeat, onPickSkill }: {
  character: Character;
  choices?: FeatChoices;
  onSpend?: (characterId: number, abilities: string[]) => Promise<void>;
  onTakeFeat?: TakeFeat;
  onPickSkill?: PickSkill;
}) {
  if (character.role !== "protagonist") return null;
  const origins = choices?.feats.filter((feat) => feat.kind === "origin") ?? [];
  const wantsOrigin = Boolean(choices && choices.origin > 0 && origins.length > 0);
  const others = choices?.feats.filter((feat) => !wantsOrigin || feat.kind !== "origin") ?? [];
  const skills = choices?.skill_picks ?? 0;
  const doubles = choices?.expertise_picks ?? 0;
  return <>
    {wantsOrigin && onTakeFeat && (
      <div className="ability-increase">
        <strong>Origin feat</strong>
        <small>By the 2024 rules a human starts with a feat of their choice.</small>
        <FeatPicker label={`${character.name}'s origin feat`} text="Feat" feats={origins}
          onTake={(feat, ability) => onTakeFeat(character.id, feat, ability)} />
      </div>
    )}
    {pendingIncrease(character) >= 2 && onSpend && (
      <AbilityIncrease character={character} feats={others} onSpend={onSpend} onTakeFeat={onTakeFeat} />
    )}
    {skills > 0 && onPickSkill && choices!.skills.length > 0 && (
      <SkillPicker title={skills === 1 ? "Choose a skill" : `Choose ${skills} skills`} label={`Skill for ${character.name}`}
        note="Training adds your proficiency bonus to its checks." options={choices!.skills} button="Train in this skill"
        onPick={(skill) => onPickSkill(character.id, skill, false)} />
    )}
    {doubles > 0 && onPickSkill && choices!.expertise.length > 0 && (
      <SkillPicker title="Choose a skill to master" label={`Double proficiency for ${character.name}`}
        note="Your proficiency bonus counts twice on its checks." options={choices!.expertise} button="Double this skill"
        onPick={(skill) => onPickSkill(character.id, skill, true)} />
    )}
  </>;
}

function AbilityIncrease({ character, feats, onSpend, onTakeFeat }: {
  character: Character;
  feats: FeatChoices["feats"];
  onSpend: (characterId: number, abilities: string[]) => Promise<void>;
  onTakeFeat?: TakeFeat;
}) {
  const [first, setFirst] = useState<string>("strength");
  const [second, setSecond] = useState<string>("strength");
  return (
    <div className="ability-increase">
      <strong>Ability increase: 2 points</strong>
      <small>+2 to one ability, or +1 to two. No score can go above 20.</small>
      <AbilitySelect label="First point" value={first} options={ABILITY_NAMES} onChange={setFirst} />
      <AbilitySelect label="Second point" value={second} options={ABILITY_NAMES} onChange={setSecond} />
      <button type="button" onClick={() => void onSpend(character.id, [first, second])}>Apply increase</button>
      {onTakeFeat && feats.length > 0 && (
        <FeatPicker label="Or take a feat" text="Or take a feat" feats={feats}
          onTake={(feat, ability) => onTakeFeat(character.id, feat, ability)} />
      )}
    </div>
  );
}

function AbilitySelect({ label, value, options, onChange }: {
  label: string;
  value: string;
  options: readonly string[];
  onChange: (value: string) => void;
}) {
  return (
    <label><span>{label}</span>
      <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map((name) => <option key={name} value={name}>{actionName(name)}</option>)}
      </select>
    </label>
  );
}

function FeatPicker({ label, text, feats, onTake }: {
  label: string;
  text: string;
  feats: FeatChoices["feats"];
  onTake: (feat: string, ability: string) => Promise<void>;
}) {
  const [key, setKey] = useState("");
  const [ability, setAbility] = useState("");
  const feat = feats.find((option) => option.key === key);
  const raises = feat?.abilities ?? [];
  const raised = raises.includes(ability) ? ability : raises[0] ?? "";
  const groups = KIND_NAMES.map(([kind, name]) => ({ name, feats: feats.filter((option) => option.kind === kind) }))
    .filter((group) => group.feats.length > 0);
  return (
    <div className="feat-choice">
      <label><span>{text}</span>
        <select aria-label={label} value={key} onChange={(event) => setKey(event.target.value)}>
          <option value="">Choose a feat…</option>
          {groups.length === 1
            ? groups[0]!.feats.map((option) => <option key={option.key} value={option.key}>{option.name}</option>)
            : groups.map((group) => (
              <optgroup key={group.name} label={group.name}>
                {group.feats.map((option) => <option key={option.key} value={option.key}>{option.name}</option>)}
              </optgroup>
            ))}
        </select>
      </label>
      {feat && <small>{feat.summary}</small>}
      {raises.length === 1 && <small>+1 {actionName(raised)}</small>}
      {raises.length > 1 && <AbilitySelect label="Ability to raise" value={raised} options={raises} onChange={setAbility} />}
      <button type="button" disabled={!feat} onClick={() => void onTake(key, raised)}>Take this feat</button>
    </div>
  );
}

function SkillPicker({ title, label, note, options, button, onPick }: {
  title: string;
  label: string;
  note: string;
  options: string[];
  button: string;
  onPick: (skill: string) => Promise<void>;
}) {
  const [picked, setPicked] = useState("");
  const skill = options.includes(picked) ? picked : "";
  return (
    <div className="ability-increase">
      <strong>{title}</strong>
      <small>{note}</small>
      <label><span>Skill</span>
        <select aria-label={label} value={skill} onChange={(event) => setPicked(event.target.value)}>
          <option value="">Choose a skill…</option>
          {options.map((name) => <option key={name} value={name}>{name}</option>)}
        </select>
      </label>
      <button type="button" disabled={!skill} onClick={() => void onPick(skill)}>{button}</button>
    </div>
  );
}
