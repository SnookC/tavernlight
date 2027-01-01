import { expect, test } from "vitest";
import { lookUp } from "./lookUp";

const rules = [
  { title: "Reaction", group: "A turn", text: "An answer to what somebody does: a parting swing." },
  { title: "Opportunity attack", group: "A turn", text: "They get a swing. It takes their reaction." },
  { title: "Armor", group: "Arms", text: "Light armor adds your Dexterity." }
];
const sections = [{ title: "Fights", points: ["Shield and Counterspell are reactions.", "Your AC comes from the armour you wear."] }];

test("the rule of that name comes first, then those that speak of it", () => {
  expect(lookUp("react", rules, sections)!.rules.map((rule) => rule.title)).toEqual(["Reaction", "Opportunity attack"]);
  expect(lookUp("reaction", rules, sections)!.points).toEqual([{ section: "Fights", point: "Shield and Counterspell are reactions." }]);
});

test("either spelling finds armor", () => {
  const found = lookUp("armour", rules, sections)!;
  expect(found.rules.map((rule) => rule.title)).toEqual(["Armor"]);
  expect(found.points).toHaveLength(1);
});

test("nothing sought, nothing found", () => {
  expect(lookUp("  ", rules, sections)).toBeNull();
  expect(lookUp("zeppelin", rules, sections)).toEqual({ rules: [], points: [] });
});
