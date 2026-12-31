import { expect, it } from "vitest";
import { BACKGROUNDS, FOLK } from "./folk";
import { surpriseHero } from "./surprise";

it("makes a whole hero every time, with a background that suits the class", () => {
  let seed = 1;
  const random = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const classes = new Set<string>();
  for (let turn = 0; turn < 300; turn += 1) {
    const hero = surpriseHero(random);
    classes.add(hero.character_class);
    const folk = FOLK.find((one) => one.name === hero.ancestry)!;
    expect(hero.name).toBeTruthy();
    expect(Boolean(hero.lineage)).toBe(Boolean(folk.choice));
    expect(BACKGROUNDS.some((past) => past.key === hero.background)).toBe(true);
    expect(hero.backstory).toMatch(/^Was an? [a-z ]+ until .+\. .+\. ?.+\.$/);
    expect(hero.backstory.length).toBeLessThan(320);
    if (hero.character_class === "Wizard") expect(BACKGROUNDS.find((past) => past.key === hero.background)!.abilities).toContain("intelligence");
  }
  expect(classes.size).toBe(12);
});
