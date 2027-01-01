/** Ways to play the same game. Each campaign keeps its own, on this PC. */
export type WayKey = "whole" | "aloud" | "storybook" | "table";
export type Words = "you" | "i";

export const WAYS: { key: WayKey; name: string; told: string; does: string }[] = [
  { key: "whole", name: "The whole game", told: "Everything in front of you: maps, sheets, dice, and what each of them says.", does: "As it has always been." },
  { key: "aloud", name: "Out loud", told: "You speak, and the Game Master answers. Put your feet up. Nobody has to type.",
    does: "The voice goes on. When it has finished, the microphone listens for your move. Dice roll by themselves." },
  { key: "storybook", name: "Storybook", told: "Only the story, page after page, and a line to write on.",
    does: "No numbers and no panels. The dice roll behind the screen. Fights still show their battlefield." },
  { key: "table", name: "At the table", told: "Lights down, rain on the window, and your own dice in your hand.",
    does: "Full screen and the sounds of the place. You roll real dice and type in what they show." },
];

const KEY = "tavernlight.way";

function read(campaign: number | null): { way: WayKey; words: Words } {
  try {
    const kept = JSON.parse(window.localStorage.getItem(`${KEY}.${campaign ?? 0}`) ?? "{}") as { way?: string; words?: string };
    return { way: WAYS.find((one) => one.key === kept.way)?.key ?? "whole", words: kept.words === "i" ? "i" : "you" };
  } catch { return { way: "whole", words: "you" }; }
}

export function keptWay(campaign: number | null) { return read(campaign); }

export function keepWay(campaign: number | null, way: WayKey, words: Words) {
  try { window.localStorage.setItem(`${KEY}.${campaign ?? 0}`, JSON.stringify({ way, words })); } catch { /* it lasts as long as the window, then */ }
}
