// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { act, cleanup, render } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { AmbiencePlayer, ambienceOn, setAmbience } from "../lib/ambience";
import { useAmbience } from "./useAmbience";

afterEach(() => { cleanup(); localStorage.clear(); vi.restoreAllMocks(); });

function Probe({ weather }: { weather: string }) {
  useAmbience({ weather, location: "The King's Road", time: "noon" });
  return null;
}

test("plays only when switched on, and follows the scene", () => {
  const play = vi.spyOn(AmbiencePlayer.prototype, "play").mockImplementation(() => undefined);
  const stop = vi.spyOn(AmbiencePlayer.prototype, "stop").mockImplementation(() => undefined);
  const { rerender } = render(<Probe weather="heavy rain" />);
  expect(play).not.toHaveBeenCalled();
  act(() => setAmbience(true));
  expect(ambienceOn()).toBe(true);
  expect(play).toHaveBeenLastCalledWith([{ kind: "rain", level: 1 }]);
  rerender(<Probe weather="biting cold wind" />);
  expect(play).toHaveBeenLastCalledWith([{ kind: "wind", level: 1 }]);
  act(() => setAmbience(false));
  expect(stop).toHaveBeenCalled();
});
