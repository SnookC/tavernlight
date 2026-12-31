from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=15,
    title="The White Silence",
    tone="vast, cold and quietly heroic",
    setting="The last harbour before the ice, where a ship lost for forty years has been seen again, frozen upright, with "
    "lamps burning in her cabin windows.",
    kind="an expedition into the ice",
    level=6,
    blurb="The Patient Heart went north forty years ago and didn't come back. Last week a hunter saw lights "
    "aboard her. This morning a letter came from her captain, and the ink was still wet.",
    parts=(
        Part(
            "Last Harbour",
            "Outfit an expedition to the Patient Heart.",
            "Nethermost: forty houses, one inn, no trees. The letter is addressed to a daughter who was four when the ship "
            "sailed and is now the harbour master. It says: do not come. She means to go, and she needs people. There are "
            "dogs, sledges and three guides who disagree. What the hero takes along will matter: furs, oil, food, rope. "
            "Somebody in the inn is asking the same questions, with more money.",
            read="The gulls stop here, and so do the roads. Beyond the last house there's a pole with a bell on it, and beyond "
            "the bell there's nothing at all, very bright, all the way up.",
            people=(
                "Harbour Master Signe Aldane - forty-four, practical, sleeps with the letter under her pillow",
                "Uki - ice guide, laughs seldom and always at the right moment",
                "Professor Lucan Drey - rich, charming, wants what the ship went to find",
            ),
            places=("the inn called The Warm Side", "the dog yards", "the bell on the pole"),
            checks=(
                "Survival 13 to choose what's needed, and what will only weigh",
                "Animal Handling 13 for a good team of dogs",
                "Insight 14: Drey has seen the ship's old charts, and says that he hasn't",
            ),
            foes=(
                Foe("wolves", "a pack that has come in off the ice, afraid of something behind it"),
            ),
            treasure=(
                "ten days of oil and pemmican",
                "a brass sextant worth 80 gp",
                "a captain's wet letter",
            ),
            secrets=("The ink is wet because it's seal blood, and it was written this month",),
            leads=("Uki knows a way by the pressure ridges. Drey has hired the other two guides",),
            ends="the sledges leave Nethermost",
        ),
        Part(
            "The Ridges",
            "Cross the ice to the ship.",
            "Six days. Killing cold, light that lies about distance, a blizzard on the third. Let every day ask for one "
            "decision: go on or dig in, spend the oil or save it, trust the ice or go around. On the fourth day there's a "
            "cairn, with a sailor in it, well kept, buried with care, forty years dead. On the fifth, somebody is walking "
            "beside them, far off, at the same pace.",
            read="There's no sound. You hadn't known how much sound there always is. Then, a long way down, the ice says "
            "something to itself.",
            people=(
                "Uki - sings to the ice so that it knows who's coming",
                "Signe Aldane - counts steps, out loud, when she's afraid",
            ),
            places=("the pressure ridges", "the cairn", "a camp in the lee of a blue wall"),
            checks=(
                "Survival 14 each day to keep the way",
                "Constitution save 10 for each part of a day in the open, or exhaustion",
                "Dexterity save 13 as the thin ice goes under the second sledge",
            ),
            foes=(
                Foe("wolves", "winter wolves who hunt by listening"),
                Foe("haunted", "the one who walks beside them"),
            ),
            treasure=("the sailor's journal", "a flask of brandy forty years old"),
            secrets=("The walker is the ship's cook, who set out for help and has never stopped",),
            leads=(
                "The journal ends: 'She sings now when it's still. The Captain has forbidden us to answer.'",
            ),
            ends="the masts are in sight",
        ),
        Part(
            "The Patient Heart",
            "Find out who is burning lamps aboard.",
            "The ship stands upright in the ice, swept and mended. Table laid for thirty. Captain Aldane receives them in "
            "her cabin, not a day older than her portrait. So are eleven of the crew. They can't leave: a mile from the "
            "ship, forty years catch up with them. They keep watch over a hole in the ice, in turns, and have done so "
            "every night. She'll give supper to anybody, and she won't look at her daughter.",
            read="'You'll want to take off your boots,' says the Captain. 'We keep a clean ship.' There are tarts. They're warm. "
            "The woman beside you has her mouth open, and is four years old again.",
            people=(
                "Captain Marit Aldane - thirty-six for forty years, funny, unbending",
                "Mister Oyelaran - first mate, plays the fiddle on watch so nobody hears",
                "The Boy - eleven, was always going to be a sailor",
            ),
            places=("the great cabin", "the crew's garden under the lamps", "the hole in the ice"),
            checks=(
                "Persuasion 14 to make the Captain speak of the letter",
                "Arcana 14: time doesn't pass here because something is holding its breath",
                "Wisdom save 14 for whoever stands watch by the hole",
            ),
            foes=(Foe("deep", "what comes up the hole on the stillest night"),),
            treasure=("a place at the table", "boots of the winterlands from the slop chest"),
            secrets=(
                "They broke through into a hall under the ice, and woke somebody. The watch keeps her from the stairs",
                "The Captain wrote thirty-nine letters. She sent only the one that said not to come",
            ),
            leads=(
                "Professor Drey's lamps are coming over the ridges, and he has brought blasting oil",
            ),
            ends="the hero knows what the watch is for",
        ),
        Part(
            "The Hall Below",
            "Go down before Drey does.",
            "Under the ice is a hall for people twenty feet tall, with a feast still on the table, frozen in mid-laugh. The "
            "Winter Court sat down to dinner when the world was younger, and one of them sang, and it was so beautiful that "
            "time stopped to listen. She's still singing, one note, too slow for ears. Drey wants the crown off the king's "
            "head. The guards at the doors were told to let nobody leave.",
            read="Every torch has a flame of blue ice. At the end of the hall a giantess stands with her mouth a little open. You feel "
            "the note in your teeth.",
            people=(
                "Professor Lucan Drey - brave, vain, honestly can't see why not",
                "The Singer - has been waiting for the end of the bar",
                "The Seneschal - a frost giant made of nothing but manners",
            ),
            places=("the stairs, each step to the waist", "the feast", "the Singer's dais"),
            checks=(
                "Athletics 14 on the giant stairs",
                "Performance 15 to hear where the song is going",
                "Persuasion 15 or a good guest's gift for the Seneschal",
            ),
            foes=(
                Foe("giants", "the door wards, still under orders"),
                Foe("raiders", "Drey's hired men, cold and underpaid"),
            ),
            treasure=(
                "a king's drinking horn worth 500 gp",
                "ring of warmth on a cupbearer's finger",
            ),
            secrets=(
                "If the note ends, time comes back to the hall, and to the ship",
                "The crown is what keeps the king asleep. He isn't a good king",
            ),
            leads=("Drey has reached for the crown",),
            ends="the crown moves",
        ),
        Part(
            "The King Wakes",
            "Stop the Winter King from leaving his hall.",
            "The king opens his eyes, and it starts to snow indoors, and in Nethermost, and farther south than it has ever "
            "snowed. He wants his winter back, all of it. He can be fought, he can be crowned again, or the Singer can be "
            "helped to finish: then the song ends as songs do, and the Court with it, and forty years come due aboard the "
            "Patient Heart. The crew knows. They vote on it, with buttons, in a hat.",
            read="He's taller than the hall was built for. 'Who has let the fire go out?' he asks. There has never been a fire. All "
            "down the table, ice cracks, and heads begin to turn.",
            people=(
                "The Winter King - courteous, enormous, has never been told no",
                "Captain Marit Aldane - brings the ship's bell down the stairs on her own back",
                "Mister Oyelaran - knows the rest of the tune. He has been working on it for forty years",
            ),
            places=("the breaking hall", "the dais", "the stairs, with the sea coming in"),
            checks=(
                "Performance 16 to finish the song with the fiddle and the bell",
                "Athletics 16 to set the crown back",
                "Constitution save 15 against the king's breath",
            ),
            foes=(
                Foe("giants", "the Winter King", name="the Winter King", boss=True),
                Foe("wolves", "his hounds, from under the table"),
            ),
            treasure=("the crown of rime, worth a duchy or a war", "staff of frost"),
            secrets=("The Boy voted twice. Nobody will say so",),
            leads=("The ice is moving for the first time in forty years, and the ship with it",),
            ends="the king sleeps, or is dead, or the song is over",
        ),
        Part(
            "The Bell on the Pole",
            "Bring home whoever can come home.",
            "The aftermath. It may be a ship under sail with an old woman at the wheel and another at her side. It may be a "
            "sledge with a bell on it. The whole of Nethermost stands at the last house. Somebody rings the bell on the "
            "pole, which means: we see you.",
            people=(
                "Signe Aldane - has thirty-nine letters to read",
                "Uki - will take the hero back over the ice, any time, for nothing",
            ),
            leads=(
                "South of the snow line, there are wolves on roads that haven't seen one in a hundred years",
            ),
        ),
    ),
)
