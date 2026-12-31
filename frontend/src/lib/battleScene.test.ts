import { describe, expect, it } from "vitest";
import type { Combatant } from "../types";
import { healthShare, sceneTheme, skyOver, tokenSpots } from "./battleScene";

const fighter = (id: number, side: "party" | "enemy", lane: "front" | "back"): Combatant => ({
  id, character_id: side === "party" ? id : null, name: `F${id}`, side, lane, initiative: 1, max_hp: 10,
  current_hp: 10, armor_class: 12, conditions: [], death_successes: 0, death_failures: 0, defeated: false
});

describe("sceneTheme", () => {
  it.each([
    ["The Whispering Wood", "forest"], ["Cragmaw Cave", "cave"], ["The Prancing Pony Inn", "tavern"],
    ["Phandalin market square", "town"], ["Triboar Trail", "road"], ["The Mere of Dead Men swamp", "swamp"],
    ["Icewind Pass, deep snow", "snow"], ["Anauroch Desert", "desert"], ["Deck of the Sea Maiden", "ship"],
    ["Sword Coast beach", "shore"], ["The old crypt", "crypt"], ["Castle throne room", "castle"],
    ["Dungeon cell", "dungeon"], ["High mountain ledge", "mountain"], ["Graveyard", "graveyard"],
    ["The lava forge", "fire"], ["The sea floor off Gull Point", "deep"], ["Beneath the waves", "deep"], ["The underwater temple", "deep"],
    ["The Drowned Lantern Inn", "tavern"], ["The great library", "library"], ["The fighting pit", "pit"], ["The arena of Vael", "pit"], ["Deck of the airship Merry Anne", "sky"], ["Lantern Gate", "town"], ["", "road"], ["Somewhere odd", "road"]
  ])("%s looks like %s", (place, theme) => {
    expect(sceneTheme(place)).toBe(theme);
  });
});

describe("skyOver", () => {
  it("leaves indoor places alone", () => {
    expect(skyOver("tavern", "night", "heavy rain")).toEqual({ dark: 0, weather: null });
  });
  it("darkens the night and shows the weather outside", () => {
    expect(skyOver("forest", "night", "light rain")).toEqual({ dark: 0.45, weather: "rain" });
    expect(skyOver("road", "morning", "snow")).toEqual({ dark: 0, weather: "snow" });
    expect(skyOver("road", "afternoon", "clear skies").weather).toBeNull();
    expect(skyOver("road", "evening", "thick fog").weather).toBe("fog");
  });
});

describe("tokenSpots", () => {
  it("faces the party on the left and foes on the right, with back lanes at the edges", () => {
    const spots = tokenSpots([fighter(1, "party", "front"), fighter(2, "party", "back"),
      fighter(3, "enemy", "front"), fighter(4, "enemy", "back")]);
    expect(spots[2]!.x).toBeLessThan(spots[1]!.x);
    expect(spots[1]!.x).toBeLessThan(spots[3]!.x);
    expect(spots[3]!.x).toBeLessThan(spots[4]!.x);
  });
  it("spreads a crowd so nobody stands on anybody", () => {
    const spots = Object.values(tokenSpots([1, 2, 3, 4].map((id) => fighter(id, "enemy", "front"))));
    expect(new Set(spots.map((spot) => `${spot.x},${spot.y}`)).size).toBe(4);
    for (const spot of spots) {
      expect(spot.x).toBeGreaterThan(50);
      expect(spot.y).toBeGreaterThanOrEqual(40);
      expect(spot.y).toBeLessThanOrEqual(86);
    }
  });
});

describe("healthShare", () => {
  it("shows heroes exactly and foes only roughly", () => {
    expect(healthShare({ ...fighter(1, "party", "front"), current_hp: 7 })).toBe(70);
    expect(healthShare({ ...fighter(1, "enemy", "front"), current_hp: 9 })).toBe(healthShare({ ...fighter(1, "enemy", "front"), current_hp: 6 }));
    expect(healthShare({ ...fighter(1, "enemy", "front"), defeated: true, current_hp: 0 })).toBe(0);
  });
});
