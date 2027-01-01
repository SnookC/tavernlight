import { expect, it } from "vitest";
import { createEar, loudness, toWav, understand } from "./hearing";

function listen(levels: [number, number][]): string[] {
  let now = 0;
  const ear = createEar(0);
  const heard: string[] = [];
  for (const [level, ms] of levels) for (let gone = 0; gone < ms; gone += 50) { now += 50; heard.push(`${ear(level, now)}@${now}`); }
  return heard;
}
const ended = (heard: string[]) => heard.find((one) => /^(?:done|nobody)/.test(one));

it("waits for a whole sentence, with its pauses", () => {
  const heard = listen([[0.004, 800], [0.2, 900], [0.005, 700], [0.15, 600], [0.005, 2000]]);
  expect(ended(heard)).toBe("done@4400");
});

it("isn't fooled by a cough, or by a fan", () => {
  expect(ended(listen([[0.3, 150], [0.004, 9000]]))).toBe("nobody@9000");
  expect(ended(listen([[0.009, 1000], [0.02, 8100]]))).toMatch(/^nobody/);
});

it("gives up on somebody who never stops", () => {
  expect(ended(listen([[0.2, 40_000]]))).toBe("done@35000");
});

it("packs the sound as the other side wants it", () => {
  const wav = new DataView(toWav(new Float32Array([0, 1, -1, 2])));
  expect(wav.byteLength).toBe(52);
  expect([wav.getUint32(24, true), wav.getUint16(22, true), wav.getInt16(46, true), wav.getInt16(48, true), wav.getInt16(50, true)]).toEqual([16000, 1, 32767, -32767, 32767]);
  expect(loudness(new Float32Array([0.5, -0.5]))).toBeCloseTo(0.5);
});

it("knows a move from a word to the table", () => {
  const choices = ["Talk to Mara", "Try the door", "Look at the grate"];
  for (const [said, kind] of [["Say that again.", "again"], ["Take that back!", "back"], ["Stop listening.", "rest"], ["I roll", "roll"], ["Fine, I give in.", "yield"], ["Um.", "nothing"], ["", "nothing"], ["Tell it differently, please.", "retell"]] as const) {
    expect(understand(said, choices).kind, said).toBe(kind);
  }
  for (const [said, text] of [["The second one.", "Try the door"], ["Number three.", "Look at the grate"], ["I'll take the last one, please.", "Look at the grate"],
    ["I open the door.", "I open the door."], ["I take the first one that I can reach.", "I take the first one that I can reach."], ["Take that back to the shop.", "Take that back to the shop."]] as const) {
    expect(understand(said, choices), said).toEqual({ kind: "move", text });
  }
  expect(understand("Four", choices)).toEqual({ kind: "move", text: "Four" });
});
