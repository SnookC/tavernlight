from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=16,
    title="The City Under Glass",
    tone="hot, clever and treacherous",
    setting="A desert where a star once fell and melted the dunes; under the glass lies the city of an engineer-queen who "
    "left her treasure to whoever could survive her sense of humour.",
    kind="a race through a trapped city",
    level=9,
    blurb="Queen Ankheret built eight traps and a joke. Nobody has ever heard the end of the joke. The glass over "
    "her city cracks open for nine days, once in a lifetime, and it cracked this morning.",
    parts=(
        Part(
            "The Caravan of Fools",
            "Join an expedition before the glass closes.",
            "The wells of Tal Isham, the last water. Six expeditions are camped here, and all of them have a map. The hero "
            "needs camels, water and a place in the race. Everybody sells advice. An old woman sells jokes, one copper "
            "each, and all of them are about doors. At noon the horizon flashes like a mirror: the glass is open.",
            read="Six flags, six cooks, six fights. A man is selling maps by weight. Far out, something catches the sun, and "
            "the whole camp stops talking at once.",
            people=(
                "Nefret bint Sahar - caravan leader, has buried two husbands and one map-maker",
                "Count Emeric Vasse - rival, elegant, brings his own ice",
                "The Joke Seller - very old, very amused",
            ),
            places=("the wells", "the map sellers' row", "the camel lines"),
            checks=(
                "History 14: Ankheret built playgrounds before she built tombs",
                "Persuasion 14 for Nefret's camels and a fair share",
                "Survival 14 to judge how much water is enough",
            ),
            foes=(Foe("raiders", "a rival's men, come for the hero's waterskins"),),
            treasure=("six waterskins and a good camel", "a true map, and four false ones"),
            secrets=("Each of the Joke Seller's jokes is the answer to one of the traps",),
            leads=("The flash comes from the Mirror, three days in. Vasse leaves tonight",),
            ends="the hero's party sets out",
        ),
        Part(
            "The Mirror",
            "Cross the glass and find the way down.",
            "Three days of scorching heat, a sandstorm on the second, and then the Mirror: ten miles of black glass, "
            "blinding by day, singing by night as it cools. Travel after dark and dig in at noon. Under the glass, as if "
            "in a pond, lie roofs, streets, and a statue looking up. The way in is a crack as wide as a cart. Another "
            "expedition has found it. They're all still standing there.",
            read="You're walking on a city. There are chimneys under your boots, and a garden, and a stone cat on a wall. It's "
            "looking at you. It is, however you walk, looking at you.",
            people=(
                "Nefret bint Sahar - knows the desert's moods, not this one",
                "Dr. Philippa Quayle - last of the expedition from Oss, hiding in a barrel",
            ),
            places=("the dunes", "the Mirror", "the crack"),
            checks=(
                "Constitution save against the heat for whoever has no water",
                "Perception 15 in the sandstorm, with disadvantage",
                "Athletics 14 down the crack on ropes",
            ),
            foes=(Foe("desert", "what lives in the shade of the crack"),),
            treasure=("the Oss expedition's kit", "goggles of night, slightly sandy"),
            secrets=(
                "The men at the crack are glass. It's quick, and it comes at noon, when the sun is right overhead",
            ),
            leads=("The street below leads to a gate with a smiling face on it",),
            ends="the hero stands in the city",
        ),
        Part(
            "The Smiling Gate",
            "Get through the queen's first four traps.",
            "Ankheret's rules are carved over the gate: no trap without a warning, no warning without a joke. A hall whose "
            "flagstones click (poisoned darts); a treasure chest on a stand, obviously (a needle in the lock); a floor "
            "with a pattern missing one tile (a hidden pit, with a slide, and spikes on the second one); a rope that says "
            "'don't' (a falling net). Clever players should feel clever. Vasse's people have gone in ahead, "
            "and have left some of themselves behind.",
            read="The gate has a mouth, and the mouth is the door. Over it are words in five languages. The last is in yours, and it "
            "looks freshly cut: 'Mind your step. I did say.'",
            people=(
                "Dr. Philippa Quayle - reads the inscriptions, laughs in spite of herself",
                "Corporal Thibault - Vasse's man, in the net since yesterday",
            ),
            places=("the clicking hall", "the obvious chest", "the unfinished floor"),
            checks=(
                "Perception 15 for the plate; Investigation 15 for the pits",
                "Sleight of Hand 15 to draw the needle",
                "Intelligence 14, or one of the Joke Seller's jokes, to see each warning",
            ),
            foes=(Foe("clockwork", "the queen's ushers, who tidy up"),),
            treasure=(
                "a chest that holds a note: 'Honestly!'",
                "gems worth 250 gp in the ushers' dustpan",
            ),
            secrets=("The ushers don't harm anybody who thanks them",),
            leads=("Corporal Thibault will tell what lies ahead for a drink of water",),
            ends="the hero comes out at the Queen's Walk",
        ),
        Part(
            "The Queen's Walk",
            "Survive the other four, and Count Vasse.",
            "A processional street, straight as a ruler. Statues that breathe fire when somebody admires them; a roof held up "
            "by one pillar with a bow on it (it collapses); a slope, a pressure plate and a very large round stone; "
            "and at the end a plain door with no trap at all, which has killed more people than the rest: they stand in "
            "front of it until noon. Vasse catches up here, or is caught up with.",
            read="There's a groove worn down the middle of the street, perfectly round. A long way up the slope, at the far end, stands a "
            "stone ball the height of a house. Somebody has painted a smile on it.",
            people=(
                "Count Emeric Vasse - gracious in victory, which he assumes",
                "The Steward - a brass head on a table, bored for nine hundred years",
            ),
            places=(
                "the breathing statues",
                "the pillar with the bow",
                "the slope",
                "the plain door",
            ),
            checks=(
                "Arcana 15 to read the glyph for fire, and scratch it out",
                "Dexterity save 15 when the stone rolls",
                "Wisdom 14 simply to open the plain door",
            ),
            foes=(
                Foe("raiders", "Vasse and his swords"),
                Foe("clockwork", "the statues that aren't only statues"),
            ),
            treasure=(
                "Vasse's own true map",
                "wand of secrets from the Steward, who has no hands to use it",
            ),
            secrets=("The Steward knows the end of the joke. He's sworn to tell nobody who asks",),
            leads=("Behind the plain door there are stairs, and a smell of bread",),
            ends="the plain door stands open",
        ),
        Part(
            "The End of the Joke",
            "Meet Queen Ankheret and claim what she left.",
            "The queen sits in a kitchen. She has been dead nine hundred years, and it hasn't slowed her down. Her "
            "treasure room was emptied long ago, by herself: she spent it on the city's children. What she guards is what "
            "fell from the sky: a hungry thing in a cellar, asleep under the glass, which she caught with the only "
            "trap that ever mattered. The city is the bait. The joke keeps people coming who are clever enough to "
            "take over the watch. She's so tired. It's waking.",
            read="She's all bones and bracelets, and she's kneading dough. 'Sit,' says the queen. 'You were very good on the stone. "
            "Did you like the stone?'",
            people=(
                "Queen Ankheret - delighted, lonely, dead",
                "The Joke Seller - her youngest daughter, it turns out",
            ),
            places=("the kitchen", "the empty treasure room", "the cellar where the star is"),
            checks=(
                "Insight 14 to hear what she's asking for",
                "Arcana 16 to mend the ninth trap",
                "Charisma save 15 against the thing's hunger",
            ),
            foes=(
                Foe("fiends", "the fallen thing", name="the Fallen Star", boss=True),
                Foe("bones", "whoever it has eaten"),
            ),
            treasure=("the queen's bracelets, worth 900 gp", "ring of spell storing, in the flour"),
            secrets=("The ninth trap needs somebody to laugh, and mean it, while the lid closes",),
            leads=("The glass closes at noon",),
            ends="the thing is caught again, dead or loose",
        ),
        Part(
            "Bread at Tal Isham",
            "Tell it at the wells.",
            "The aftermath. The glass has healed without a seam. At the wells six cooks have run out of quarrels, and everybody "
            "wants to know what was in the treasure room. The hero may tell them, or tell them a joke. The old woman gives "
            "back the coppers that she took, and shuts up her stall.",
            people=(
                "Nefret bint Sahar - has made more from selling water to losers than anybody made from the city",
                "Dr. Philippa Quayle - writing a book that no one will believe",
            ),
            leads=(
                "The queen's bracelets are stamped by a bank that's older than the desert: Aurumvex",
            ),
        ),
    ),
)
