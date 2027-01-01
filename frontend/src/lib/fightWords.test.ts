import { expect, it } from "vitest";
import type { Encounter } from "../types";
import { inAFight, sayable } from "./fightWords";

const act = (id: string, label: string, target: "enemy" | "ally" | "none" = "none", more = {}) => ({ id, label, requires_target: target !== "none", target_type: target, description: "", resource: null, ...more });
const who = (id: number, name: string, side: "enemy" | "party", hp: number, max: number) => ({ id, name, side, current_hp: hp, max_hp: max, defeated: hp <= 0 });
const FIGHT = {
  id: 1, protagonist_combatant_id: 1, round_number: 1,
  legal_actions: [act("weapon_attack", "Weapon Attack", "enemy"), act("move_lane", "Change Lane"), act("dodge", "Dodge"), act("hide", "Hide"), act("improvise", "Try Anything"), act("flee", "Attempt to Flee"),
    act("drink_potion", "Drink Healing Potion"), act("fire_bolt", "Fire Bolt", "enemy"), act("ray_of_frost", "Ray of Frost", "enemy"), act("magic_missile", "Magic Missile", "enemy"), act("cure_wounds", "Cure Wounds", "ally"),
    act("end_turn", "End Turn"), act("hold_person", "Hold Person", "enemy", { only_targets: [5] })],
  combatants: [who(1, "Sable", "party", 9, 19), who(2, "Goblin", "enemy", 7, 7), who(3, "Goblin", "enemy", 2, 7), who(4, "Grukk the Ogre", "enemy", 59, 59), who(5, "Bandit", "enemy", 11, 11), who(6, "Mara", "party", 3, 20)]
} as unknown as Encounter;

it.each([
  ["I attack the ogre with my dagger.", "weapon_attack", 4],
  ["I stab the second goblin!", "weapon_attack", 3],
  ["Fire bolt at the goblin.", "fire_bolt", 2],
  ["I cast Ray of Frost on Grukk.", "ray_of_frost", 4],
  ["Magic missile, the wounded one.", "magic_missile", 3],
  ["Hit the biggest one.", "weapon_attack", 4],
  ["I cast cure wounds on Mara.", "cure_wounds", 6],
  ["Cure wounds on myself.", "cure_wounds", 1],
  ["I heal her with cure wounds.", "cure_wounds", 6],
  ["I cast Hold Person.", "hold_person", 5],
  ["I drink my potion.", "drink_potion", null],
  ["Let's get out of here!", "flee", null],
  ["I end my turn.", "end_turn", null],
  ["I hide behind the barrel.", "hide", null],
  ["I throw sand in the goblin's eyes.", "improvise", 2],
  ["\"Drop it, and you can go home.\"", "improvise", 2],
])("%s", (said, action, target) => {
  const move = inAFight(said, FIGHT)!;
  expect([move.action.id, move.target]).toEqual([action, target]);
});

it("steps back and forward", () => {
  expect(inAFight("I fall back behind the others.", FIGHT)).toMatchObject({ action: { id: "move_lane" }, lane: "back" });
  expect(inAFight("I step forward.", FIGHT)).toMatchObject({ action: { id: "move_lane" }, lane: "front" });
});

it("keeps to the one that's chosen on the screen", () => {
  expect(inAFight("I attack!", FIGHT, 5)?.target).toBe(5);
  expect(inAFight("I attack the goblin!", FIGHT, 3)?.target).toBe(3);
  expect(inAFight("", FIGHT)).toBeNull();
});

it("offers what only they can do before what anyone can", () => {
  expect(sayable(FIGHT.legal_actions)).toEqual(["Weapon Attack", "Drink Healing Potion", "Fire Bolt", "Ray of Frost", "Magic Missile", "Cure Wounds", "End Turn",
    "Dodge", "Hide", "Attempt to Flee"]);
});
