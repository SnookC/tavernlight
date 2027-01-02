from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=28,
    title="The Day-Before Island",
    tone="sunlit, strange and adventurous, with a cold hand on the back of the neck",
    setting="Warm seas, and an island that comes up once in thirty years for three days; on its far side it's always "
    "yesterday.",
    kind="a treasure island where the footprints are your own",
    level=2,
    blurb="Three days, one island, a pirate's hoard and two ships that want it. The first footprints on the beach were made "
    "by your boots, and you haven't gone ashore yet.",
    parts=(
        Part(
            "Ink Still Wet",
            "Reach the island before the Magpie does.",
            "The Merry Widow has a chart to Captain Quick's island, and the ink on it is still wet, though navigator Lavinia Moon "
            "swears that it's been in the drawer for a month, and that it's her hand, and that she never drew it. Captain "
            "Philomena Stroud has buried four husbands and trusts a chart more than a man. At dawn the island is there. So is "
            "the Magpie, under Ezekiel Crowe, who would like to be first and isn't particular about how.",
            read="Where there was nothing but water last night, there's a hill with a cloud on it, and birds. Behind you, "
            "somebody in the rigging shouts that there's another sail.",
            people=(
                "Captain Philomena Stroud - of the Merry Widow, fifty-five, has been widowed four times; isn't merry",
                "Lavinia Moon - navigator, thirty, exact; can't explain the chart, and that frightens her",
                "Jem Tarrant - cabin boy, twelve, afraid of nothing except birds; wears a red cap",
            ),
            places=("the deck of the Merry Widow", "the reef with one gap in it", "the longboat"),
            checks=(
                "Survival 12 to read the gap in the reef",
                "Athletics 12 at the oars, or at the sheets",
                "Arcana 13: the ink isn't wet any more, it's wet again",
            ),
            foes=(Foe("raiders", "the Magpie's boat, which tries to get alongside first"),),
            treasure=("a share of the hoard, in writing", "a spyglass worth 15 gp"),
            secrets=("Mungo Brill, the cook, was here thirty years ago, and denies it before anybody has asked",),
            leads=("The beach is white and empty, except for a line of footprints that lead inland",),
            ends="the hero is standing on the beach",
        ),
        Part(
            "Your Own Boots",
            "Follow the footprints.",
            "They're the hero's own: the same boots, the same worn heel. They go up the beach, and they don't come back. The "
            "island is steep and green, and full of things that are a little further on than they ought to be: fruit already "
            "bitten, a fire that's still warm, a message scratched in bark. The cook has gone pale. Over the ridge the light is "
            "different, and whoever crosses it is there a day before he left. What was done yesterday has been done. What was "
            "only seen can still be otherwise.",
            read="You put your boot beside the print, and then into it. It fits. It's fresh, too: the edge is still crumbling, "
            "and there's nobody on this beach but you.",
            people=(
                "Mungo Brill - ship's cook, sixty, one leg; was ashore here once, and came back with one man too few",
                "Jem Tarrant - has found a red cap in a bush, just like his, only older",
                "Ezekiel Crowe - of the Magpie, laughs before he has finished a threat; is behind them, and has more men",
            ),
            places=("the beach", "the forest where the fruit is bitten already", "the ridge, with a different light behind it"),
            checks=(
                "Investigation 12: those boots carried more weight coming than they do now",
                "Insight 13: Mungo Brill knows each tree here",
                "Nature 12: it rained here tomorrow",
            ),
            foes=(Foe("beasts", "what lives in the forest, and has seen the hero before, and didn't like it"),),
            treasure=("a message in bark, in the hero's own hand: 'Left at the white tree'", "healing potion, half drunk"),
            secrets=("The hero will write that message, and had better",),
            leads=("The prints lead left at the white tree, and over the ridge", "Smoke is rising on the other side"),
            ends="the hero has crossed the ridge",
        ),
        Part(
            "The Camp from Tomorrow",
            "Find out what happened in the camp behind the ridge.",
            "There's a camp behind the ridge, and it's theirs: the Widow's tents, the Widow's kettle, a fire that went out "
            "yesterday, which is tomorrow. Nobody's there. There has been a fight, and there's one grave, a short one, with a "
            "red cap on it. Jem stands in front of it and doesn't say anything for quite a while. They have until tomorrow "
            "evening to see to it that it's empty. The tracks of the others lead up, to a cave behind the waterfall.",
            read="It's your camp. That's your blanket, with the burn in the corner from last night. The ashes are cold, and at "
            "the edge of the clearing somebody has set up a stone.",
            people=(
                "Jem Tarrant - looks at the cap on the stone, and takes off his own",
                "Lavinia Moon - begins to work it out with a stick in the sand, and has to sit down",
                "Captain Philomena Stroud - has buried four, and isn't going to bury a boy",
            ),
            places=("the cold camp", "the short grave", "the path up to the waterfall"),
            checks=(
                "Investigation 13 in the camp: the shot, or the blow, came from behind the kettle, in the evening",
                "Medicine 12, if somebody has the heart to open the grave: it's empty, apart from a boot and a stone",
                "Arcana 14: the grave hasn't happened yet, it has only been seen",
            ),
            foes=(Foe("raiders", "three men from the Magpie who have got here by another way, a day too early"),),
            treasure=("a page of Lavinia's log, dated tomorrow", "+1 dagger, lying in the ashes"),
            secrets=("The grave is empty because the hero will dig it, so that Crowe believes it",),
            leads=("The page from the log says: 'Ask Quick. She has done this before'", "Behind the waterfall somebody is singing, out of tune"),
            ends="the hero goes up to the waterfall",
        ),
        Part(
            "Nine Days with Captain Quick",
            "Find Captain Quick, and her hoard.",
            "Esmeralda Quick, the terror of five seas, went ashore here sixty years ago, and for her that's nine days. She's "
            "forty, sunburned and very tired of coconuts. Each night she buries her chest, and each morning it's yesterday, and "
            "she has it on her shoulder again. She'll give the hoard to anybody who tells her how one gets off. There's one way: "
            "somebody has to be standing on the beach on the third day who knows that she's coming. Her crew sailed without "
            "her. One of them was a boy called Mungo.",
            read="Behind the water it's dry, and bright with candles. A woman in a captain's coat is digging a hole, next to "
            "eight others. She doesn't look up. “If that's you again,” she says, “bring the other shovel.”",
            people=(
                "Captain Esmeralda Quick - pirate, forty for sixty years; magnificent, bored, and owes nobody an apology but one",
                "Mungo Brill - was her cabin boy; has dreamed of this for thirty years and never of what to say",
            ),
            places=("the cave behind the waterfall", "nine holes, one chest", "the shaft where it's the day before yesterday"),
            checks=(
                "Persuasion 13: she's met the hero already, and didn't think much of them",
                "Athletics 13: the chest weighs what it weighs",
                "Insight 12: she isn't angry with Mungo, she's been worried about him",
            ),
            foes=(Foe("haunted", "the guards that she set over the chest on the first night, and forgot how to call off"),),
            treasure=("Captain Quick's chest, 90 gp", "stone of good luck, which she considers broken", "a cutlass with a bite in it"),
            secrets=("In the chest, on top of the gold, lies a note in the hero's hand: 'Dig the grave yourself'",),
            leads=("The island goes down tomorrow at sunset, with whoever is on the wrong side of the ridge", "Crowe has found the camp, and is waiting there"),
            ends="the hero knows the way back, and what will happen in the camp",
        ),
        Part(
            "Before the Tide",
            "Save Jem, and get everybody off before sunset.",
            "It's the evening that they've seen already. Everything has to look as it did: the camp, the fight, the stone with "
            "the cap. Only it mustn't be true. Crowe comes out of the trees with a hand crossbow and nine men, and he wants the "
            "chest and somebody to make an example of. And when that's over, the water is coming up the beach, and a woman who's "
            "a hundred years old and forty has to run as she has never run. Whoever is over the ridge at sunset waits thirty "
            "years.",
            read="There's the kettle, and there's the blanket. The sun is where it was. Behind the kettle a twig snaps, just as "
            "you knew it would.",
            people=(
                "Ezekiel Crowe - has nine men, a hoard in sight and no idea that it's been yesterday",
                "Jem Tarrant - has a saucepan under his shirt, and is enjoying this much too much",
                "Captain Esmeralda Quick - has waited sixty years for somebody to be rude to",
            ),
            places=("the camp, at the same hour", "the ridge, with the light going", "the beach, and less of it every minute"),
            checks=(
                "Performance 13: a fight that looks as it has to look",
                "Perception 12 to be where Crowe's bolt isn't",
                "Athletics 13 down the hill, with a chest, or without one",
            ),
            foes=(Foe("raiders", "Crowe, who has to believe that he's won", name="Ezekiel Crowe", boss=True),),
            treasure=("Crowe's purse, 30 gp", "the Magpie, if somebody thinks of it"),
            secrets=("If anybody writes on bark 'Left at the white tree', then somebody will have found it",),
            leads=("The longboat is waiting, and the island has begun to hum",),
            ends="the sun goes down, and the hero is on one side of the ridge or on the other",
        ),
        Part(
            "Home by Yesterday",
            "Sail home, and arrive before you left.",
            "Nobody has worked it out properly, and so they get home on the day before they sailed. In the harbor lies the Merry "
            "Widow, and they'd better wait behind the headland until she's gone. Lavinia has to draw a chart, quickly, and put "
            "it into a drawer. Captain Quick looks at sixty years of prices, and swears. Mungo Brill has found what to say, and "
            "it took him the whole voyage.",
            people=(
                "Lavinia Moon - the ink won't dry in time, and now she knows why",
                "Captain Esmeralda Quick - asks whether anybody needs a ship, or an enemy",
            ),
            leads=("On the chart, in the corner, there's a second island, and Lavinia didn't draw that one",),
        ),
    ),
)  # fmt: skip
