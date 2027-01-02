from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=24,
    title="Seven Scarecrows",
    tone="eerie harvest horror with a beating heart",
    setting="A rich farm alone among its wheat in the last week of the harvest. Seven scarecrows stand in the fields, "
    "and every morning they stand a little nearer to the house.",
    kind="a ghost story about an unpaid bill",
    level=1,
    blurb="On Monday they stood by the river. Today they stand at the garden fence, all seven, and they've turned "
    "their faces to the windows. The farmer says that he can't think what they'd want.",
    parts=(
        Part(
            "The Garden Fence",
            "Find out who moves the scarecrows of Tallow Farm.",
            "Farmer Edmund Tallow pays well, too well, for somebody to sit up for a night. Seven scarecrows have come "
            "from the far fields to the garden fence, a few hundred steps every night, and there are no footprints. "
            "The hands have left. His wife has packed. At midnight the scythe comes down from its hook in the barn "
            "and goes to work by itself, row after row, toward the house.",
            read="They stand along the fence with their arms out, like people who are waiting to be let in. "
            "Somebody has given each of them a hat. One of them is wearing a child's.",
            people=(
                "Edmund Tallow - fifty, generous, sleepless; counts the scarecrows again and again",
                "Agnes Tallow - his wife of one year, asks the questions that he doesn't want asked",
                "Peg - kitchen maid, twelve, isn't afraid of them and won't say why",
            ),
            places=("the garden fence", "the barn", "the kitchen with its shutters nailed"),
            checks=(
                "Perception 12: each has something in its straw that glints, a button or a buckle",
                "Insight 12: Tallow isn't surprised, he's ashamed",
                "Survival 12: no one has walked here, but the stubble is singed in seven small rings",
            ),
            foes=(Foe("haunted", "the scythe from the barn, mowing toward the door"),),
            treasure=("10 gp from Tallow, and ten more in the morning", "a brass button with a harp on it"),
            secrets=(
                "The scarecrows do no harm. It's the tools that are angry",
                "Peg puts out a cup of water for them every evening",
            ),
            leads=(
                "At dawn the seven stand inside the fence, and one of them has a hand on the gate",
                "Peg: 'They only want to come in and sit down. They're tired'",
            ),
            ends="the hero has seen a night at the farm and wants to know who the seven are",
        ),
        Part(
            "Buttons and Buckles",
            "Find out who the seven are.",
            "In the straw of each is one thing that burned and didn't burn up: a button with a harp, half a comb, a "
            "pipe, a ring, a soldier's buckle, a thimble, and a tin whistle a child would have. In the village "
            "nobody remembers seven harvest hands who came over the river last year, and everybody remembers a bit "
            "too quickly. The priest has seven names in his book with no graves to them.",
            read="The innkeeper looks at the button on the counter, and then at the door, and then she says that "
            "she's closing. It's eleven in the morning.",
            people=(
                "Widow Brannock - innkeeper, lent them a room and never got it back out of her mind",
                "Father Dunstan - old, drinks; wrote the names down, because somebody should",
                "Constable Harker - Tallow's cousin, tells the hero that it was an accident before he's asked",
            ),
            places=("the Sheaf, the village inn", "the chapel", "the field where the old barn stood"),
            checks=(
                "Persuasion 12: Brannock has their bundles under the stairs still",
                "Investigation 12: the ashes of the old barn, and a padlock in them, shut",
                "Religion 11: seven names, and the youngest was eight",
            ),
            foes=(Foe("raiders", "two friends of the constable's, to walk the hero out of the village"),),
            treasure=("a letter that one of them wrote home and never sent", "healing potion, from Father Dunstan's shelf"),
            secrets=(
                "The barn burned with seven people in it, and it was locked from the outside",
                "The whole village helped to rake the ashes, and was given a week's flour each",
            ),
            leads=(
                "The letter: 'Mr. Tallow says that we'll be paid when the last cart is in, and until then we're to "
                "stay where he can find us'",
            ),
            ends="the hero has the seven names and knows about the lock",
        ),
        Part(
            "The Last Cart",
            "Learn what happened on the last night of last year's harvest.",
            "The seven can't speak, but they can show. Whoever puts each thing back where it belongs, or simply sits "
            "down among them after dark, sees last year: the last cart comes in, seven people wash their hands and "
            "wait to be paid, and Tallow hasn't got it, because he has lost it at cards to a man with a red glove. "
            "He locks the barn so they won't leave before morning. He means to go and borrow it. There's a lantern. "
            "And something in the field tonight doesn't want the hero to see the rest.",
            read="The straw hand closes around yours. It's warm. And then it's a year ago, and somebody is playing "
            "a tin whistle, and everybody is so tired that they're laughing.",
            people=(
                "Old Brighid - eldest of the seven, sixty, mother or aunt to the rest; wants the thing done properly",
                "Cormac - eight, had the whistle; stands nearest to the house because he was promised a bed",
            ),
            places=("the field by night", "the old barn, as it was"),
            checks=(
                "Wisdom save 12 to remember which year it is",
                "Perception 13 in the vision: the man with the red glove comes back, and it's he who drops the lantern",
                "Religion 13 or Insight 13: they aren't here for blood. They hold their hands out palm up",
            ),
            foes=(Foe("bones", "what the fire left, which has no name and only hates"),),
            treasure=("a tin whistle", "the wage list, seven names, 4 gp against each"),
            secrets=(
                "Tallow locked the door. He didn't light the fire. He has believed for a year that he did",
                "It was the gambler Lucan Roe, who came back to rob the house and was seen",
            ),
            leads=("Lucan Roe deals cards every night at the Sheaf this week, and he still wears the one red glove",),
            ends="the hero knows about the wages, the lock and the man with the red glove",
        ),
        Part(
            "A Man with One Glove",
            "Bring Lucan Roe to answer for the fire.",
            "Roe is good company and a good player, and under the glove is a burn the shape of a lantern's handle. He "
            "can be played for the truth, shown the whistle, tricked into taking off the glove, or followed when he "
            "runs, and he runs toward the river by the shortest way, through the wheat. He has friends with him and "
            "money that used to be somebody's wages. In the wheat seven shapes are standing where there were none.",
            read="He shuffles with one hand. He smiles at you as if you'd met before, and deals you in without being "
            "asked.",
            people=(
                "Lucan Roe - thirty-five, quick, pleasant; hasn't slept with the lamp out since last year",
                "Widow Brannock - will say what she saw, if somebody else says it first",
            ),
            places=("the back room of the Sheaf", "the road", "the wheat, higher than a man"),
            checks=(
                "Sleight of Hand 13 or Insight 13 at the cards",
                "Persuasion 13: a room full of people who have all kept quiet for a year",
                "Survival 13 in the wheat at night",
            ),
            foes=(Foe("raiders", "Roe's friends, with Roe between them and the door"),),
            treasure=("28 gp, which is exactly what it was", "a marked deck"),
            secrets=("Roe has been trying to lose that money all year. He always wins",),
            leads=("Tonight is the last night of the harvest, and Tallow is alone in the house with the door unlocked",),
            ends="Roe is caught, dead, gone, or standing in the wheat with seven people around him",
        ),
        Part(
            "Wages",
            "See that the seven get what they came for.",
            "The seven are on the porch. They've come for four gold each and for a word from Tallow, and they'll take "
            "nothing else. But the thing that the fire left has come as well, in the shape of the barn door, burning, "
            "and it wants the house and everybody in it. Tallow can be made to open the door and pay them, each by "
            "name, into the straw hand. While he does it, somebody has to stand between the door and the fire.",
            read="Seven shapes stand on the porch with their hats in their hands. Behind them the field is red, and "
            "it isn't the sunrise.",
            people=(
                "Edmund Tallow - would rather burn, until somebody puts the list into his hand",
                "Agnes Tallow - reads the names out when he can't",
                "Peg - Cormac's friend from last year; has kept his supper warm",
            ),
            places=("the porch", "the front room", "the yard, on fire"),
            checks=(
                "Persuasion 13 to get Tallow up off the floor",
                "Athletics 12 with the well bucket",
                "Religion 13: say the names, and each name makes it smaller",
            ),
            foes=(Foe("bones", "what was left of the fire, and it has the barn door for a shield", name="The Ember", boss=True),),
            treasure=("Tallow's strongbox, 50 gp, if anybody wants it", "gloves of missile snaring, Brighid's work gloves"),
            secrets=("If they aren't paid by sunrise they stay another year, and next year they won't come so politely",),
            leads=("At sunrise there are seven coats on the porch, neatly folded",),
            ends="the seven are paid, or the sun is up",
        ),
        Part(
            "Seven Stones",
            "Set something up in the field where the barn stood.",
            "In the morning the village comes, one by one, with flour. Somebody has brought a chisel. Father Dunstan has "
            "the names. Tallow will go to the magistrate by himself if he's let, and Agnes will run the farm, and pay "
            "on Fridays. Somebody over the river should get a letter that was never sent. Peg has a tin whistle, and "
            "she isn't bad.",
            people=(
                "Agnes Tallow - asks the hero to read the stones for mistakes",
                "Peg - hears the second part of the tune from the field, and keeps playing",
            ),
            leads=("The letter is addressed to a village that the maps say was flooded forty years ago",),
        ),
    ),
)  # fmt: skip
