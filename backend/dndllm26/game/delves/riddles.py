"""Riddles that stone faces ask in old places. All of them were made for this game."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Riddle:
    asks: str
    answers: tuple[str, ...]  # the first is the one that's told
    hint: str


RIDDLES = (
    Riddle("I follow you into every room, and out of it again, and have never once knocked. Bring a light and I grow. Bring no light, and I'm gone.",
           ("a shadow", "shadow", "shadows", "my shadow", "your shadow"), "It lies at your feet, and it's as tall as the lamp is low."),
    Riddle("I've never said a word that wasn't said before me. I live in mountains, wells and empty halls, and I always have the last word.",
           ("an echo", "echo", "echoes"), "Shout something, and it's here."),
    Riddle("I have a bed and never sleep in it. I have a mouth and never eat with it. I've run since before your king was born, and I haven't left home.",
           ("a river", "river", "a stream", "stream", "brook", "a brook"), "Bridges are built because of it."),
    Riddle("They put me to work after dark, and I shrink from it. The better I serve you, the sooner I'm done for.",
           ("a candle", "candle", "candles", "wax candle"), "Its whole life is one string."),
    Riddle("I weigh next to nothing, and I can hold back an army. I've got teeth, and have never bitten. Lose me, and your own house won't know you.",
           ("a key", "key", "keys"), "It turns once, and is put away again."),
    Riddle("Look at me, and I look at you. Lift your right hand, and I lift my left. I've seen every queen in the land at her worst, and have told nobody.",
           ("a mirror", "mirror", "looking glass", "a looking glass", "a looking-glass", "reflection", "my reflection", "a reflection"), "Vain people own several."),
    Riddle("The more of me there is, the less you see. I come every day, on time, and nobody has ever carried me home in a sack, though fools have tried.",
           ("darkness", "the dark", "dark", "night", "the night", "nightfall"), "One spark makes a hole in it."),
    Riddle("I fall for days and never hurt myself. I cover the whole field without a sound, and a warm morning sends me down the hill, singing.",
           ("snow", "the snow", "snowfall"), "Children wait for it, and carters curse it."),
    Riddle("I have cities with no people in them, rivers you can fold, and mountains thinner than a leaf. Get lost, and you'll wish that you'd brought me.",
           ("a map", "map", "maps", "a chart", "chart"), "North is usually at the top."),
    Riddle("Take one, and you leave one behind. Take a thousand, and you're in another country, and anybody can see how you got there.",
           ("a footstep", "footstep", "footsteps", "a step", "steps", "step", "footprints", "a footprint", "footprint", "tracks"), "Hunters read them."),
    Riddle("It was given to you before you could ask for it. It's yours, and everybody else uses it more than you do.",
           ("a name", "my name", "name", "your name", "names"), "You've written it at the top of a page."),
    Riddle("As soon as you say what I am, you've broken me.",
           ("silence", "quiet", "the silence"), "Listen."),
    Riddle("I've one eye, and I'm blind. I go through the finest coat in town again and again, and the coat is the better for it.",
           ("a needle", "needle", "a sewing needle", "needles"), "Tailors keep it in their hats."),
    Riddle("I stand with my feet in the water and my back to the sky, and you walk over me without a thought. I'm in two places at once, and that's all I'm for.",
           ("a bridge", "bridge", "bridges"), "Trolls are said to charge for it."),
    Riddle("I have a tongue and can't taste. I hang all day, and when I'm struck, the whole village knows the hour.",
           ("a bell", "bell", "bells", "church bell", "a church bell", "temple bell"), "Ringers hold it by a rope."),
    Riddle("I have a spine and no bones. I've got leaves and no branches. I can tell you of a man who's been dead for a thousand years, and I haven't drawn a breath.",
           ("a book", "book", "books", "a tome", "tome"), "Wizards carry one, and sulk without it."),
    Riddle("The more you take away from me, the bigger I get.",
           ("a hole", "hole", "a pit", "pit", "holes", "a ditch", "ditch"), "You need a spade."),
    Riddle("I'm lighter than a feather, and the strongest smith alive can't hold me for a quarter of an hour.",
           ("breath", "his breath", "my breath", "a breath", "your breath"), "You're doing it now."),
    Riddle("I'm always coming, and I've never arrived. Fools put all their work on me, and lovers all their hopes.",
           ("tomorrow", "the future", "future", "the morrow"), "Ask again when it's today."),
    Riddle("I've a king's head and no crown to put on it. I go through a hundred hands a day, and everybody's sorry to see me leave.",
           ("a coin", "coin", "coins", "money", "gold", "a gold piece", "gold piece"), "It has two sides, and gamblers look at both."),
    Riddle("There's no door in my white wall, and yet somebody inside is getting ready to come out.",
           ("an egg", "egg", "eggs"), "Don't drop it."),
    Riddle("Take off my coat, and I have another. Take that, and there's another still. I've never wept, and you'll be in tears before you've undressed me.",
           ("an onion", "onion", "onions"), "Soup is better for it."),
    Riddle("I've five fingers, and not a bone or a nail among them. In winter you'd be poorer without me, and my brother is never far, unless you've lost him.",
           ("a glove", "glove", "gloves", "mitten", "a mitten"), "It comes in pairs."),
    Riddle("I grow thin and then fat again each month, I pull the sea about, and I've never been heard to laugh, though half the time I'm smiling.",
           ("the moon", "moon", "a moon"), "Wolves are fond of it."),
    Riddle("I've no hands, and I slam your door. I've no mouth, and I howl around your house. You've never seen me, and you know when I've been in the garden.",
           ("the wind", "wind", "a wind", "a gale", "gale", "a storm", "storm"), "Sailors whistle for it."),
    Riddle("I'm hit all day long and never hit back. The hotter the work, the colder I am, and every sword in the land has lain across my knees.",
           ("an anvil", "anvil"), "It stands in the smithy, and nobody steals it twice."),
    Riddle("I have six faces and twenty-one eyes, and not one of them sees whom I'm about to ruin.",
           ("a die", "die", "dice", "a dice"), "Throw it, and find out."),
    Riddle("If you have me, you want to share me. If you share me, you haven't got me any more.",
           ("a secret", "secret", "secrets"), "Lean closer."),
    Riddle("I'm given and kept at once. I cost nothing to make and a great deal to break, and I've been the end of more kings than poison.",
           ("a promise", "promise", "my word", "a word", "your word", "word", "an oath", "oath", "a vow", "vow", "promises"), "People swear by it."),
    Riddle("The one who makes me doesn't want me. The one who buys me doesn't use me. The one who uses me doesn't know it.",
           ("a coffin", "coffin", "a casket", "casket", "a grave", "grave", "a tomb", "tomb"), "A carpenter makes it, and measures lying down."),
    Riddle("I was a tree, and now I'm carried by water. I've a belly full of strangers, I wear a white shirt when I'm working, and a small hole is the end of me.",
           ("a ship", "ship", "a boat", "boat", "ships", "a sailing ship"), "It has a captain."),
    Riddle("I was dug out of a mountain or boiled out of the sea. Soldiers were once paid in me. Without me a feast is a sad thing, and with too much of me nobody can eat it.",
           ("salt", "sea salt"), "Pass it, please."),
    Riddle("Everybody goes there, and nobody remembers the way. Kings and beggars lie down at the same door. Whoever is thrown out early is cross all day.",
           ("sleep", "asleep", "dreams", "dreamland", "a dream", "bed"), "You'd be there by now, if you weren't standing here."),
    Riddle("I go up the chimney and have never come down it. I'm the child of something bright, and I make your eyes water when I say goodbye.",
           ("smoke", "the smoke"), "There's none of it without its father."),
    Riddle("I drink through my feet and wear my best clothes in summer. In winter, when you'd want a coat, I stand there without one.",
           ("a tree", "tree", "trees", "an oak", "oak"), "Birds pay it no rent."),
    Riddle("Feed me, and I live. Give me a drink, and I die. I've cooked your supper and eaten your neighbour's house.",
           ("fire", "a fire", "flame", "a flame", "flames", "the fire"), "Keep it in the hearth."),
)  # fmt: skip


def said(text: str) -> str:
    """An answer without its small words: "It's a Shadow!" is "shadow"."""
    plain = re.sub(r"[^a-z' ]+", " ", text.casefold().replace("’", "'"))
    plain = re.sub(
        r"^\s*(?:(?:i (?:say|answer|think|believe|guess)|the answer is|the answer's|answer|it is|it's|is it|that's|that is|you are|you're|maybe|"
        r"perhaps|surely|must be|it must be|my answer is)\s+)*", "", plain,
    )  # fmt: skip
    return " ".join(plain.split())


def right(riddle: Riddle, text: str) -> bool:
    answer = said(text)
    bare = re.sub(r"^(?:a|an|the|my|your|his|some)\s+", "", answer)
    return bool(answer) and any(
        one in {answer, bare} or re.sub(r"^(?:a|an|the)\s+", "", one) == bare
        for one in riddle.answers
    )
