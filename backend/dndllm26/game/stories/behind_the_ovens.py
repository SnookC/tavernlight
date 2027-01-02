from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=23,
    title="The Door Behind the Ovens",
    tone="adventurous and cozy above ground, dark and curious below",
    setting="A walled town with a bakery built against its oldest wall. The oven has fallen in, there's a stair behind "
    "it, and the bread has been rising by itself ever since.",
    kind="a first dungeon, one stair at a time",
    level=1,
    blurb="Hanne Brod only wanted a bigger oven. Behind the old one is a door that nobody has opened in three "
    "hundred years, and something down there is hungry, patient and very fond of bread.",
    parts=(
        Part(
            "The Oven Wall",
            "See what is behind the wall of Brod's bakery.",
            "At four in the morning the back of Hanne Brod's oven fell in, and there was a door behind it. By six "
            "the dough had risen out of its troughs, down the steps and into the street. Hanne will pay to have the "
            "stair looked at before the guild hears of it. Something small and quick has come up already and is in "
            "the flour. The door has a handle on this side only.",
            read="The whole street smells of bread. Behind the broken bricks is a door of black oak, and across it, "
            "in old letters, somebody has carved: FEED IT.",
            people=(
                "Hanne Brod - baker, fifty, arms like a smith; afraid of nothing but the guild",
                "Jory - apprentice, fourteen, has been down seven steps and isn't saying what he saw",
                "Guildmaster Otto Krumm - will be here by noon, and would like the bakery for his nephew",
            ),
            places=("the bakehouse", "the flour loft", "the first seven steps"),
            checks=(
                "Perception 12: the draft from the door is warm, and it goes in and out",
                "History 13: the wall is older than the town, and the letters are a mason's, not a priest's",
                "Persuasion 11: Jory heard somebody down there say 'please'",
            ),
            foes=(Foe("vermin", "what came up in the night and is in the flour now"),),
            treasure=("8 gp from Hanne, and all the bread the hero can carry", "a lantern and three candles"),
            secrets=(
                "The dough rises because of what breathes below",
                "The bakery was built here on purpose, and the first baker knew why",
            ),
            leads=("The stair goes down, and on the ninth step stands a clay bowl, licked clean",),
            ends="the hero goes down past the seventh step",
        ),
        Part(
            "The Pantry of the Dead",
            "Find a way through the old storerooms.",
            "Under the bakery are the kitchens of a fortress that stood here before the town. Six rooms, one after the "
            "other: a scullery with a well, a pantry with jars still sealed, a buttery, a cold room with hooks, the "
            "cooks' bunks and the great hearth. The cooks are still on duty. They don't mind visitors, but they can't "
            "stand waste, and they can't stand anybody who touches the knives.",
            read="Somebody has swept here, not long ago. The pots hang in order of size. At the big table a "
            "skeleton in an apron is chopping something that isn't there, very fast and very evenly.",
            people=(
                "Cook Aldith - dead three hundred years, has standards; can be talked to by somebody who tastes "
                "her soup",
            ),
            places=("the scullery and its well", "the pantry", "the cold room", "the great hearth"),
            checks=(
                "Investigation 12: one shelf in the pantry has no dust, and swings",
                "Performance 12 or a strong stomach to praise an empty bowl of soup",
                "Dexterity save 11: the third flagstone by the knives drops",
            ),
            foes=(Foe("bones", "kitchen hands with cleavers, if anybody makes a mess"),),
            treasure=(
                "a jar of honey three hundred years old and perfectly good, worth 15 gp",
                "healing potion, labeled 'For burns' in a beautiful hand",
            ),
            secrets=("The cooks still set one bowl on the ninth step every night. Lately it hasn't been enough",),
            leads=(
                "Cook Aldith: 'It was a quarter loaf a day when I started. Ask the Captain what it's owed'",
                "Behind the swinging shelf a second stair goes down, and it's warmer there",
            ),
            ends="the hero finds the second stair",
        ),
        Part(
            "The Captain's Books",
            "Find out what is being fed, and since when.",
            "The guardroom has been flooded to the knee, and the armor stands in it in two rows, at attention. The "
            "captain's office is dry. His books tell it day by day: in a hard winter they found it in the lowest "
            "cellar, no bigger than a cat, and somebody gave it a crust. It grew. It kept them warm. When the siege "
            "came there was no bread for anybody, and they shut the door, and wrote on it what the next one should do.",
            read="Water drips from helmet to helmet, all down the row. As you wade past, each of them turns its "
            "head to look at you, just a little too late.",
            people=(
                "Captain Roderic Stahl - only his handwriting is left: dry, fair, and toward the end not steady",
                "Jory - has followed the hero, because nobody told him not to in so many words",
            ),
            places=("the flooded guardroom", "the captain's office", "the armory with its portcullis"),
            checks=(
                "Athletics 13 to lift the portcullis, or Investigation 13 to find the chain",
                "Arcana 12: the armor only knows one order, and it's 'Halt'. The word for the day is in the book",
                "Stealth 12 through the water",
            ),
            foes=(Foe("haunted", "the guard of the day, which was never relieved"),),
            treasure=("the captain's book", "a key with a loaf on its bow", "+1 dagger in the captain's desk"),
            secrets=(
                "The last entry: 'It doesn't understand why we've stopped. It cried all night. God forgive us, we "
                "could hear it'",
            ),
            leads=("The key fits the lowest door. So does a loaf, says the book",),
            ends="the hero has the key and knows that whatever is below was once somebody's pet",
        ),
        Part(
            "People Who Dig from the Other Side",
            "Stop whoever else is on the way to the lowest cellar.",
            "Guildmaster Krumm didn't wait for noon. He has found out from the old guild books that a warm stone lies "
            "under the town, worth a fortune, and his hired diggers have broken through from the sewer. They have "
            "lamps, picks, and no idea what the stone is warm from. The cooks are upset. The armor is upset. The "
            "three parties will meet in the undercroft, and the hero can choose who meets whom first.",
            read="A pick bites through the wall from the other side. Then a lantern comes through the hole, and "
            "behind it a face that had expected to be the first one here.",
            people=(
                "Otto Krumm - guildmaster, round, sweating; has never been underground before and hates it",
                "Sergeant Lotte Hase - leads the diggers, was promised easy work",
            ),
            places=("the undercroft with its nine pillars", "the sewer breach", "the chute from the pantry"),
            checks=(
                "Deception 12: 'This is the old plague pit, didn't he tell you?'",
                "Persuasion 13: Hase's people are paid by the day, and the day's over",
                "Investigation 12: two of the pillars are already cut halfway through",
            ),
            foes=(Foe("raiders", "Krumm's diggers, with picks"),),
            treasure=("Krumm's purse, 25 gp", "the guild's old plan of the cellars"),
            secrets=("If the thing below dies or goes, every oven in this street will be cold, and the wall may follow",),
            leads=("From under the floor comes a sound like a very large animal turning over in its sleep",),
            ends="the hero stands at the lowest door",
        ),
        Part(
            "What It Is",
            "Open the lowest door, and decide what the town owes.",
            "It's as big as a barn, pale and soft and warm, with eyes like raisins, and it has been alone for three "
            "hundred years. It isn't evil. It's so hungry that it will eat whatever comes through the door, and say "
            "please. It can be fought, or fed, or tricked back to sleep, or led up into the light. It knows four "
            "words: please, bread, warm and Roderic. What it mustn't get is fire, because then it grows.",
            read="The door opens inward by itself. It's warm as a bed in there. In the dark something enormous "
            "holds its breath, and then, in a small, rusty voice, it says: 'Please?'",
            people=(
                "The Guest - very large, very hungry, remembers every hand that ever fed it",
                "Jory - holds out his own breakfast before anybody can stop him",
            ),
            places=("the lowest cellar", "the crust of old bowls around its bed", "the shaft up to the bakery"),
            checks=(
                "Animal Handling 13 to come close enough to scratch it",
                "Insight 12: it's listening for a particular step",
                "Performance 13: the lullaby is in the captain's book, and it remembers the tune",
            ),
            foes=(Foe("haunted", "the last of the guard, that won't have the door opened", name="The Old Watch", boss=True),),
            treasure=("60 gp in old coins under the bowls", "ring of warmth, which was the captain's"),
            secrets=("It doesn't need flesh, or even much bread. It needs somebody to come every day",),
            leads=("Upstairs the whole street is waiting to hear whether it may light its ovens",),
            ends="the Guest is fed, dead, asleep or on its way upstairs",
        ),
        Part(
            "Fresh Every Morning",
            "Settle who carries down the bowl from now on.",
            "Whatever the hero chose, the street has to live over it. If the Guest lives, somebody must go down every "
            "day, and Hanne Brod has the biggest bowl. Her bread is the best in the kingdom now, and the guild can "
            "say what it likes. If it's dead, the ovens are cold and the wall has a crack in it. Jory would like to "
            "be asked what he wants to be when he grows up.",
            people=(
                "Hanne Brod - names a loaf after the hero; it's heavy, and very good",
                "Jory - has been down the stairs again already",
            ),
            leads=("In the captain's book there's a map with four more doors on it, in four more towns",),
        ),
    ),
)  # fmt: skip
