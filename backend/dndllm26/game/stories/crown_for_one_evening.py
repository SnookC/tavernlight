from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=25,
    title="A Crown for One Evening",
    tone="a comedy of manners with knives in it",
    setting="A small kingdom squeezed between two big ones, on the evening of a treaty supper. Two queens are at the "
    "door, and the prince is nowhere to be found.",
    kind="an impostor at a royal supper",
    level=1,
    blurb="Nobody at court has seen Prince Florian in six years. He's due at the table in an hour, he's vanished, and "
    "you happen to be about the right size. All you have to do is eat five courses and not start a war.",
    parts=(
        Part(
            "About the Right Size",
            "Become Prince Florian within the hour.",
            "The prince was to come home today after six years abroad and sign a treaty at supper. His coach came, with "
            "the door open and nobody in it. Lady Philippa Crane, the chancellor, needs a prince in an hour, and the "
            "hero happened to be standing by the kitchen door. Tall or short, man or woman, orc or halfling: 'He has "
            "changed a great deal. It's the sea air.' There are clothes, one page of notes, and somebody under the bed.",
            read="Four people are dressing you at once. A fifth reads aloud from a list: 'You're allergic to "
            "strawberries. You write to your aunt. You can't stand Baron Hoch. You play the harp.'",
            people=(
                "Lady Philippa Crane - chancellor, sixty, hasn't sat down since Tuesday; lies like an angel",
                "Basil - valet, knows the prince's laundry and so the prince",
                "Tilly Marrow - scullery maid, sees everything, wants a raise",
            ),
            places=("the prince's rooms", "the back stairs", "the kitchen door"),
            checks=(
                "History 12 to learn a page of notes in ten minutes",
                "Performance 12 to walk as if somebody else would open the doors",
                "Perception 12: there's a boot under the bed, and it has a foot in it",
            ),
            foes=(Foe("raiders", "whoever was waiting under the bed for the real prince"),),
            treasure=("the prince's second-best ring, on loan", "15 gp now and a great deal more at midnight"),
            secrets=(
                "Lady Crane doesn't know where the prince is. She's afraid that she does",
                "Both queens have a marriage in mind",
            ),
            leads=(
                "In the coach lay a glove, a ticket for the ferry and half a strawberry tart",
                "The gong goes for supper",
            ),
            ends="the hero goes down the great stairs as Prince Florian",
        ),
        Part(
            "Soup",
            "Get through the soup without starting a war.",
            "Two queens, one table. Queen Ottoline of the north has forty thousand men and a headache. Queen Sunniva of "
            "the south has a fleet and a sense of humor. Between them sits Aunt Hedwig, who raised the prince, is "
            "nearly blind, and holds the hero's hand for a long time without a word. Everybody asks one question that "
            "isn't on the page of notes. And the food taster has just lain down on the floor.",
            read="A hundred candles, and a hundred faces that turn to you at once. At your place are nine forks.",
            people=(
                "Queen Ottoline - sixty, iron, tired; would take peace if nobody saw her do it",
                "Queen Sunniva - thirty, merry, dangerous; has met the real prince, once, at a ball",
                "Aunt Hedwig - eighty, knows at once, and squeezes the hero's hand",
                "Baron Hoch - loud, was promised a province by somebody",
            ),
            places=("the great hall", "the musicians' gallery", "the pantry where the taster is carried"),
            checks=(
                "Deception 12 for each question that isn't on the page",
                "Medicine 12: the taster is asleep, not poisoned, and it was in the wine",
                "Insight 13: Queen Sunniva knows, and is enjoying herself",
            ),
            foes=(Foe("soldiers", "a guard whose uniform doesn't fit, and who reaches for the wrong side of his belt"),),
            treasure=("a fork of solid gold, 12 gp, if nobody counts", "a folded note under the plate: 'The harp room. After the fish'"),
            secrets=("The sleeping draft was meant for both queens, so that somebody could look through their rooms",),
            leads=("The note is in the prince's own hand",),
            ends="the soup is carried out and nobody has declared war",
        ),
        Part(
            "The Harp Room",
            "Find the real Prince Florian between the fish and the roast.",
            "There's a quarter of an hour between the fish and the roast. In the harp room sits Florian himself, in a "
            "ferryman's coat, eating strawberries. He isn't allergic, and he can't play the harp; he invented both at "
            "nine, to be left alone. He got out of the coach because he saw who had hired the coachman, and because he'd "
            "rather run a ferry with his wife. He'll help, but he won't be king. And the people who lost him at the "
            "coach have just found him again.",
            read="Somebody has thrown a cloth over the harp. Under it, two feet in wet boots are trying to stand very "
            "still.",
            people=(
                "Prince Florian - twenty-six, funny, frightened; married a ferrywoman in spring",
                "Johanna - the ferrywoman, has a boat-hook and has been waiting for a reason",
            ),
            places=("the harp room", "the secret stair behind the books", "the balcony over the river"),
            checks=(
                "Persuasion 13: he'll show himself if it stops a war, and only then",
                "Stealth 12 along the gallery with a prince under your cloak",
                "Investigation 12: the coachman was paid in new coins of a province that doesn't exist yet",
            ),
            foes=(Foe("raiders", "the people from the coach, over the balcony"),),
            treasure=("healing potion, Johanna's, tastes of the river", "the prince's old diary"),
            secrets=(
                "The coins have Baron Hoch's head on them",
                "The baron means to have both queens' letters read out at the roast, and let them do the rest",
            ),
            leads=("The roast is announced, and the prince's chair is empty",),
            ends="the hero is back at the table and knows about the baron",
        ),
        Part(
            "Five Courses, Two Queens, One Baron",
            "Keep Baron Hoch from reading the letters aloud.",
            "The baron has stolen from each queen a letter that says what she really thinks of the other. He'll read "
            "them with the roast. His men are in the kitchen and behind the curtains. The hero can switch the letters, "
            "spill the sauce, make a speech, challenge him to something absurd, dance with a queen, or get Aunt Hedwig "
            "to say what she knows, and she knows a lot. Everything has to look as if it belonged to the evening.",
            read="The roast is a swan that's been put back into its feathers. Baron Hoch stands up, taps his glass and "
            "puts a hand into his coat.",
            people=(
                "Baron Hoch - sure of himself, allergic to being laughed at",
                "Tilly Marrow - has seen which pocket",
                "Aunt Hedwig - taps her stick on the floor, and the whole hall is still",
            ),
            places=("the high table", "the kitchens", "behind the long curtains"),
            checks=(
                "Sleight of Hand 14 for the letters",
                "Performance 13: a toast so long that the candles go down",
                "Perception 12: the curtains have boots",
            ),
            foes=(Foe("soldiers", "the baron's men, behind the curtains"),),
            treasure=("two letters that would each be worth a war", "the baron's purse, 25 gp of a country that doesn't exist"),
            secrets=("The queens were friends at school, and each letter is mostly about how much she misses it",),
            leads=("The treaty lies on the side table, and the ink is open",),
            ends="the letters are out of the baron's hands, or they've been read",
        ),
        Part(
            "The Signature",
            "Get the treaty signed before midnight.",
            "Now somebody has to sign as prince of the realm, in front of two queens and a bishop. If the hero signs, "
            "it's forgery and peace. If Florian signs, he's king by spring. If Aunt Hedwig signs, somebody has to find "
            "the old law that says she may. The baron has one thing left to try, and he has never been good at "
            "losing. It ends on the great stairs, with everybody in their best clothes.",
            read="The pen is a goose quill a yard long. The bishop holds the paper flat, and a hundred people have "
            "stopped chewing.",
            people=(
                "Bishop Anselm - can't see very well, and says so at a very good moment",
                "Queen Ottoline and Queen Sunniva - are both looking at the hero's hand",
                "Baron Hoch - with a sword that was only meant for show",
            ),
            places=("the side table", "the great stairs", "the chandelier, and its rope"),
            checks=(
                "History 13: the law of the Regent Aunt, two hundred years old and never repealed",
                "Acrobatics 13 for the chandelier",
                "Persuasion 14: to tell two queens the truth and have them laugh",
            ),
            foes=(Foe("soldiers", "the baron, who has nothing left to lose", name="Baron Hoch", boss=True),),
            treasure=("100 gp from the chancellor, in a soup tureen", "hat of disguise, out of the prince's wardrobe"),
            secrets=("Queen Sunniva has bet Queen Ottoline a castle that the hero would get away with it",),
            leads=("There's still dessert",),
            ends="the treaty is signed, or there's no more treaty to sign",
        ),
        Part(
            "Dessert",
            "Leave the palace by whichever door you like.",
            "Strawberries. Florian and Johanna have a ferry to catch. Aunt Hedwig wears the crown as if it were a hat, "
            "and it suits her. Lady Crane sits down for the first time since Tuesday and is asleep before the spoon "
            "reaches her. Two queens are singing a school song in the music room, badly. For one evening the hero has "
            "ruled a kingdom, and it's still there.",
            people=(
                "Lady Philippa Crane - offers the hero a post that doesn't officially exist",
                "Aunt Hedwig - 'You were a better prince than he was, dear, but you hold your fork like a shovel'",
            ),
            leads=("A third king has written. He's heard that one can hire a prince here",),
        ),
    ),
)  # fmt: skip
