import type { HeroPayload } from "../types";
import { BACKGROUNDS, FOLK } from "./folk";
import { suggestName } from "./heroNames";

/** What a class lives by: a background that trains one of these suits it. */
const NEEDS: Record<string, string[]> = {
  Fighter: ["strength", "dexterity"], Barbarian: ["strength"], Paladin: ["strength", "charisma"], Monk: ["dexterity", "wisdom"],
  Rogue: ["dexterity"], Ranger: ["dexterity", "wisdom"], Cleric: ["wisdom"], Druid: ["wisdom"], Wizard: ["intelligence"],
  Sorcerer: ["charisma"], Warlock: ["charisma"], Bard: ["charisma"]
};

const UNTIL = [
  "until a stranger paid for a drink with a coin that hasn't been minted yet",
  "until the winter when the river ran backwards for a day",
  "until the house burned, and somebody was seen carrying the good silver out before the smoke",
  "until a letter came that was meant for somebody else, and it was too good not to read",
  "until the day they were blamed for something their best friend did",
  "until a dying woman on the road asked for a promise, and got one",
  "until their name turned up on a gravestone, spelled right",
  "until they opened the one door they'd been told to leave shut",
  "until they won a bet that they should have lost",
  "until the soldiers came through, and then came back",
  "until they followed a dog into the woods, and came out a week later, thinking it was still morning",
  "until they told the truth at the wrong table",
  "until the sea gave something back",
  "until a debt that wasn't theirs came to the door with a stick",
  "until they fell in love with someone who was only passing through",
  "until they were the only one who didn't get ill"
];
const WANT = [
  "They want to find out who, and shake their hand, or not.",
  "They mean to come home rich enough to buy the street.",
  "They're looking for a brother who writes once a year, always from farther away.",
  "They'd like to be remembered for one thing done well.",
  "They carry a key and don't know the lock.",
  "They've promised to scatter somebody's ashes where nobody has a map for.",
  "They want to see the thing again, just once, by daylight.",
  "They owe a god a favour, and would like to have it over with.",
  "They want to be so good at this that nobody ever asks where they came from.",
  "They're putting off a wedding.",
  "They'd like to know what their dreams keep trying to tell them, and to tell them to stop.",
  "They want to learn how to be brave, having pretended for so long.",
  "They're going to write it all down one day, and need a better ending.",
  "They want their old life back, and suspect that it doesn't want them."
];
const QUIRK = [
  "Counts the exits before sitting down.", "Can't pass a stray cat.", "Never tells a joke without explaining it.",
  "Keeps every promise, even the stupid ones.", "Laughs when afraid.", "Haggles over free things.", "Says goodnight to the moon.",
  "Is a terrible liar and a worse loser.", "Has a scar with four different stories.", "Collects buttons, for reasons.",
  "Hums when picking locks.", "Won't sleep in a room with a mirror.", "Always gives beggars the second-best coin.",
  "Knows a great deal about cheese.", "Talks to the dead, politely, just in case.", "Has never once been on time."
];

type Pick = <T>(list: readonly T[]) => T;

/** A whole hero out of nothing: folk, class, a background that suits it, a name and a reason to be on the road. */
export function surpriseHero(random: () => number = Math.random): HeroPayload {
  const pick: Pick = (list) => list[Math.floor(random() * list.length)]!;
  const characterClass = pick(Object.keys(NEEDS));
  const folk = pick(FOLK);
  const lineage = folk.choice ? pick(folk.choice.options).key : undefined;
  const suits = BACKGROUNDS.filter((past) => NEEDS[characterClass]!.some((ability) => past.abilities.includes(ability)));
  const past = pick(suits);
  const was = past.name.toLowerCase();
  return {
    name: suggestName(folk.name, ""),
    ancestry: folk.name,
    ...(lineage ? { lineage } : {}),
    character_class: characterClass,
    background: past.key,
    backstory: `Was ${/^[aeiou]/.test(was) ? "an" : "a"} ${was} ${pick(UNTIL)}. ${pick(WANT)} ${pick(QUIRK)}`,
    inventory: []
  };
}
