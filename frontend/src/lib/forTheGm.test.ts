import { describe, expect, test } from "vitest";
import { isForTheGm } from "./forTheGm";

describe("a question across the table", () => {
  test.each([
    "What can I do as a druid? Can I turn into a bird?",
    "How does sneak attack work?",
    "what is a spell slot",
    "How do I level up?",
    "how do i heal?",
    "What should I do now?",
    "what can I do here",
    "Can I use a bonus action and an attack?",
    "What does AC mean?",
    "Do I have any spells left?",
    "I'm new to this. What are hit dice?",
    "Which skill do I roll for climbing?",
    "The door is locked? Or smash the door? which is easier for me"
  ])("%s", (words) => expect(isForTheGm(words)).toBe(true));
});

describe("something the hero says or does", () => {
  test.each([
    "I ask the captain: how do I get to town?",
    "\"What can I do for you?\"",
    "What do you want?",
    "Who are you, and what is your level of trouble?",
    "How much for the sword?",
    "Where is the cargo hold?",
    "I hide behind the crates.",
    "Is anybody there?",
    "I cast Druidcraft. Can it smell the snow?",
    "What is that noise?",
    "We take a short rest",
    "Can I have some bread?",
    "",
    "attack"
  ])("%s", (words) => expect(isForTheGm(words)).toBe(false));
});
