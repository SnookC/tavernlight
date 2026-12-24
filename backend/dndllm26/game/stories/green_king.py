from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=9,
    title="Thorns of the Green King",
    tone="fairytale wonder with teeth",
    setting="A forest where the fey court holds a bargain over the nearby villages, and this "
    "year's tithe is due at midsummer.",
    kind="fairytale, bargains and a court of the fey",
    level=8,
    blurb="Every twelve years the wood takes one. This year the lot fell on the baker's daughter, "
    "who says she'd like to see them try, and would you mind coming along.",
    parts=(
        Part(
            "The Lot",
            "Learn what the villages of Underbough owe the wood.",
            "Three villages, a maypole and a black pebble in a hat. The lot fell on Wenna Tarrow, "
            "nineteen, who bakes, swears and has already packed. In five days, at midsummer, she "
            "walks into the wood and does not come back. In return the harvest never fails. The "
            "elders are kind about it, and that's the worst of it.",
            read="Bunting, honey cake, a fiddler, and everybody being very nice to one girl. She "
            "looks at you over the heads of all of them and rolls her eyes.",
            people=(
                "Wenna Tarrow - nineteen, funny when frightened",
                "Elder Hesper Lowe - drew the lots; her own sister went, long ago",
                "Tam Fiddler - hasn't aged a day in living memory, and people have noticed",
            ),
            places=("the green at Underbough", "the bakery", "the first line of trees"),
            checks=(
                "Insight 14: Hesper knew whose name would come up",
                "History 14: the bargain was written down, once, in the church",
                "Perception 14: Tam's shadow has antlers",
            ),
            foes=(Foe("fey", "briars that come early to look at the goods"),),
            treasure=("a loaf that stays warm", "potion of growth, Hesper's grandmother's"),
            secrets=("The lots are marked. The wood has asked for Wenna by name",),
            leads=("Tam will show the way in, for a tune he hasn't heard",),
            ends="the hero goes into the wood, with Wenna or before her",
        ),
        Part(
            "The Wood That Moves",
            "Find the road to the Green King's court.",
            "Paths go where they please, and only politeness works. Rules: don't give your name, "
            "don't say thank you, eat nothing that is offered twice. Three meetings: a hedgehog "
            "knight with a toll bridge and no river; a market of owls that trades in small "
            "losses; a cottage with a kettle on and the last girl who was taken, still nineteen.",
            read="You pass the same oak four times. The fifth time it has the decency to look "
            "embarrassed.",
            people=(
                "Sir Prickle - eleven inches tall, deadly serious",
                "Maud Lowe - taken forty-eight years ago; keeps the King's house, isn't unhappy",
                "The owls - buy left socks, first memories, the colour of your eyes",
            ),
            places=("the bridge without a river", "the owl market", "Maud's cottage"),
            checks=(
                "Persuasion 14 with Sir Prickle; Athletics is a mistake",
                "Wisdom save 15 to leave the owl market on the same day",
                "Survival 15 to walk straight by walking crooked",
            ),
            foes=(Foe("fey", "something that wears a lost child's voice"),),
            treasure=("cloak of elvenkind, for a left sock", "Maud's needle"),
            secrets=(
                "The girls aren't eaten. One is needed to hold the King's crown, and it ages her "
                "for him",
                "Maud is Hesper's sister",
            ),
            leads=("Maud's needle always points to the court",),
            ends="the hero comes to the court",
        ),
        Part(
            "The Court Under Leaves",
            "Be a guest of the Green King without becoming a fixture.",
            "A dance that has been going on since spring. The King is green, gracious and dying: "
            "his crown is thorns, and it's killing the wood through him. His sister, the Lady of "
            "Rust, waits to be autumn for good. Everybody wants the hero to swear something. "
            "There are riddles, a hunt at dusk, and a wager open to guests.",
            read="A thousand candles, no holders. The King rises to greet you. It takes a while; "
            "there's a great deal of him, and some of it is still flowering.",
            people=(
                "The Green King - gentle, vain, ashamed of what keeps him alive",
                "The Lady of Rust - honest and pitiless; tells the truth because it hurts more",
                "Jack-in-Leaf - herald, can only speak in questions",
            ),
            places=("the dancing floor", "the thorn throne", "the Lady's orchard, all windfalls"),
            checks=(
                "Performance or Acrobatics 15 in the dance",
                "Intelligence 14 for the riddle, or let the player answer it",
                "Insight 15: he doesn't want another girl, he wants it to stop",
            ),
            foes=(Foe("beasts", "what is hunted at dusk, and hunts back"),),
            treasure=("boots of speed, the prize of the wager", "a silver apple, 90 gp"),
            secrets=(
                "The bargain is two hundred years old and was struck by a Tarrow",
                "It ends if the crown is given away freely, taken by right, or burned",
            ),
            leads=("The written bargain hangs in the root cellar of the court, guarded",),
            ends="the hero learns how the bargain might be ended",
        ),
        Part(
            "The Root Cellar",
            "Read the bargain.",
            "Below the court the roots of everything meet, and there hangs a page of birch bark "
            "signed in sap and blood. The way down is a memory of every girl who came: sixteen "
            "rooms, sixteen lives stopped. At the bottom, the clause everybody forgot, and the "
            "thing set to guard it, which is bored and hungry and loves to argue.",
            read="Sixteen doors, each a different village door with its own latch, a chalk mark "
            "at the height of a child, a coat still on the peg.",
            people=(
                "The Clause - guardian, a knot of roots with a lawyer's voice",
                "Echoes of the sixteen - they'd like to be remembered to their mothers",
            ),
            places=("the sixteen rooms", "the knot", "the page"),
            checks=(
                "Persuasion 15 or a sound argument: the Clause can't resist one",
                "Investigation 15 to read the bark: 'until one of Tarrow blood says no'",
                "Constitution save 15 in the spores",
            ),
            foes=(Foe("fey", "the roots, if anybody touches the page unread", boss=True),),
            treasure=("the page", "gem of seeing, from the ninth room"),
            secrets=(
                "Nobody was ever asked. Wenna only needs to be asked, and to say no before "
                "the whole court",
            ),
            leads=("Midsummer dawn is close, and the Lady of Rust has her knives out",),
            ends="the hero leaves the cellar with what the page says",
        ),
        Part(
            "Midsummer",
            "End the tithe.",
            "Dawn, the court, three villages at the edge of the trees, a crown. Wenna is asked, "
            "at last, properly. If she says no, the bargain ends, and so does what held the King "
            "up. The Lady of Rust means to take the crown, and autumn with it, for ever. The hero "
            "can fight her champion, wear the crown for a moment, burn it, or find it a fair "
            "owner: someone willing, for one year at a time.",
            read="The sun gets one finger over the hill. 'Wenna Tarrow,' says the King, and it's "
            "the first time anybody has ever waited for an answer.",
            people=(
                "Wenna Tarrow - has a speech ready, forgets it",
                "The Lady of Rust - 'All things fall. I only insist.'",
                "Hesper and Maud Lowe - see each other across the clearing",
            ),
            places=("the clearing", "the thorn throne", "the edge of the trees"),
            checks=(
                "Persuasion 16 to change the bargain rather than break it",
                "Strength save 16 to lift the crown off him",
                "Religion or Nature 15 to burn it safely",
            ),
            foes=(
                Foe("fey", "the Lady's champion", name="Old Windfall", boss=True),
                Foe("wolves", "the dusk hunt, called early"),
            ),
            treasure=(
                "staff of healing, cut from the throne",
                "midsummer gold, 260 gp until the first frost, then leaves; spend it soon",
            ),
            secrets=(
                "Without any crown the harvests will be ordinary. People will have to work "
                "and worry like everybody else",
            ),
            leads=("The road out of the wood is straight, for once",),
            ends="the tithe is ended, changed or paid",
        ),
        Part(
            "Ordinary Bread",
            "Walk home through a wood that stays put.",
            "The aftermath. Hesper and Maud, eighty and nineteen, on one bench. A village that "
            "must learn to rotate its crops. Wenna opens the bakery late. Tam's hair has a first "
            "grey thread, and he shows it to everybody.",
            people=("Wenna Tarrow - 'You'll come back for the harvest. It'll be terrible.'",),
            leads=("A rider in black livery: the old king of Vess is dead, and there's no heir",),
        ),
    ),
)
