import { describe, expect, it } from "vitest";
import { ambienceLayers } from "./ambience";

describe("ambienceLayers", () => {
  it("rain outdoors, muffled rain and a fire inside a tavern", () => {
    expect(ambienceLayers({ weather: "heavy rain", location: "The King's Road", time: "afternoon" }))
      .toEqual([{ kind: "rain", level: 1 }]);
    expect(ambienceLayers({ weather: "light rain", location: "The Stonehill Inn", time: "evening" }))
      .toEqual([{ kind: "rain", level: 0.35 }, { kind: "fire", level: 0.7 }]);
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

  it("nothing when we don't know the weather", () => {
    expect(ambienceLayers({ weather: "", location: "", time: "" })).toEqual([]);
  });
});
