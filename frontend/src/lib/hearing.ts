/** What the ear does without a microphone: when somebody has finished speaking, and how the sound is packed. */

export const RATE = 16_000;
const LONGEST = 35_000;
const NOBODY = 9_000; // ms of nothing at all
const PAUSE = 1_400; // ms that end a sentence
const SPOKEN = 250; // ms of sound that are more than a cough
const QUIETEST = 0.01;

export type Heard = "waiting" | "speaking" | "done" | "nobody";

/** Listens to how loud it is, and says when it was somebody, and when they've finished. The room's own noise is
 *  learned in the first moments and goes on being learned between words. */
export function createEar(start: number) {
  let noise = QUIETEST;
  let loud = 0;
  let last = start;
  let lastLoud = 0;
  let began = false;
  return (level: number, now: number): Heard => {
    const gone = now - last;
    last = now;
    const over = level > Math.max(QUIETEST, noise * 2.6);
    if (!over) noise = noise * 0.92 + level * 0.08;
    if (over) { loud += gone; lastLoud = now; if (loud >= SPOKEN) began = true; }
    else if (!began) loud = Math.max(0, loud - gone / 2);
    if (began && (now - lastLoud >= PAUSE || now - start >= LONGEST)) return "done";
    if (!began && now - start >= NOBODY) return "nobody";
    return began ? "speaking" : "waiting";
  };
}

export function loudness(wave: Float32Array): number {
  let sum = 0;
  for (const one of wave) sum += one * one;
  return wave.length ? Math.sqrt(sum / wave.length) : 0;
}

/** One channel, 16 bits, as the other side wants it. */
export function toWav(samples: Float32Array): ArrayBuffer {
  const bytes = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(bytes);
  const text = (at: number, word: string) => [...word].forEach((letter, index) => view.setUint8(at + index, letter.charCodeAt(0)));
  text(0, "RIFF"); view.setUint32(4, 36 + samples.length * 2, true); text(8, "WAVEfmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, RATE, true); view.setUint32(28, RATE * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  text(36, "data"); view.setUint32(40, samples.length * 2, true);
  samples.forEach((one, index) => view.setInt16(44 + index * 2, Math.round(Math.max(-1, Math.min(1, one)) * 32767), true));
  return bytes;
}

export type Said =
  | { kind: "move"; text: string }
  | { kind: "again" | "retell" | "back" | "rest" | "roll" | "yield" | "nothing" };

const NUMBERS: Record<string, number> = { one: 1, first: 1, two: 2, second: 2, three: 3, third: 3, four: 4, fourth: 4, last: -1 };

/** What's meant by what was said: a move, one of the suggested ones, or a word to the table. */
export function understand(words: string, choices: string[]): Said {
  const text = words.trim();
  const bare = text.toLowerCase().replace(/[^a-z' ]/g, " ").replace(/\s+/g, " ").trim();
  if (!bare || /^(?:um+|uh+|hm+|mm+|oh|yeah|okay|ok)$/.test(bare)) return { kind: "nothing" };
  if (/^(?:please )?(?:say|read) (?:that|it) again(?: please)?$|^(?:sorry )?(?:what did (?:you|he|she|they) say|come again|repeat that)$/.test(bare)) return { kind: "again" };
  if (/^(?:please )?tell (?:that|it) (?:again|differently)(?: please)?$/.test(bare)) return { kind: "retell" };
  if (/^(?:no wait )?(?:i )?take (?:that|it|my move) back$|^undo(?: that)?$/.test(bare)) return { kind: "back" };
  if (/^(?:stop listening|take a break|pause|that's (?:all|it) for (?:now|today))$/.test(bare)) return { kind: "rest" };
  if (/^(?:all right |fine |okay )?i(?:'ll)? give in$|^(?:i )?listen to (?:it|the voice|my \w+)$/.test(bare)) return { kind: "yield" };
  if (/^(?:i )?roll(?: (?:it|the dice|for it))?$/.test(bare)) return { kind: "roll" };
  const pick = /^(?:i(?:'ll)? (?:take|pick|choose|do)? ?|let's (?:take|do) )?(?:the |number |option )*(one|two|three|four|first|second|third|fourth|last)(?: one| option)?(?: please)?$/.exec(bare);
  if (pick) {
    const at = NUMBERS[pick[1]!]!;
    const choice = at < 0 ? choices[choices.length - 1] : choices[at - 1];
    if (choice) return { kind: "move", text: choice };
  }
  return { kind: "move", text };
}
