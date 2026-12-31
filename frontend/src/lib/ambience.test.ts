import { describe, expect, it } from "vitest";
import { ambienceLayers } from "./ambience";

describe("ambienceLayers", () => {
  it("rain outdoors, muffled rain and a fire inside a tavern", () => {
    expect(ambienceLayers({ weather: "heavy rain", location: "The King's Road", time: "afternoon" }))
      .toEqual([{ kind: "rain", level: 1 }]);
    expect(ambienceLayers({ weather: "light rain", location: "The Stonehill Inn", time: "evening" }))
      .toEqual([{ kind: "rain", level: 0.35 }, { kind: "crowd", level: 0.6 }, { kind: "fire", level: 0.7 }]);
  });

  it("storms rumble, cold wind blows, fog and clear days stay quiet", () => {
    expect(ambienceLayers({ weather: "a thunderstorm", location: "Moor", time: "night" }).map((l) => l.kind))
      .toEqual(["rain", "thunder"]);
    expect(ambienceLayers({ weather: "biting cold wind", location: "Pass", time: "morning" }))
      .toEqual([{ kind: "wind", level: 1 }]);
    expect(ambienceLayers({ weather: "a light breeze and scattered clouds", location: "Fields", time: "noon" }))
      .toEqual([{ kind: "wind", level: 0.4 }]);
    expect(ambienceLayers({ weather: "clear skies", location: "Fields", time: "afternoon" })).toEqual([]);
  });

  it("clear nights outdoors have crickets; caves and dungeons drip", () => {
    expect(ambienceLayers({ weather: "clear skies", location: "Camp by the river", time: "night" }))
      .toEqual([{ kind: "crickets", level: 0.6 }, { kind: "fire", level: 0.5 }]);
    expect(ambienceLayers({ weather: "heavy rain", location: "Wave Echo Cave", time: "night" }))
      .toEqual([{ kind: "drips", level: 0.6 }]);
  });

  it("the sea, the woods, the marsh, a busy market and a smithy each have a sound", () => {
    const kinds = (location: string, time = "morning", weather = "clear skies") => ambienceLayers({ weather, location, time }).map((layer) => layer.kind);
    expect(kinds("The Cliffs above the bay")).toEqual(["waves"]);
    expect(ambienceLayers({ weather: "a thunderstorm", location: "Beneath the waves", time: "night" })).toEqual([{ kind: "waves", level: 0.35 }]);
    expect(kinds("The old forest")).toEqual(["birds"]);
    expect(kinds("The old forest", "morning", "a blizzard")).toEqual(["wind"]);
    expect(kinds("The fen", "night")).toEqual(["frogs"]);
    expect(kinds("The market square")).toEqual(["crowd"]);
    expect(kinds("The market square", "night")).toEqual(["crickets"]);
    expect(kinds("Harl's smithy")).toEqual(["hammer", "fire"]);
    expect(kinds("The temple of the dawn")).toEqual(["bells"]);
  });

  it("drums while there's a fight, and the place further away", () => {
    expect(ambienceLayers({ weather: "heavy rain", location: "The road", time: "noon", fight: true }))
      .toEqual([{ kind: "rain", level: 0.5 }, { kind: "drums", level: 0.8 }]);
  });

  it("nothing when we don't know the weather", () => {
    expect(ambienceLayers({ weather: "", location: "", time: "" })).toEqual([]);
  });
});
