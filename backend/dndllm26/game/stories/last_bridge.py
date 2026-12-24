from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=11,
    title="The Last Bridge",
    tone="hopeful, against-the-odds heroics",
    setting="A river town holding the only bridge left against an advancing horde; refugees pour "
    "in and the walls are old.",
    kind="a siege, day by day",
    level=12,
    blurb="Eleven bridges on the river Aster. Ten are gone. The eleventh has a toll booth, a "
    "chestnut seller and nine days to live. They've asked if you're good at anything.",
    parts=(
        Part(
            "Nine Days",
            "Help Asterford get ready.",
            "Asterford: four thousand people, nine thousand refugees, eighty of the watch, walls "
            "with trees growing in them. The Host of the giant-king Hroth is nine days off. "
            "Provost Agnes Molloy gives the hero a chair at a table with too few people round it. "
            "Give the player a list and not enough days: walls, food, scouts, allies, the bridge "
            "itself. Everything they choose shows up later.",
            read="The chestnut seller hasn't stopped selling chestnuts. Behind him carts stretch "
            "back over the bridge and out of sight.",
            people=(
                "Provost Agnes Molloy - was a schoolteacher; still raises one finger for quiet",
                "Sergeant Bartholomew Gudge - watch; has never seen a battle, says so",
                "Yevka - refugee from the ninth bridge, twelve, knows how they do it",
                "Master Corwin Ashby - the engineer; built nothing taller than a barn",
            ),
            places=("the bridge with its toll booth", "the school, now headquarters", "the walls"),
            checks=(
                "History or Investigation 15: the wall is weakest by the tannery",
                "Persuasion 15 gets the refugees digging, singing even",
                "Survival 15 to scout the Host's vanguard",
            ),
            foes=(Foe("goblins", "raiders ahead of the Host, among the carts"),),
            treasure=("the town's one good suit of armour, +1 chain mail",),
            secrets=(
                "The council has voted, five to four, to blow the bridge with the refugees "
                "still on it",
            ),
            leads=("Allies might come from three places: the river folk, the old fort, the hills",),
            ends="the hero has chosen what to see to first and does it",
        ),
        Part(
            "Whoever Will Come",
            "Find friends for Asterford.",
            "Three possible allies, time for two. The river folk want an old wrong righted (a "
            "drowned boat, a toll never lifted). The old fort is held by deserters who are ashamed "
            "and well armed. In the hills lives a giantess, Marrow-Anne, who left the Host and "
            "would like never to think about it again. Each is a journey, a talk and a danger.",
            read="Three roads go out of Asterford on this side. The Provost has drawn all three on "
            "the blackboard, and beside each, in a neat hand, 'Two days'.",
            people=(
                "Mother Eddy - river folk, will count every plank she is owed",
                "Captain Florian Reeve - deserter, once much loved",
                "Marrow-Anne - hill giantess, knits; knows how Hroth thinks",
            ),
            places=("the reed harbour", "Fort Constance", "Marrow-Anne's cave"),
            checks=(
                "Persuasion 16, less with a gift that's more than a gift",
                "Intimidation will work on the fort once, and be remembered",
                "Athletics 15 to be taken seriously by a giantess",
            ),
            foes=(Foe("giants", "outriders of the Host on the hill road"),),
            treasure=(
                "ring of free action from the river folk's hoard",
                "a barrel of blasting powder",
                "120 gp",
            ),
            secrets=("Hroth can't swim, fears deep water and hides it from his own",),
            leads=("Smoke in the north. They are two days early",),
            ends="the hero returns to Asterford, with friends or without",
        ),
        Part(
            "The First Night",
            "Hold the walls until morning.",
            "The Host arrives: drums, torches from end to end of the hills, and Hroth's herald "
            "with an offer. Then the first assault. Play it in three moments at three places: the "
            "gate, the tannery wall, the school full of children. What was prepared holds; what "
            "wasn't costs somebody a name. Sergeant Gudge stops being afraid at some point, and "
            "notices.",
            read="The hills have come out in lights, as if the sky had been set down on the grass. "
            "Then all together, the lights begin to walk.",
            people=(
                "The Herald - an oni in good boots, offers the hero a fair price",
                "Sergeant Gudge - 'So that's what it's like.'",
                "Yevka - carries messages, won't be told",
            ),
            places=("the gate", "the tannery wall", "the school"),
            checks=(
                "Intimidation 16 before the herald; the whole wall is listening",
                "Athletics 16 to hurl a ladder back",
                "Medicine 14 in the school hall",
            ),
            foes=(
                Foe("goblins", "the ladders"),
                Foe("giants", "the one that came through the tannery"),
            ),
            treasure=("the herald's belt, 200 gp", "potion of superior healing from the Provost"),
            secrets=("The herald has a friend inside, on the council: Alderman Pyke",),
            leads=("Somebody opened the postern from within",),
            ends="the sun comes up on Asterford",
        ),
        Part(
            "The Postern",
            "Find who opened the door, and use it.",
            "A day of repair, funerals and suspicion. Alderman Pyke opened the postern for a "
            "promise that his family could cross. They're hostages in Hroth's camp. The hero can "
            "hang him, use him, or go out by the same door: into the camp by night, to free the "
            "hostages, spike the great ram, or see Hroth alone.",
            read="The bolt on the postern gate has been oiled. It's the only thing in the whole "
            "wall that has.",
            people=(
                "Alderman Everard Pyke - ruined, wants to be useful before he's hanged",
                "Hroth's youngest, Little Umma - fifteen feet tall, bored of war",
            ),
            places=("the postern", "the Host's camp", "Hroth's tent of sails"),
            checks=(
                "Investigation 15 to find Pyke, Insight 15 to understand him",
                "Stealth 16 through the camp, Deception 16 if stopped",
                "Sleight of Hand 16 on the ram's chain",
            ),
            foes=(Foe("giants", "the watch round the hostages"),),
            treasure=("potion of frost giant strength from the tent", "Hroth's map of the river"),
            secrets=("The Host is running, too: from a fire in the east that eats kingdoms",),
            leads=("Hroth will bring everything tomorrow, himself in front, because he must",),
            ends="the hero is back inside the walls",
        ),
        Part(
            "The Bridge",
            "Hold the bridge, or end it.",
            "The last day. The wall goes at noon and everybody falls back over the bridge, street "
            "by street. Allies arrive at the worst moment or the best. On the bridge there's room "
            "for one giant and one hero. It can be fought to the finish, blown with Hroth on it, "
            "or stopped: tell the Host why they're running, and offer them the far bank.",
            read="Behind you, thirteen thousand people are trying not to run. In front there's a "
            "chestnut stall, a toll booth, and Hroth, ducking under the arch.",
            people=(
                "King Hroth - cloud-grey, clever, frightened for his own",
                "Provost Molloy - one finger raised",
                "Master Ashby - under the arch with a slow match and wet matches",
            ),
            places=("the tannery breach", "Market Street", "the bridge"),
            checks=(
                "Persuasion 17 to offer peace; 14 if the hero has been to the camp",
                "Acrobatics 16 along the parapet",
                "Investigation 15 to help Ashby bring down one arch and only one",
            ),
            foes=(
                Foe("goblins", "the last push up Market Street"),
                Foe("giants", "the king on the bridge", name="King Hroth", boss=True),
            ),
            treasure=("belt of hill giant strength", "Hroth's crown, bent, 350 gp"),
            secrets=("If the bridge stands, two peoples will have to share it",),
            leads=("The fire in the east has a name: the Old Empire",),
            ends="the bridge is held, broken or shared",
        ),
        Part(
            "Chestnuts",
            "Count who is left.",
            "The aftermath. Lists read aloud in the school. A name on the blackboard for each who "
            "fell; nobody wipes it. The river folk mend boats for giants, or for nobody. Sergeant "
            "Gudge is asked to be Captain Gudge. The chestnuts are free today.",
            people=(
                "Yevka - has decided to be an engineer",
                "The chestnut seller - 'You look like you could do with one.'",
            ),
            leads=("A burned scholar on the last cart carries half a key and a map of the east",),
        ),
    ),
)
