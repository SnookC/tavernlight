import { describe, expect, test } from "vitest";
import { readResources } from "./resources";

describe("readResources", () => {
  test("turns stored resources into readable sheet lines", () => {
    const json = JSON.stringify({
      hit_dice: 1,
      primary_ability: "wisdom",
      class_actions: ["weapon_attack", "sacred_flame", "cure_wounds", "hunters_mark"],
      spell_slots: { "1": 1, "2": 0 },
      class_uses: { second_wind: 1 }
    });
    expect(readResources(json)).toEqual([
      ["Hit dice", "1"],
      ["Spell slots left", "1st: 1 · 2nd: 0"],
      ["Uses left", "Second Wind: 1"],
      ["Actions & spells", "Weapon Attack, Sacred Flame, Cure Wounds, Hunter's Mark"]
    ]);
  });

  test("a rogue with no magic shows no empty spell line", () => {
    const json = JSON.stringify({ hit_dice: 1, class_actions: ["weapon_attack", "sneak_attack"], spell_slots: {}, class_uses: {} });
    expect(readResources(json)).toEqual([
      ["Hit dice", "1"],
      ["Actions & spells", "Weapon Attack, Sneak Attack"]
    ]);
  });

  test("inspiration shows when the hero has it", () => {
    expect(readResources(JSON.stringify({ inspiration: true }))).toEqual([["Inspiration", "Yes: spend it on a roll"]]);
    expect(readResources(JSON.stringify({ inspiration: false }))).toEqual([]);
  });

  test("broken or empty data shows nothing rather than crashing", () => {
    expect(readResources("not json")).toEqual([]);
    expect(readResources("{}")).toEqual([]);
  });
});
