from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=18,
    title="The Night Mail",
    tone="breathless, cold and a little funny",
    setting="Ninety miles of bad road between Harrowgate and Corran, in one night, in the rain, with a mail coach, six "
    "tired horses, five passengers and a letter that has to be there by sunrise.",
    kind="a chase across one night",
    level=2,
    blurb="A man hangs in Corran at sunrise. His pardon is in the mailbag. The coachman is asleep and can't be woken, "
    "somebody has cut one of the reins, and everybody in the yard is looking at you.",
    parts=(
        Part(
            "The Last Coach Out",
            "Get the night mail on the road before the gates of Harrowgate shut.",
            "The yard of the Speeding Hart, an hour after dark, in the rain. Old Bram Tully has driven the night mail for "
            "thirty years, and tonight he's snoring in the straw with a cup beside him that smells of poppies. The mail "
            "must go. The postmistress has nobody else. In the bag is a pardon for Wil Sorrow, who hangs in Corran at "
            "sunrise. The city gates shut at the ninth bell, in a quarter of an hour, and there are men at the gate who've been paid "
            "to be slow.",
            read="Six horses, steaming. Five passengers, wet. A coach with one lamp lit. And a small, square woman in a "
            "post-office cap, who looks you up and down and says: “You've got two hands. You'll do.”",
            people=(
                "Hesper Quayle - postmistress, small, square, hasn't lost a letter in twenty years",
                "Bram Tully - coachman, asleep, can be asked something in the morning",
                "Dot - stable girl, twelve, knows the horses by name and all their faults",
            ),
            places=("the yard of the Speeding Hart", "the tack room", "the north gate"),
            checks=(
                "Animal Handling 12 to make six strange horses into a team",
                "Medicine 12 on Bram: poppy, and enough of it for two men",
                "Investigation 13: the rein was cut from the left, and the ostler is left-handed",
            ),
            foes=(Foe("raiders", "two men at the gate who've lost the key, and look for it slowly"),),
            treasure=("a post horn that every toll-keeper on the road knows", "10 gp on account, the rest in Corran"),
            secrets=("The ostler was paid in new coins from the Corran mint",),
            leads=("Whoever paid for this will have riders on the road, too",),
            ends="the coach is through the north gate",
        ),
        Part(
            "Gallows Cross",
            "Get past the toll at Gallows Cross without losing an hour.",
            "Twelve miles on, where four roads meet, stands a toll-house with a barrier as thick as a man. The keeper is honest, "
            "deaf and very slow. He writes down every name. Behind, on the straight, three lanterns come on at a gallop. "
            "There's another way, through the old gallows field, that the mail hasn't used since the winter when it lost a wheel there, and "
            "a driver.",
            read="A white barrier, a yellow window, and an old man who puts on one boot, and then thinks about the other. Far "
            "behind you, three small lights go up and down, up and down.",
            people=(
                "Old Pinch - toll-keeper, honest, deaf, proud of his handwriting",
                "The tallest of the riders - polite, in a gray scarf, never takes his gloves off",
            ),
            places=("the toll-house", "the gallows field", "the straight mile"),
            checks=(
                "Persuasion 13, loudly, or the post horn blown just so",
                "Survival 13 to find the old track across the field in the dark",
                "Dexterity save 12 for everybody when a wheel goes over a stone",
            ),
            foes=(Foe("raiders", "three riders in gray scarves"), Foe("bones", "what's still in the gallows field, and minds the wheels")),
            treasure=("a gray scarf with a laundry mark from Corran", "a good saddle horse that isn't anybody's now"),
            secrets=("The riders have orders to burn the bag, and not to touch the passengers. One of the passengers is theirs",),
            leads=("The tall one knew how many passengers there are, and where each is sitting",),
            ends="the coach has left Gallows Cross behind",
        ),
        Part(
            "Five Passengers",
            "Find out which of the passengers wants the mail to be late.",
            "Twenty miles of moor, and nothing to do but talk. Inside sit a widow with a hatbox, a seller of cough drops, a "
            "student who's sick, a nun and a man who says that he's asleep. The bag has been opened, and sewn up again with "
            "the wrong thread. The pardon is still in it. But the name on it is a different name: somebody has scraped the parchment clean "
            "and written, very neatly, “Will Barrow”.",
            read="The lamp swings, and five faces come and go. The hatbox is on the widow's knees, and she's holding it as if it might "
            "bark. It does.",
            people=(
                "Mistress Olivane Teal - widow, travels with a very small dog and a large secret",
                "Barnaby Fitch - sells cough drops, sweats, is afraid of nuns",
                "Sister Agnes - reads her book upside down",
                "Col - student of law, green in the face, has read the case",
            ),
            places=("inside the coach", "the roof, in the rain", "the boot, with the bags"),
            checks=(
                "Insight 13 on each of them: everybody's hiding something, and only one of them ink",
                "Sleight of Hand 13 to look into the hatbox, or the prayer book",
                "Religion 11: that isn't how the grace goes",
            ),
            foes=(Foe("soldiers", "“Sister Agnes”, with a scraping knife and a friend on the roof"),),
            treasure=("a scraping knife, a pot of ink and a very good pen", "a hollow prayer book with 25 gp in it"),
            secrets=("Col is Wil Sorrow's brother. He's ashamed to say so, as he hasn't told him that he's coming",),
            leads=("The pen is a magistrate's pen: there are only four like it in Corran",),
            ends="the forger is found out, or has got away over the moor",
        ),
        Part(
            "The Drowned Mile",
            "Take the coach over the river while there's still a ford.",
            "The Aske is in flood. The bridge is out, and has been for a year, and the ford is a line of white posts with water "
            "between them. Lights are moving on the far side and seem to show the way. They don't. The ferryman's hut is empty, his "
            "supper is still hot, and something is breathing under the landing stage.",
            read="White posts go down into black water, one after the other, like people going to bed. Halfway across somebody is "
            "holding up a lantern, and waving you on, and there's nobody holding it.",
            people=(
                "Hob Undertow - ferryman, up a tree, would like you to be quieter",
                "Mistress Teal - it turns out that she can swim, and has done this before",
            ),
            places=("the ferryman's hut", "the ford", "the island with the willow"),
            checks=(
                "Survival 13 to read the water by the posts, and not by the lights",
                "Animal Handling 14 when the leaders won't go in",
                "Strength save 13 for whoever stands on the wheel in midstream",
            ),
            foes=(Foe("swamp", "what lives under the landing stage and likes horses"), Foe("haunted", "the lights")),
            treasure=("the ferryman's strongbox: 30 gp, and he says to keep a third", "potion of water breathing"),
            secrets=("The bridge was never repaired because a magistrate in Corran spent the money",),
            leads=("Hob has a letter of complaint about the bridge, addressed to Magistrate Crake, returned unopened",),
            ends="the coach is over the river",
        ),
        Part(
            "No Horses at Hanger Hill",
            "Find fresh horses, or a reason for these ones to go on.",
            "The change station at Hanger Hill has a stable for twelve horses, and it's empty. They were bought this afternoon, all of "
            "them, by a gentleman in gloves, and turned out on the hill. It's four hours to sunrise and thirty miles to go, up hill. The "
            "team is done. Something else has found the loose horses first, and is singing to them.",
            read="Twelve stalls, twelve names on twelve little boards, and nothing. A lamp has been left burning. Beside it lies a purse, "
            "with a note: “For your trouble. Go home.”",
            people=(
                "Marta Hanger - keeps the station, was paid, has been ashamed since four o'clock",
                "Col - offers the hero his brother's story, and his coat",
            ),
            places=("the empty stables", "the hill in the fog", "the smithy"),
            checks=(
                "Survival 14 to follow twelve horses through fog",
                "Performance 13: a song against the singing",
                "Persuasion 12 with Marta, who knows a short cut, and why nobody takes it",
            ),
            foes=(Foe("wolves", "the pack on the hill, that has never seen so many horses at once"), Foe("fey", "the one who sings")),
            treasure=("twelve horses, of whom six are willing", "the purse, 50 gp, if anybody wants it", "horseshoes of speed on the one called Duchess"),
            secrets=("Wil Sorrow found the bridge money in the accounts. He was a clerk. That's what he hangs for",),
            leads=("The gentleman in gloves is only an hour ahead, and on his way to be a witness",),
            ends="the coach leaves Hanger Hill behind horses that will run",
        ),
        Part(
            "Sunrise at Corran",
            "Bring the pardon to the gallows before the drum stops.",
            "The gates of Corran are shut till daylight, by order. The square is full. On the scaffold stands Magistrate Hollis Crake, who "
            "writes a beautiful hand, and has written the sentence, and the name on the pardon. If the paper is read as it is, a "
            "man called Will Barrow goes free, and there isn't one. The drum has started. The gray scarves are in the crowd. "
            "And Wil Sorrow looks up, and sees his brother on the roof of a mail coach.",
            read="A drum, slow. A great many hats. Up on the boards stands a thin young man with ink on his cuffs who doesn't seem to be listening "
            "to any of it: he's looking at the sky over the roofs, where it's getting light.",
            people=(
                "Magistrate Hollis Crake - precise, respected, always in gloves, has ink on the inside of them",
                "Wil Sorrow - clerk, stubborn, checked the sums three times",
                "Captain Ansel Rudd - of the watch, would very much like somebody to show him a paper",
            ),
            places=("the shut gate", "the rope-walk behind the square", "the scaffold"),
            checks=(
                "Athletics 14 or the post horn at the gate: the mail has the right of way, even here",
                "Investigation 13 or Col's law to prove the scraped name, aloud, in one breath",
                "Persuasion 15 to make Captain Rudd stop the drum",
            ),
            foes=(
                Foe("soldiers", "Magistrate Crake, who is better with a sword than anybody thought", name="Magistrate Crake", boss=True),
                Foe("raiders", "gray scarves in the crowd"),
            ),
            treasure=("Crake's pen, his gloves and the second set of books", "his sword, a +1 rapier", "100 gp, thrown by the crowd, mostly in pennies"),
            secrets=("Crake's own letter is in the mailbag as well: he had to post it like everybody else. It names the others",),
            leads=("There are ten more letters in the bag, and it's a working day",),
            ends="the drum has stopped, one way or the other",
        ),
        Part(
            "Morning Post",
            "Deliver the rest of the letters.",
            "The aftermath. Ten letters, ten doors, and a very large breakfast somewhere in between. One is a bill, one's a proposal, and one is "
            "for somebody who died last week. Hesper Quayle has sent word: the night mail needs a driver, or a friend. Bram Tully wakes up in the straw in "
            "Harrowgate and asks what time it is.",
            people=(
                "Hesper Quayle - would like her horn back, or would like you to keep it",
                "Col and Wil Sorrow - are arguing about who's to pay for the breakfast",
            ),
            leads=("The tenth letter has no address: only a drawing of a bridge, with a troll under it, in chains",),
        ),
    ),
)  # fmt: skip
