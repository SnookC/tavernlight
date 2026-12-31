"""The far places: a dozen of them, days from anywhere, each worth the walk once. Something there asks a little of
whoever comes, and gives something back that can't be sold: a charm, or, for a hero of name, a blessing (2024 Dungeon
Master's Guide, Supernatural Gifts)."""

from __future__ import annotations

from dataclasses import dataclass

GREAT = 11  # from this level it's a blessing


@dataclass(frozen=True)
class Rite:
    label: str
    said: str  # when it works
    skill: str = ""  # none: it's simply done, for a price
    dc: int = 13
    gold: int = 0  # what it costs, times what a hero of this level calls money
    bad: str = ""


@dataclass(frozen=True)
class Wonder:
    key: str
    name: str
    land: str
    miles: int
    talk: str  # what's said about it, in the last inn before the wild
    look: str  # what's there
    rites: tuple[Rite, ...]
    gift: tuple[
        str, str
    ]  # for a young hero, and for a great one: an item's name, or "map", "magic", "blade", "gold"
    place: str = ""  # how the story calls the spot, where the name sounds like a town
    x: int = 50  # on a map of 100 by 64, with home in the middle of the lower edge
    y: int = 30


WONDERS = (
    Wonder("well", "the Well at the World's Elbow", "hills", 70,
           "The water's so cold that your teeth remember it for a year. After that they stop hurting altogether.",
           "A well in the middle of nowhere, with a queue. The queue is one old man. He says that he's been next for forty years.", (
        Rite("Haul up a bucket for the old man first", "He drinks. He looks at his hands, which are twenty years old. “Your turn,” he says, and runs down the hill, whooping.", "Athletics", 12,
             bad="The rope burns through your hands. Somewhere far down there's a splash, and then a voice says: “Ow.”"),
        Rite("Drink, and think of nobody that you're angry with", "It takes three tries. On the third the water tastes of being nine years old, in summer.", "Insight", 14,
             bad="You think of one person. The water tastes of pennies."),
        Rite("Throw in more than you can well spare", "It falls for a long time. The well says: “Oh, very handsome,” and the bucket comes up by itself.", gold=3),
    ), ("charm of vitality", "blessing of health"), x=30, y=40),
    Wonder("stair", "the Stair of Ten Thousand", "mountains", 110,
           "Everybody who goes up it carries a stone. Nobody who comes down will say what the stone was called.",
           "Ten thousand steps, cut into the mountain by people who were sorry about something. At the bottom there's a heap of stones, and a sign: TAKE ONE.", (
        Rite("Carry a stone up without putting it down", "At the top there's a wall, and in the wall a gap that's just the size of it. You feel lighter by more than a stone.", "Athletics", 15,
             bad="At step nine thousand and four your fingers open. It takes a long time to stop bouncing."),
        Rite("Say, on every step, one thing that you're thankful for", "Around four thousand you run out of large things. The small ones last till the top.", "Religion", 13,
             bad="You get to “socks”, and lose count, and it doesn't feel honest to guess."),
        Rite("Carry somebody else's stone as well: there's always one who can't go on", "She's called Marit, and her stone is much heavier than yours. She takes your arm for the last hundred steps.", "Medicine", 13,
             bad="She sits down at seven thousand, and you sit with her, and it gets dark. It isn't nothing. But it isn't the top."),
    ), ("charm of heroism", "blessing of protection"), x=22, y=14),
    Wonder("dunes", "the Singing Dunes", "desert", 140,
           "They sing at dusk. It's never the same song twice, and it's always about somebody who's listening.",
           "Red sand, as high as cathedrals. When the sun touches the edge of the world the first dune hums, and the next one takes it up.", (
        Rite("Sit still until you hear yourself in it", "It's a small verse, near the end. You wouldn't have put it that way. It's truer the way they put it.", "Perception", 14,
             bad="It's a lovely song about your boots."),
        Rite("Sing back", "There's a silence, the first in a thousand years. Then all the dunes come in, at once, on the chorus.", "Performance", 15,
             bad="The dunes stop, out of politeness. They don't start again until morning."),
        Rite("Dance, as the desert people do, until the moon's up", "Your footprints make a word. In the morning the wind reads it, and takes it away.", "Acrobatics", 14,
             bad="The sand gives. You arrive at the bottom, some time after your hat."),
    ), ("charm of darkvision", "blessing of understanding"), x=76, y=16),
    Wonder("library", "the Library Under the Lake", "forest", 95,
           "There are lights at the bottom of it. My cousin went down for a book on bees, and came back with an opinion.",
           "The lake's as clear as a window, and at the bottom there are windows. A rope goes down. A brass plate says: RING ONCE FOR BOOKS.", (
        Rite("Ring once, and go down the rope", "The librarian has gills and half-moon spectacles. She stamps your hand. “Two weeks,” she says, and the ink glows, and never comes off.", "Athletics", 13,
             bad="Halfway down your breath thinks better of it. A slip of paper follows you up: OPENING HOURS ARE NOT A SUGGESTION."),
        Rite("Read what's written on the ripples", "It's the index. You find yourself in it, between Harpies and Hiccups, and correct a date.", "Arcana", 15,
             bad="You read it aloud. It was the overdue list. Something down there takes a note."),
        Rite("Pay somebody's fine: there's a book out that's three hundred years late", "“How kind,” says a bubble, bursting. “He's been so worried.”", gold=4),
    ), ("charm of darkvision", "blessing of magic resistance"), place="the lights under the lake", x=44, y=22),
    Wonder("beasts", "the Quiet Market", "forest", 80,
           "Once a month every beast in the wood comes to one clearing, and nobody eats anybody. People aren't forbidden. They just aren't asked.",
           "A clearing in the moonlight. A bear and a hare are bargaining over a mushroom. Everybody looks round.", (
        Rite("Sit down at the edge, and wait to be spoken to", "After an hour a wren lands on your knee and asks, in its way, what you've brought. You've brought crumbs. It's the right answer.", "Animal Handling", 14,
             bad="You sneeze. In the time that it takes to say sorry you're alone in a clearing."),
        Rite("Trade fairly: a song for a feather, a feather for a tooth", "By dawn you've traded your way to an acorn. The bear nods, slowly, as one does at a good price.", "Nature", 14,
             bad="You offer the badger too little. The badger tells everybody."),
        Rite("Settle a quarrel between a fox and some geese", "The geese go home by the left path, and the fox by the right, and each thinks that they've won.", "Persuasion", 15,
             bad="You find for the fox. The geese have cousins."),
    ), ("charm of animal conjuring", "blessing of understanding"), place="the moonlit clearing", x=60, y=24),
    Wonder("bonesetter", "the Bonesetter's Hut", "swamp", 60,
           "She'll mend anything that's broken, if you ask her properly. Don't ask about the skull. It answers for itself.",
           "A hut on legs, though they're only stilts. On the step sits a woman who's knitting something with too many arms. “You're late,” she says.", (
        Rite("Chop her wood, and don't ask why there's so much of it", "Three days of it. On the last evening she looks at your hands, and says “Hm,” and hangs something round your neck that isn't there.", "Athletics", 13,
             bad="You ask."),
        Rite("Help her with a patient", "It's a heron, and then a boy, and then something that you never quite see the whole of. All of them pay. All of them are polite.", "Medicine", 14,
             bad="You faint. It was only the heron."),
        Rite("Tell her truly where it hurts", "It takes until morning. She doesn't say a word. When you've done, it doesn't.", "Insight", 14,
             bad="“That's not where,” she says, and goes on knitting."),
    ), ("charm of restoration", "blessing of wound closure"), x=14, y=52),
    Wonder("hall", "the Hall With No Roof", "arctic", 160,
           "There are fires in it, out there in the snow, and they've been burning since before there were kings. They like a story. They know all their own.",
           "A long hall in the snow, with its tables laid and its fires lit, and nothing above but stars. The people on the benches are a little transparent, and very glad to see you.", (
        Rite("Tell them the worst fight you were ever in, and don't leave out the running away", "They laugh until they flicker. One of them pours you something that's been waiting a long time, and stands up, and then they all do.", "Performance", 15,
             bad="You leave out the running away. Somebody coughs. They've all been dead a long time, and they know."),
        Rite("Arm-wrestle the big one", "He goes down with a crash that shakes snow from the rafters that aren't there. He's delighted. Nobody's done that since the comet.", "Athletics", 16,
             bad="He puts your arm down as gently as a mother, and pats it."),
        Rite("Drink to those who can't come", "You know a few names. So do they. It gets quite long, and nobody hurries.", "Religion", 13,
             bad="You fall asleep in the middle of the list. When you wake there's only snow, and a cup."),
    ), ("charm of heroism", "blessing of valhalla"), x=38, y=5),
    Wonder("cliff", "the Kind Cliff", "mountains", 90,
           "There's a sign, and it says: THOSE WHO JUMP ARE CAUGHT. Somebody has added: MOSTLY.",
           "A cliff with a handrail, worn smooth. The wind comes up it, warm, like the breath of something large that's fast asleep.", (
        Rite("Jump", "It's a long way. Then it isn't. You're set down on the grass, facing the other way, with your hat on straight.", "Acrobatics", 14,
             bad="MOSTLY. You're caught, in the end, by a bush."),
        Rite("Ask the wind, first, whether it's awake", "“Mm?” says the wind. “Oh. Go on, then.” And ever after it knows your name.", "Nature", 14,
             bad="It isn't."),
        Rite("Lean on the rail until you aren't afraid of it", "It takes a day and a night. In the morning there's no rail, and you've been leaning on the wind for hours.", "Insight", 13,
             bad="You learn a good deal about rails."),
    ), ("charm of feather falling", "blessing of protection"), x=10, y=26),
    Wonder("tree", "the Oldest Tree", "forest", 120,
           "Lightning's hit it forty times, and every time it said something. There's a sword in it. There's always a sword in it.",
           "It's as big as a village, and black down one side. It has a door, a letter box, and a sword up to the hilt in the trunk. Somebody has hung a coat on it.", (
        Rite("Pull", "It comes out with a sound like a cork. The tree says “Thank you,” in the tone of somebody who's had a splinter since the flood.", "Athletics", 16,
             bad="The coat falls off."),
        Rite("Ask the tree whether it would mind", "“Mind?” says the tree. “I've been *asking*.” It breathes in, and the blade slides out into your hand.", "Nature", 14,
             bad="The tree says that it'll think about it. That's a thing that trees do slowly."),
        Rite("Ask the sword", "“Finally,” says the sword.", "Persuasion", 15,
             bad="The sword says that it's had better offers. From woodpeckers."),
    ), ("blade", "blade"), x=70, y=38),
    Wonder("lamp", "the Lamp That Nobody Lit", "coast", 75,
           "It's on no chart, and it burns every night. The ships steer by it all the same. It's always right.",
           "A lighthouse on a rock, with the tide coming in round it. The door's open, the bed's made, and there's one cup on the table, still warm.", (
        Rite("Keep the light for one night", "At four in the morning a ship goes by that hasn't any crew, and dips her flag. Under the cup there's a paper, folded small.", "Perception", 13,
             bad="You nod off at ten to four. The lamp doesn't, but it's disappointed."),
        Rite("Find out what it burns", "It isn't oil. It's letters: every one that was ever written to somebody at sea. One's fallen out, and it isn't a letter.", "Investigation", 14,
             bad="You put your hand in to see. It's hot."),
        Rite("Wash the cup, and put it back", "You hear somebody on the stairs, going up. In the morning there are two cups, and something's leaning against yours.", "Insight", 13,
             bad="You drop it. It's a dreadful noise, in all that quiet."),
    ), ("map", "map"), x=88, y=46),
    Wonder("palm", "the Sleeping Giant", "hills", 65,
           "You've walked over him if you ever came by the north road. You'll have thought: what a soft hill.",
           "The hill breathes. You can see it now that you know: the shoulder, the ear with a rowan in it, and one hand, open, with a pool of gold in the palm.", (
        Rite("Take what he's holding, very gently", "He mumbles. The fingers close, slowly, on nothing. You're a field away by then.", "Stealth", 15,
             bad="He turns over. It takes a quarter of an hour, and you're under a good deal of it."),
        Rite("Pull the thorn out of his heel first", "It's a ship's mast. The hill sighs from one end to the other, and the hand tips itself out at your feet.", "Medicine", 14,
             bad="It goes in further. You leave at some speed."),
        Rite("Sing him something, so that he sleeps on", "It's what your mother sang. The hand turns over, as a child's does, and lets go.", "Performance", 14,
             bad="He hums along. Three villages write to complain."),
    ), ("gold", "gold"), x=46, y=48),
    Wonder("city", "the City That Went Away", "desert", 150,
           "It was there on Tuesday, my grandmother said. They'd paid the taxes and everything. On Wednesday there was the square, and nothing round it.",
           "A paved square in the sand, swept clean, with a fountain running. No houses. But at noon you hear the market, all round you, and somebody bumps into your arm and says sorry.", (
        Rite("Stand where the door would be, and knock", "Somebody opens. You see a hallway, a cat, a very surprised woman. She gives you what's nearest, as one does, and shuts it again.", "Investigation", 14,
             bad="Nobody's in. You leave a note, under the air."),
        Rite("Ask the sand what it did", "It wasn't the sand. It was a wish, with bad handwriting. The sand has kept one thing safe, in case anybody asked nicely.", "Arcana", 15,
             bad="The sand says nothing, in a marked manner."),
        Rite("Buy something, from nobody, at noon", "You hold out the coins. They go, one by one. Something's put into your hand, and wrapped, and there's change.", gold=5),
    ), ("magic", "magic"), place="the empty paved square", x=90, y=26),
)  # fmt: skip
WONDER = {one.key: one for one in WONDERS}
