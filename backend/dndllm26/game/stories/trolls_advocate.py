from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=19,
    title="The Troll's Advocate",
    tone="dry, tender and stubborn",
    setting="Pellbridge, a proud market town with a court, a scaffold and a bridge with a troll under it. On the first day of the "
    "spring session the troll stands accused of eating Lord Pell, and pleads guilty.",
    kind="a trial, day by day",
    level=6,
    blurb="The law says that everybody gets a defender, even a troll. The lot fell on you. He's nine feet tall, very polite, and "
    "says that he did it. He's the worst liar that you've ever met.",
    parts=(
        Part(
            "A Client with Tusks",
            "Meet the accused, and find out why he wants to hang.",
            "Pellbridge draws its defenders by lot from whoever is in town, and this morning it drew the hero. The accused is "
            "called Mudge. He has kept the toll under the bridge for a hundred and forty years, knows everybody's grandmother, and has "
            "never been known to eat anything but turnips and the odd goose. He's in the cell under the court, with his knees "
            "round his ears. He says that he ate Lord Pell, that he's sorry, and could it be quick. The trial is in three days.",
            read="They've had to take out a wall to get him in. He's trying not to break the bench. When he sees you he takes off a hat that "
            "somebody must have knitted for him, and says: “You'll be the advocate. I'm afraid I'm no trouble at all.”",
            people=(
                "Mudge - troll, a hundred and ninety, polite, lies like a child",
                "Dame Orla Finch - judge, eighty, sharp as a pin, bored by certainty",
                "Percival Strake - for the Crown, has never lost, has already ordered the wine",
            ),
            places=("the cell under the court", "the court with its twelve empty chairs", "the Hangman's Rest"),
            checks=(
                "Insight 14: he isn't afraid for himself",
                "History 13: under the old bridge law, a troll's word is a bond, and a lie costs him the bridge",
                "Persuasion 15 to get one true sentence out of him: “I promised”",
            ),
            foes=(Foe("raiders", "friends of the late lord, with torches and a strong opinion"),),
            treasure=("the defender's gown, and a fee of 60 gp", "Mudge's hat, for luck"),
            secrets=("The hat was knitted by a child: there's a mistake in every row, and a heart in the lining",),
            leads=("They found Lord Pell's boots under the bridge. Only the boots",),
            ends="the hero has seen the accused, and agreed to stand for him",
        ),
        Part(
            "Under the Bridge",
            "See for yourself where Lord Pell is said to have been eaten.",
            "Mudge's home is a tidy cave beneath the third arch: a kettle, a hundred and forty years of toll money in jam jars, and a "
            "wall where he has marked how tall the children of the town are. The boots stand where they were found. They're clean. There's no blood, or "
            "a little, and it's goose. Something heavy was dragged to the water and put into a boat. And there's a second bed, a very small one, made up in a "
            "drawer.",
            read="It smells of turnips and wet stone. There are curtains. On the wall there's a ladder of little pencil marks with names, "
            "going back to somebody called Granny Hodge, who was once three feet tall.",
            people=(
                "Granny Hodge - eighty-one, paid her first toll with a daisy, will say so under oath",
                "Constable Bright - found the boots, and has been uneasy ever since",
            ),
            places=("the cave under the third arch", "the old lock-house downstream", "the eel weirs"),
            checks=(
                "Investigation 14: boots don't come off a man who's being eaten",
                "Medicine 13 on the stain; Survival 14 for the boat",
                "Perception 15 to find the drawer, and one small red mitten",
            ),
            foes=(Foe("swamp", "what comes up to the arch at night now that nobody's there to say no"),),
            treasure=("the toll in jam jars, 400 gp in very old pennies: it isn't yours", "one red mitten", "ring of swimming, in a jar marked “lost property”"),
            secrets=("Lord Pell was killed at home, with a poker, and rowed here by somebody who was in a hurry",),
            leads=("The mitten has a crest on it. Lord Pell had a daughter. She's said to be at her aunt's",),
            ends="the hero has seen the cave and knows that the boots are a lie",
        ),
        Part(
            "The First Day",
            "Get through the first day of the trial with the case still open.",
            "The Crown calls its witnesses: a surgeon who's never seen a troll bite, a miller who heard a scream, and the lord's own brother, "
            "Corwin Pell, in black, who weeps beautifully. Twelve of the town sit on the jury, and their foreman was chosen for his honest face. The hero may "
            "question each of them. The people in the gallery have brought turnips, and not to eat. When the court rises, somebody has set light to the bridge.",
            read="“How do you plead?” says Dame Orla Finch, without looking up. Mudge stands, and takes part of the ceiling with him. “Guilty, miss,” he says. "
            "“If it's no bother.” It's the only time that day that you see her smile.",
            people=(
                "Corwin Pell - the lord's brother, handsome, grieving, will inherit",
                "Surgeon Alder Gant - swears to the bite marks, has a new carriage",
                "The jury - twelve, of whom three owe Corwin money",
            ),
            places=("the court", "the gallery", "the burning bridge"),
            checks=(
                "Intimidation or Persuasion 14 on the surgeon: put your own fist into the bite, and see",
                "Performance 14 to turn the gallery",
                "Athletics 14 and buckets, before the third arch goes",
            ),
            foes=(Foe("raiders", "the ones with the oil and the torches, who were paid"),),
            treasure=("the surgeon's bill of sale for the carriage", "the thanks of a town that still has a bridge"),
            secrets=("The foreman is Corwin's man, and has been told what the verdict is",),
            leads=("Corwin said that his brother was wearing the green coat. Nobody had told him about the coat",),
            ends="the court has risen, and the bridge still stands or doesn't",
        ),
        Part(
            "The House of Pell",
            "Find out what happened in Lord Pell's house on the night he died.",
            "Pell Manor is in mourning: black ribbon on everything, even the dogs. The widow sees nobody. The steward has counted the pokers, and there's one too few. "
            "In the nursery the window is nailed shut, from the outside, and there's a rope of sheets under the bed. Lord Pell had found out that his brother "
            "was selling the town's grain to both sides of a war. The girl was on the stairs.",
            read="Every clock in the house has been stopped at twenty past nine. It's what one does. But the one on the nursery stairs says five to eleven, and there's a dent in the wall beside it, "
            "at the height of a man's head.",
            people=(
                "Lady Imre Pell - the widow, knows, has been told what will happen to her daughter if she speaks",
                "Stokes - steward, counts things, can't say what he has counted",
                "Corwin Pell - a charming host, never leaves you alone in a room",
            ),
            places=("the nursery stairs", "the study with the new carpet", "the ice house"),
            checks=(
                "Stealth 14 to get upstairs, or Deception 14 to be asked",
                "Investigation 15 beneath the new carpet",
                "Insight 14 on Lady Imre: she looks at the river whenever she says “my daughter”",
            ),
            foes=(Foe("haunted", "the old house itself: armour, swords and what's left of Lord Pell's temper"), Foe("soldiers", "Corwin's gamekeepers")),
            treasure=("the poker", "the grain ledger, in the lord's own hand", "wand of secrets, in the study desk"),
            secrets=("Lord Pell lies in the ice house, whole, in his socks",),
            leads=("The girl got out by the window. There was only one light by the river that night",),
            ends="the hero knows who died where, and that somebody saw it",
        ),
        Part(
            "The Witness",
            "Find Nell Pell before her uncle does.",
            "She's nine. She climbed down a rope of sheets, ran in one mitten to the only person who had ever let her win at cards, and made him "
            "promise not to tell a soul. So he hasn't. He hid her in the old lock-house, and went back to be arrested, so that nobody would look any "
            "further. A troll's promise is a bond. She has run out of turnips. Corwin has worked it out as well, and has let the dogs off, and something worse than dogs.",
            read="There's a card pushed out under the door of the lock-house: the two of hearts. After a moment, a small voice says: "
            "“If you're from Mudge, you'll know what beats it.”",
            people=(
                "Nell Pell - nine, one mitten, cheats at cards, hasn't cried yet",
                "The thing on Corwin's leash - came with the war money, answers to a whistle",
            ),
            places=("the old lock-house", "the flooded meadows", "the weir by moonlight"),
            checks=(
                "Persuasion 13, or a good hand of cards",
                "Survival 15 to bring a child through a flooded meadow at night",
                "Religion or History 15: how to release a troll from his word. She has to do it herself, and to his face",
            ),
            foes=(Foe("wolves", "the hounds"), Foe("fiends", "the thing on the leash", name="Corwin's Hound", boss=True)),
            treasure=("a pack of cards with five aces", "boots of striding and springing, too big for her, that were her father's", "the silver whistle"),
            secrets=("She thinks that it was her fault: she called out to her father, and he looked round",),
            leads=("The court sits at ten. It's a long way to the court, and everybody on the road works for her uncle",),
            ends="Nell is safe with the hero, or lost",
        ),
        Part(
            "The Last Day",
            "Win the case.",
            "Percival Strake sums up in nine minutes, beautifully. The jury has already written it down. Then it's the defence's turn. There's a poker, a ledger, a body in its socks, "
            "and perhaps a child who has to walk the whole length of that room and tell a troll that he may stop lying now. Corwin has forty men "
            "in the gallery and a horse at the side door. When the word goes against him, he won't wait to be asked.",
            read="It's so quiet that you can hear the ink dry. Mudge is looking at his feet. “Has the defence anything to add,” says Dame Orla Finch, and puts down her pen, "
            "and folds her hands, and for the first time in three days looks straight at you.",
            people=(
                "Dame Orla Finch - has waited sixty years for a case like this one",
                "Percival Strake - would rather lose than be wrong, it turns out",
                "Mudge - is holding his hat",
            ),
            places=("the court", "the roof of the court", "the third arch of the bridge"),
            checks=(
                "Persuasion 16 to the jury, with advantage for each piece of proof on the table",
                "Insight 14 to pick out the foreman, and have him sworn again",
                "Dexterity save 15 when Corwin brings down the great lamp",
            ),
            foes=(
                Foe("soldiers", "Corwin Pell, who was a cavalryman before he was a merchant", name="Corwin Pell", boss=True),
                Foe("raiders", "his men in the gallery"),
            ),
            treasure=("Corwin's sword, a +2 longsword", "the reward for a murderer: 500 gp", "a law book, signed by Dame Orla: “To my learned friend”"),
            secrets=("Dame Orla paid her own first toll with a button, at the age of five. She has never told anybody that she isn't impartial",),
            leads=("If they ride, they ride over the bridge, and it's Mudge's bridge",),
            ends="there's a verdict, and Corwin Pell has been dealt with",
        ),
        Part(
            "Costs",
            "See Mudge home.",
            "The aftermath. The town is very embarrassed, and has brought turnips: this time to eat. The third arch wants mending. There's a new mark on the wall, for Nell, who has "
            "grown half an inch. Lady Imre would like to ask something, about the grain and the war and a name in the ledger that isn't Corwin's. Mudge won't take back the toll that you paid on "
            "the first day. He says that rules are rules.",
            people=(
                "Mudge - has a present for you: it's a hat",
                "Nell Pell - wants to be an advocate, or a troll",
            ),
            leads=("The last page of the ledger is an order for four hundred sacks, to be delivered to a town that isn't on any map",),
        ),
    ),
)  # fmt: skip
