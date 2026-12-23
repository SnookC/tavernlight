import { describe, expect, it, test } from "vitest";
import { inventorySlots, magicArmor } from "./inventory";

describe("inventorySlots", () => {
  it("puts money first with metal tints, then items in order", () => {
    const slots = inventorySlots(["longsword", "healing potion (3)", "25 gp", "5 sp", "strange idol"]);
    expect(slots.map((slot) => [slot.label, slot.quantity, slot.icon, slot.coin ?? null])).toEqual([
      ["Gold pieces", 25, "two-coins", "gp"],
      ["Silver pieces", 5, "two-coins", "sp"],
      ["Longsword", 1, "broadsword", null],
      ["Healing potion", 3, "standing-potion", null],
      ["Strange idol", 1, "swap-bag", null]
    ]);
  });

  it("describes known items and leaves unknown ones plain", () => {
    const [sword, idol] = inventorySlots(["longsword", "strange idol"]);
    expect(sword?.description).toMatch(/1d8 slashing/);
    expect(idol?.description).toBe("");
  });

  it("merges the same item written different ways", () => {
    const slots = inventorySlots(["torch", "Torch", "2 torches", "lockpicks x2"]);
    expect(slots.map((slot) => [slot.label, slot.quantity])).toEqual([["Torch", 4], ["Lockpicks", 2]]);
  });

  it("matches common items to the right icons", () => {
    const icon = (name: string) => inventorySlots([name])[0]?.icon;
    expect(icon("shortbow")).toBe("pocket-bow");
    expect(icon("chain mail")).toBe("chain-mail");
    expect(icon("thieves' tools")).toBe("lockpicks");
    expect(icon("silver dagger")).toBe("plain-dagger");
    expect(icon("shield")).toBe("checked-shield");
    expect(icon("ruby")).toBe("gems");
  });

  it("returns nothing for an empty bag", () => {
    expect(inventorySlots([])).toEqual([]);
  });
});

test("magic items say what they do", () => {
  const [sword, cloak, ring, shield] = inventorySlots(["+1 longsword", "cloak of protection", "ring of protection", "+2 shield"]);
  expect(sword?.icon).toBe("broadsword");
  expect(sword?.description).toMatch(/^Magic: \+1 to hit and damage\./);
  expect(cloak?.description).toBe("Magic: +1 AC while carried.");
  expect(ring?.icon).toBe("ring");
  expect(ring?.description).toBe("Magic: +1 AC while carried.");
  expect(shield?.description).toMatch(/^Magic: \+2 AC/);
});

test("wondrous items say what they do", () => {
  const [boots, eyes, gloves, goggles] = inventorySlots(["boots of elvenkind", "eyes of the eagle", "gloves of thievery", "goggles of night"]);
  expect(boots?.icon).toBe("leather-boot");
  expect(boots?.description).toBe("Magic: advantage on Stealth checks while carried.");
  expect(eyes?.description).toBe("Magic: advantage on Perception checks while carried.");
  expect(gloves?.description).toBe("Magic: +5 to Sleight of Hand checks, picking locks included.");
  expect(goggles?.description).toBe("Magic: see in the dark, as an elf does.");
});

test("magic armour adds up the way the game counts it", () => {
  expect(magicArmor(["+1 chain mail", "+1 shield", "cloak of protection", "ring of protection"])).toBe(4);
  expect(magicArmor(["+1 chain mail", "+2 chain mail"])).toBe(2);
  expect(magicArmor(["bracers of defense", "+1 longsword", "shield"])).toBe(2);
  expect(magicArmor([])).toBe(0);
});


test("a potion of greater healing says how much it heals", () => {
  expect(inventorySlots(["potion of greater healing"])[0]?.description).toBe("Drink it to regain 4d4 + 4 hit points.");
});

test("a spell scroll gets its own icon and says how to use it", () => {
  const slot = inventorySlots(["Scroll of Fireball (2)"])[0]!;
  expect(slot.icon).toBe("tied-scroll");
  expect(slot.quantity).toBe(2);
  expect(slot.description).toMatch(/read it in a fight/);
});

test("polearms, sickles and versatile weapons say what they do", () => {
  const slot = (name: string) => inventorySlots([name])[0]!;
  expect(slot("glaive").icon).toBe("spears");
  expect(slot("halberd").description).toMatch(/1d10 slashing/);
  expect(slot("sickle").description).toMatch(/1d4/);
  expect(slot("spear").description).toMatch(/1d8 with two hands/);
  expect(slot("+1 warhammer").description).toMatch(/1d10 with two hands/);
  expect(slot("battleaxe").description).toMatch(/1d10 with two hands/);
  expect(slot("light hammer").description).not.toMatch(/two hands/);
});
