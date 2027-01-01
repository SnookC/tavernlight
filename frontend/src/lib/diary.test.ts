import { expect, it } from "vitest";
import { asDiary } from "./diary";

it.each([
  ["You open the door and step inside.", "I open the door and step inside."],
  ["Mara watches you from the bar.", "Mara watches me from the bar."],
  ["She hands you the lantern, and you take it.", "She hands me the lantern, and I take it."],
  ["You are tired. Are you sure?", "I am tired. Am I sure?"],
  ["Before you can answer, the candle goes out behind you.", "Before I can answer, the candle goes out behind me."],
  ["The man before you shrugs.", "The man before me shrugs."],
  ["You’re late, and your boots are wet.", "I’m late, and my boots are wet."],
  ["\"You are late,\" she tells you. \"Where were you?\"", "\"You are late,\" she tells me. \"Where were you?\""],
  ["“You again,” he says, and you nod.", "“You again,” he says, and I nod."],
  ["The door you came through is gone.", "The door I came through is gone."],
  ["What you find is yours.", "What I find is mine."],
  ["You were here, weren’t you?", "I was here, wasn’t I?"],
  ["The rope holds, and the river can’t have you.", "The rope holds, and the river can’t have me."],
  ["As you walk, something follows you.", "As I walk, something follows me."],
  ["He lets you pass.", "He lets me pass."],
  ["It asks you to wait, and so you wait.", "It asks me to wait, and so I wait."],
  ["Nobody has ever seen you like this.", "Nobody has ever seen me like this."],
  ["You still aren’t sure.", "I still am not sure."],
  ["You and Mara go down together.", "I and Mara go down together."],
  ["If you listen, you hear yourself breathe.", "If I listen, I hear myself breathe."],
  ["The cold reaches for you. YOUR turn.", "The cold reaches for me. My turn."],
])("%s", (told, diary) => {
  expect(asDiary(told).replace(/'/g, "’").replace(/"/g, "\"")).toBe(diary);
});

it("leaves everybody else alone", () => {
  const scene = "The youth at the well has yours truly on a string. Younger men laugh.";
  expect(asDiary(scene)).toBe("The youth at the well has mine truly on a string. Younger men laugh.");
  expect(asDiary("Rain.\n\nMore rain.")).toBe("Rain.\n\nMore rain.");
});
