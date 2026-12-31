from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=14,
    title="The Seventh Course",
    tone="elegant, poisonous and quick",
    setting="A snowed-in castle on the night of a treaty banquet: two old enemies at one table, seven courses, "
    "forty guests, and one of the dishes is meant to kill.",
    kind="a murder mystery at one table",
    level=4,
    blurb="You're the taster. Six people have already told you that somebody will die before the seventh "
    "course. Each of them named somebody else.",
    parts=(
        Part(
            "The Taster's Chair",
            "Find out who is to be poisoned tonight.",
            "Castle Varrenhold, a pass deep in snow. Duke Osric and the Margravine Ilse end thirty years of war over "
            "dinner. The hero has been hired as taster, as nobody here trusts anybody's own. An hour before the first "
            "bell, six people in turn draw the hero aside. Each fears for a different guest. All of them are lying a "
            "little. The hour belongs to the player: kitchens, cellars, bedrooms, gossip.",
            read="They've given you a velvet chair, a silver spoon, and a doctor who won't meet your eye. The last "
            "taster's name is still on the chair.",
            people=(
                "Duke Osric Varren - host, enormous, tired of winning",
                "Margravine Ilse - guest, wears her dead husband's sword to dinner",
                "Madame Fontaigne - cook, artist, tyrant",
                "Doctor Quill - stands behind the taster with a little black bag",
            ),
            places=("the great hall", "the kitchens", "the snow gate, shut till morning"),
            checks=(
                "Insight 13 on any of the six, each hiding one true thing",
                "Investigation 13: the last taster left without his boots",
                "Persuasion 13 to be let into Madame Fontaigne's kitchen",
            ),
            foes=(Foe("soldiers", "both sides' guards, one word from starting it all again"),),
            treasure=(
                "a silver spoon that tarnishes near poison",
                "a purse of 40 gp, half in advance",
            ),
            secrets=("The last taster is in the ice cellar. He was too good at it",),
            leads=(
                "Seven courses, seven wines, and only one door between the kitchen and the hall",
            ),
            ends="the first bell rings",
        ),
        Part(
            "Soup, Fish and Threats",
            "Keep everybody alive through the first three courses.",
            "Dinner is a battle with napkins. The soup is safe, and too salty. The fish has a powder on it that sends "
            "one guest to sleep on her plate: a warning, or a mistake. Between courses there's a quarter of an hour, and "
            "the hero can leave the table. Everybody watches who follows. A guard dies on the back stairs with no "
            "mark on him.",
            read="Forty spoons go down at once. For a moment there's no sound at all in the hall, and then somebody laughs, "
            "and it's the wrong person.",
            people=(
                "Lady Sabine Rook - the Duke's niece and heir, bored, watching everything",
                "Captain Aurel - the Margravine's bodyguard, doesn't eat, doesn't sit",
                "Brother Tomas - says grace, and counts the glasses",
            ),
            places=("the high table", "the back stairs", "the musicians' gallery"),
            checks=(
                "Perception 14 to see whose hand passed over the fish",
                "Medicine 14 on the guard: it was in the glove, not in the wine",
                "Constitution save 13 if the taster takes a full mouthful",
            ),
            foes=(Foe("raiders", "a waiter who isn't one, and his friend on the stairs"),),
            treasure=("a glove with a wet lining", "a dose of oil of taggit"),
            secrets=("There are two poisoners tonight, and neither knows of the other",),
            leads=("The glove was made in the castle. Its twin is in somebody's room",),
            ends="the third course is cleared away",
        ),
        Part(
            "The Ice Cellar",
            "Learn what the last taster found out.",
            "The roast will take an hour. Under the kitchens lies the ice cellar, and in it the last taster, barefoot, with "
            "a list frozen in his fist: everybody at the high table, and what each can't eat. One name is underlined, "
            "and it's the hero's employer. The cellar door shuts. Whoever shut it has let something else in.",
            read="Between the hanging geese there's one shape too many. He's sitting quite upright, with frost on his "
            "eyelashes, like someone waiting to be served.",
            people=(
                "Jory Lamb - the last taster, dead, still the best witness in the house",
                "Pip - scullion, saw it, has told only the cat",
            ),
            places=("the ice cellar", "the old siege tunnel", "the still room"),
            checks=(
                "Athletics 14 or Sleight of Hand 15 for the cellar door",
                "Investigation 14 on the list: the ink is from the chapel",
                "Constitution save 10 for each hour in the ice",
            ),
            foes=(Foe("haunted", "the old guard of the siege tunnel, still at its post"),),
            treasure=("the frozen list", "cloak of protection, wrapped around the geese"),
            secrets=("The siege tunnel comes out behind the hero's own chair",),
            leads=("Brother Tomas mixes the ink, and hears the confessions",),
            ends="the hero has the list and is out of the cellar",
        ),
        Part(
            "The Roast",
            "Unmask the first poisoner before the toast.",
            "The first poisoner is Brother Tomas. The war orphaned four hundred children in his valley, and he buried "
            "most of them; he wants both rulers dead before they can begin again. The toast before the sweet is his "
            "moment: a dose in the salt, a dose in the wine, harmless until they meet. He isn't sorry. He could be "
            "talked to, if anybody has ever listened to him.",
            read="The roast comes in on six men's shoulders. Brother Tomas gets up to bless it, and looks at each of "
            "the two of them for a long time, like a man choosing a coffin.",
            people=(
                "Brother Tomas - soft-spoken, exact, has kept the list of names",
                "Margravine Ilse - would rather fight than be saved",
                "Duke Osric - knows the valley, has never spoken of it",
            ),
            places=("the high table", "the chapel, with four hundred candles", "the bell rope"),
            checks=(
                "Deception or Performance 14 to stop the toast without a panic",
                "Religion 13 in the chapel: each candle has a child's name",
                "Persuasion 16 to make him pour it out himself",
            ),
            foes=(Foe("cult", "those who've sworn with him"),),
            treasure=("the two halves of a poison", "a chapel candlestick worth 60 gp"),
            secrets=("Tomas never touched the fish, the glove or the taster",),
            leads=("So there's somebody else. And the seventh course is still to come",),
            ends="Tomas has been stopped, or the toast has been drunk",
        ),
        Part(
            "The Seventh Course",
            "Find the second poisoner before the last plate is served.",
            "Lady Sabine doesn't want the war back. She wants the peace, both thrones of it, and a taster to hang for "
            "the rest. The sweet is a sugar castle, and the poison is on one tower only: the tower that custom gives to "
            "the taster. If the hero dies at the table, the doctor will swear that they brought it themselves. She's had "
            "the siege tunnel filled with friends, in case dinner doesn't suffice.",
            read="It's a castle of spun sugar, this castle, every window lit from inside. The Lady Sabine breaks off the tallest "
            "tower herself, and holds it out to you, smiling.",
            people=(
                "Lady Sabine Rook - clever, lonely, has planned everything but you",
                "Doctor Quill - paid, frightened, would sell her for a coach home",
                "Captain Aurel - loves her, and has just understood",
            ),
            places=("the hall in candlelight", "the siege tunnel", "the tower stair in the snow"),
            checks=(
                "Sleight of Hand 15 to give the tower to somebody else",
                "Insight 15 or Doctor Quill's confession to prove it",
                "Dexterity save 14 when the chandelier is cut loose",
            ),
            foes=(
                Foe("raiders", "Lady Sabine with a wet blade", name="Lady Sabine", boss=True),
                Foe("raiders", "her friends from the tunnel"),
            ),
            treasure=(
                "her rapier, a +1 rapier",
                "three doses of serpent venom",
                "the treaty, unsigned",
            ),
            secrets=(
                "She was in Tomas's valley too, as a child. The four hundred and first candle is hers",
            ),
            leads=(
                "The snow gate opens at dawn, and both armies are waiting on the other side of it",
            ),
            ends="the seventh course is over",
        ),
        Part(
            "Breakfast",
            "Say who is to sign.",
            "The aftermath. Forty people in last night's clothes eat bread and butter in the kitchen, as nobody will touch "
            "anything else. The treaty lies by the jam. Whoever is left alive signs it or doesn't, and will do what "
            "the taster advises. Madame Fontaigne has been waiting all night for somebody to say something about the fish.",
            people=(
                "Madame Fontaigne - offers the hero a job, which is a very great honour",
                "Pip - has been given Jory Lamb's boots, and is growing into them",
            ),
            leads=(
                "Among the wedding gifts there's an invitation to bank with a lady called Aurumvex",
            ),
        ),
    ),
)
