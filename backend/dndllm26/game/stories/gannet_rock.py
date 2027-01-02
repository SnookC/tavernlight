from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=27,
    title="Nobody Leaves Gannet Rock",
    tone="salty, sly and tense; everybody is lying, and most of them for a good reason",
    setting="Gannet Rock, a prison on a lump of stone nine miles out, where the sea does the work of the walls and the "
    "supply boat comes once a month.",
    kind="a prison break, from the inside",
    level=3,
    blurb="Getting into the prison on Gannet Rock takes a forged paper and a strong stomach. Getting old Ines Calloway out "
    "again is the job. Nobody has seen the governor for a year, and dinner is excellent.",
    parts=(
        Part(
            "One Way In",
            "Get onto Gannet Rock without staying there for good.",
            "Ines Calloway, seventy-one, drew the only true chart of the Teeth, and she's been on Gannet Rock for it for nine "
            "years. Somebody pays well to have her back. The hero goes over with the supply boat, as a prisoner, a new warder "
            "or a crate of turnips, with a paper that's nearly genuine. Captain Hester Drum puts in for one hour and comes "
            "back in thirty days. On the landing things are searched, counted, and now and then eaten.",
            read="The Rock comes up out of the spray like a bad tooth. There isn't a wall on it. There's only a stair, two "
            "hundred steps, and at the top a very small door with a very large man in front of it.",
            people=(
                "Captain Hester Drum - of the supply boat, fifty; asks no questions, and charges for not asking",
                "Silas Hobday - chief warder, huge, correct, sweats when he says 'the governor'",
                "Tobit Sparrow - eleven, was born on the Rock; has never seen a tree, and asks everybody about them",
            ),
            places=("the landing, which is under water twice a day", "the two hundred steps", "the searching room"),
            checks=(
                "Deception 13, and a straight face, for the paper",
                "Sleight of Hand 13 to get a tool past the searching room",
                "Athletics 12 on the landing, when the seventh wave comes",
            ),
            foes=(Foe("deep", "what waits at the landing for whatever falls off the boat"),),
            treasure=("20 gp in advance, sewn into a hem", "a spoon, which is worth more here"),
            secrets=("Hobday salutes a door behind which nobody has answered for a year",),
            leads=("Tobit knows each stair on the Rock, and wants to be told about trees for it", "New arrivals see Number Nine first, and the governor never"),
            ends="the boat has gone and the door is shut",
        ),
        Part(
            "Rules of the House",
            "Find Ines Calloway, and learn how the Rock works.",
            "It's the cleanest prison in the realm. There are two hundred prisoners and eleven warders, everybody has a job, and "
            "the soup is good. It isn't the warders who run it. There's Dorcas Mudd, who has the laundry, and there's Number "
            "Nine, Auberon Quick, a forger with lovely manners, who has the ink. Ines Calloway keeps the library, which has "
            "four books. She'll come along at once, she says, as soon as somebody tells her how one gets two hundred people off "
            "a rock. She isn't leaving without them.",
            read="Somebody has hung curtains. In the yard two hundred people are having their dinner at long tables, and as you "
            "come in all the spoons stop at once.",
            people=(
                "Ines Calloway - mapmaker, seventy-one, sharp as a pin; has had the way out in her head for nine years",
                "Auberon Quick - Number Nine, forger, charming; hasn't told anybody what he's so afraid of",
                "Dorcas Mudd - has the laundry and the women's yard; breaks chairs, and knits",
            ),
            places=("the yard with its long tables", "the laundry, full of steam", "the library with four books"),
            checks=(
                "Insight 13: everybody is being very careful not to mention the governor",
                "Athletics 13 or Performance 13 to be somebody, on the first evening",
                "Investigation 13: the governor's orders, in a fine hand, smell of the same ink as Quick's fingers",
            ),
            foes=(Foe("raiders", "four prisoners who used to run the yard, and would like to again"),),
            treasure=("a file in a loaf", "healing potion, from the laundry"),
            secrets=("Quick has been writing the governor's letters to the capital for a year. He's too good at it: the capital is delighted",),
            leads=("Ines: the only way off the Rock begins under the governor's rooms", "Quick's latest letter from the capital has come back sealed in black, and he won't say what's in it"),
            ends="the hero has to get into the governor's rooms",
        ),
        Part(
            "The Governor's Rooms",
            "Call on the governor.",
            "Governor Lionel Frost sits at his desk in his coat, with a pen in his hand, and has been dead for a year. It was "
            "his heart. If the capital had heard of it, there'd have been a new one, and the last one before Frost was a "
            "monster. So the warders and the prisoners agreed, for once. In the desk lies the black letter. The Rock is to be "
            "given up: the warders are to leave with the next boat, and the lower cells are to be left open to the long tide. "
            "And the boat isn't due in thirty days. It'll be here the day after tomorrow, with an inspector.",
            read="It's cold, and it smells of lavender and something under the lavender. He's sitting with his back to you. "
            "Somebody has dusted him.",
            people=(
                "Governor Lionel Frost - dead, neatly dressed; his eyes have been closed by somebody kind",
                "Silas Hobday - has carried up a cup of tea every morning for a year, and carried it down again",
                "Auberon Quick - comes in behind the hero, and for once has nothing to say",
            ),
            places=("the governor's study", "the bedroom, with the trapdoor under the bed", "the seaward balcony"),
            checks=(
                "Stealth 13 past the warder on the stair, or Persuasion 13 with Hobday",
                "Medicine 12: nobody killed him",
                "Investigation 14 under the bed: a trapdoor, painted over forty years ago",
            ),
            foes=(Foe("haunted", "the governor's own precautions: what he had put in the corridor against visitors"),),
            treasure=("the black letter", "the governor's keys", "goggles of night, in a drawer"),
            secrets=("Hobday has known of the letter for two days, and hasn't told his men that he means to stay",),
            leads=("The trapdoor leads down into the old lighthouse shaft", "The inspector's name is Cordelia Nash, and she has never been lied to successfully"),
            ends="the hero knows about the long tide and the trapdoor",
        ),
        Part(
            "Under the Rock",
            "Find the way down through the old lighthouse.",
            "Before the prison there was a light here, and it wasn't on top of the Rock but inside: a shaft, two hundred feet, "
            "with a stair round the wall and a cave at the bottom, where boats lay. There are still boats: three whaleboats and "
            "a barge, on slips, dry and rotten in places. It would hold two hundred, if they breathed in. Something has lived "
            "down here since the light went out. It's old, it's large, it has eight arms, and it's very fond of things that "
            "shine.",
            read="The stair goes down and round and down. There's a light below, green and slow, and you've been looking at it "
            "for a while before it blinks.",
            people=(
                "Tobit Sparrow - wasn't asked, came along; has been feeding it for years",
                "Ines Calloway - counts the steps, and compares them with the ones in her head",
            ),
            places=("the shaft with its stair", "the boat cave", "the sea gate, rusted shut"),
            checks=(
                "Acrobatics 13 where the stair is missing",
                "Animal Handling 14, and something shiny, for what lives there",
                "Athletics 14, or eleven people on one rope, for the sea gate",
            ),
            foes=(Foe("deep", "Old Granny, in the boat cave, if nobody has brought her anything", name="Old Granny", boss=True),),
            treasure=("a whaleboat that floats", "40 gp in things that shine", "potion of water breathing"),
            secrets=("The sea gate opens outward only when the tide is at its highest. That's the long tide, and it's tomorrow night",),
            leads=("The boats need pitch, rope and eighty pairs of hands by tomorrow", "On the horizon is a sail, a day early"),
            ends="there's a way out, and it's the same as the danger",
        ),
        Part(
            "The Night of the Long Tide",
            "Get two hundred people off Gannet Rock in one night.",
            "Inspector Cordelia Nash is on the stairs and wishes to see the governor. Below, the water is in the lower cells and "
            "rising. Two hundred prisoners are carrying boats, and eleven warders have to decide what they are. Somebody has to "
            "keep the inspector busy, and somebody has to open the sea gate at the one right minute. The four from the yard "
            "have thought it over, and want a boat for themselves. Let the water climb one step with every scene.",
            read="It has begun to pour in under the doors of the lower cells, quite gently, like somebody who has all night. "
            "Upstairs a bell rings: a visitor.",
            people=(
                "Inspector Cordelia Nash - forty, exact, unbribable; was told that the cells were empty",
                "Dorcas Mudd - has a barge on her back, more or less",
                "Silas Hobday - has put on his best uniform",
            ),
            places=("the lower cells", "the governor's anteroom, where the inspector is waiting", "the boat cave, with the water rising"),
            checks=(
                "Deception 14 to give an inspector a governor for ten minutes, or Persuasion 14 to show her the black letter",
                "Athletics 13 to hold the barge off the rocks",
                "Perception 13 to hit the minute when the gate will open",
            ),
            foes=(
                Foe("raiders", "the four from the yard, who have found knives"),
                Foe("soldiers", "the inspector's guards, if nobody has told her the truth"),
            ),
            treasure=("the chart of the Teeth, drawn on a bedsheet", "two hundred people who owe the hero something"),
            secrets=("Nash signed the order without reading it. It's the only time she ever did",),
            leads=("Behind the gate are the Teeth, nine miles of them, at night, and Ines Calloway standing in the bow",),
            ends="the boats are out, or the Rock belongs to somebody else",
        ),
        Part(
            "Landfall",
            "See where two hundred people go, when they can go anywhere.",
            "A beach, a gray morning, and everybody has wet feet. Some of them did what they were locked up for, and most of them "
            "have been sitting for far too long. Inspector Nash has a report to write, and bites her pen. Whoever paid for Ines "
            "Calloway is waiting behind the dunes with a coach, and she'd like to hear his reasons first. And Tobit Sparrow "
            "stands with both arms round a tree.",
            people=(
                "Tobit Sparrow - would like to know whether they all do that, with the leaves",
                "Auberon Quick - offers the hero one document, any document, free of charge",
            ),
            leads=("On Ines's chart there's a rock in the Teeth that she left out on purpose, and she'll say why for a good dinner",),
        ),
    ),
)  # fmt: skip
