from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=5,
    title="Ashfall Road",
    tone="desperate survival",
    setting="A caravan route across a land of grey ash after a mountain burned; water is worth "
    "more than gold.",
    kind="survival on a caravan road",
    level=3,
    blurb="Nine wagons, sixty-one people, eleven days of ash and water for eight. The caravan "
    "master would like somebody who can count, fight and keep a secret.",
    parts=(
        Part(
            "Nine Wagons",
            "Get the caravan of Berit Oyen onto the road.",
            "The caravan leaves Cinder Wells at dawn. Berit Oyen hires the hero to ride point. "
            "Three things go wrong before they have left: a wheel, a stowaway, and a water barrel "
            "that has been drilled. Introduce four or five people the player can grow fond of. "
            "Keep a count of the water: eight days at the start, eleven to go.",
            read="Grey from here to the edge of the world, and a road marked with poles so that "
            "you can find it when it's under your feet. A woman with a ledger looks you over and "
            "writes something down.",
            people=(
                "Berit Oyen - caravan master, has never lost a wagon, has lost a husband",
                "Doctor Amadou Fell - brings a locked chest and won't say what's in it",
                "Tilly Marsh - fourteen, the stowaway, throws a good stone",
                "Hask - driver of the ninth wagon, too cheerful",
            ),
            places=("the wells", "the wagon yard", "the first marker pole"),
            checks=(
                "Investigation 12: the hole was drilled from inside the wagon ring",
                "Persuasion 12 to keep Tilly aboard",
                "Animal Handling 12 with the oxen, who smell the ash",
            ),
            foes=(Foe("raiders", "well-thieves who want a barrel"),),
            treasure=("20 gp hiring money", "two waterskins", "an ash-mask"),
            secrets=("Hask drilled the barrel. The Ember Folk hold his brother",),
            leads=("The next water is Pillar Well, four days on",),
            ends="the wagons are on the road",
        ),
        Part(
            "The Grey Days",
            "Keep the wagons together through the ash.",
            "Four days of travel, played as three or four short scenes: a storm of ash with a rope "
            "from wagon to wagon; a buried village with a chimney still smoking; a quarrel over "
            "water; a night when something heavy walks round the ring. Choices cost water, time or "
            "people's patience.",
            read="By noon the sun is a coin behind a dirty curtain. The wagon ahead is a sound, "
            "not a shape. Somebody has tied the rope to your belt.",
            people=(
                "Old Isidor - drives the third wagon, lived in the village under the ash",
                "Doctor Fell - shares his water with the sick, which nobody expected",
            ),
            places=("the rope line", "the buried village of Low Tansy", "the ring at night"),
            checks=(
                "Survival 13 each day to hold the road; a failure costs half a day's water",
                "Constitution save 12 in the storm without a mask",
                "Persuasion 13 to stop the quarrel before knives",
            ),
            foes=(Foe("desert", "what hunts by the tremble of wheels"),),
            treasure=("a cellar in Low Tansy: preserves, 25 gp, a barrel of clean snowmelt",),
            secrets=("The smoking chimney is a lone survivor who won't leave her goats",),
            leads=("The survivor saw riders with red scarves go to Pillar Well",),
            ends="the caravan comes in sight of Pillar Well",
        ),
        Part(
            "Pillar Well",
            "Get water from the people who hold the well.",
            "The Ember Folk hold the only well: people of the burned towns who take a toll in "
            "water, children's shoes and names. They're not monsters. Their leader, Sorrel Ansgar, "
            "wants the doctor's chest, and says why: he lit the mountain. Hask's treason comes "
            "out here. The hero can trade, sneak, fight or judge.",
            read="A stone pillar, and round it four hundred pairs of shoes, in rows, all sizes. "
            "A red-scarved woman sits on the well's lid sharpening nothing in particular.",
            people=(
                "Sorrel Ansgar - lost a town; fair, unforgiving",
                "Hask - weeps when he's found out",
                "Doctor Fell - says it is true, more or less",
            ),
            places=("the well", "the rows of shoes", "the Ember camp under hides"),
            checks=(
                "Persuasion 14 for water at a fair price; 11 with an honest answer about the chest",
                "Stealth 14 to the well at night",
                "Insight 12: Sorrel would rather not kill anybody else",
            ),
            foes=(Foe("raiders", "Ember riders, if it comes to that"),),
            treasure=("six barrels of water", "ring of warmth, offered as a pledge"),
            secrets=(
                "The chest holds a living ember of the mountain. Fell means to put it back",
                "While it's out, the mountain is still burning underneath",
            ),
            leads=("The mountain's foot is two days off the road",),
            ends="the caravan has water, or leaves without it",
        ),
        Part(
            "Two Roads",
            "Choose: the caravan's road, or the mountain's.",
            "The ember is waking, and the ash falls thicker. If it isn't returned, the last wells "
            "will boil this year. If the hero leaves the wagons, Berit has six fighters and a bad "
            "stretch ahead. Let the player split the party of travellers, persuade the Ember Folk "
            "to escort the wagons, or take everybody up. No choice is free, and people remember "
            "who was asked.",
            read="The chest has burned a square into the wagon bed. At the fork in the road the "
            "poles go left. The mountain goes on being there, on the right.",
            people=(
                "Berit Oyen - will not beg, does the sum aloud instead",
                "Tilly Marsh - is coming, whatever anybody says",
            ),
            places=("the fork", "the last camp"),
            checks=(
                "Persuasion 14 to bring Sorrel's riders in",
                "Arcana 13: the ember can be cooled for a day with salt and blood",
                "Medicine 12 for Fell's hands",
            ),
            foes=(Foe("fire", "small burning things drawn to the chest"),),
            treasure=("potion of fire resistance", "Berit's spare blade, +1 shortsword"),
            leads=("The old miners' stair, on the north side, isn't on Berit's map",),
            ends="the hero sets out for the mountain, or decides against it",
        ),
        Part(
            "The Mountain's Heart",
            "Carry the ember home.",
            "Up the miners' stair, through galleries of glass, to the lake of fire. The heat costs "
            "strength; every rest is short. At the bottom sits the thing whose heart Fell stole to "
            "warm a winter city: Orran, the Mountain, old as weather and in pain. It can be given "
            "its heart back, fought for it, or talked round. Fell expects to die here and may be "
            "talked out of that as well.",
            read="The stair comes out over a lake that is not water. In the middle of it "
            "something the size of a church is curled round a hole in its own chest.",
            people=(
                "Orran - speaks slowly, in the voice of falling rock; is owed an apology",
                "Doctor Fell - meant well; it is written all over him",
            ),
            places=("the glass galleries", "the miners' cage lift", "the shore of the lake"),
            checks=(
                "Constitution save 13 in the heat, or a level of exhaustion",
                "Persuasion 15 with Orran; easier the more honest the hero is",
                "Athletics 14 to throw the ember true",
            ),
            foes=(
                Foe("fire", "Orran's pain, walking about"),
                Foe("fire", "Orran, if nobody says sorry", name="Orran", boss=True),
            ),
            treasure=("a fist of black glass worth 120 gp", "circlet of blasting, left by miners"),
            secrets=("The winter city still has a second ember",),
            leads=("When the ash stops falling, everybody on the road will see it stop",),
            ends="the ember is home, lost or kept",
        ),
        Part(
            "Clean Rain",
            "Bring the caravan in.",
            "The aftermath. It rains, properly, for the first time in two years, and grown people "
            "stand in it with their mouths open. The wagons reach Fairwater, eight or nine of "
            "them. Berit pays what she owes and writes something in the ledger. The shoes at "
            "Pillar Well start to go home.",
            people=(
                "Berit Oyen - shows the hero what she wrote on the first day",
                "Tilly Marsh - wants a job title",
            ),
            leads=("Traders from the north tell of a third winter without a spring",),
        ),
    ),
)
