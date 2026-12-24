from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=3,
    title="Mire of Whispers",
    tone="eerie, slow-burning horror",
    setting="A fen village on stilts where the dead are sunk in the bog, and lately they have "
    "started knocking from below.",
    kind="folk horror in the fens",
    level=2,
    blurb="In Hallow Fen they sink their dead with a stone at the feet. For nine nights now "
    "something has been knocking on the floorboards from underneath, politely, at supper time.",
    parts=(
        Part(
            "Supper in Hallow Fen",
            "Find out what knocks under the houses.",
            "The village stands on stilts over black water. Nobody mentions the knocking until it "
            "comes: three taps under the table, a wait, three more. Folk answer by dropping bread "
            "through a hatch. Tonight one family is out of bread. Something comes up through the "
            "hatch, wet and patient, wearing a grandfather's Sunday coat.",
            read="Everybody at the table has stopped chewing. Tap, tap, tap, says the floor, "
            "exactly under your chair.",
            people=(
                "Nessa Crowle - reeve, keeps the hatch-bread tally, hasn't slept in days",
                "Old Bettany - lays out the dead, knows she did nothing different",
                "Wil Harrow - ten; his grandfather is the one in the coat",
            ),
            places=("the long house", "the hatches", "the plank walks between houses"),
            checks=(
                "Insight 12: they're ashamed, not only afraid",
                "Religion 12: the dead aren't hungry, they are asking",
                "Dexterity save 12 on a plank walk that gives way",
            ),
            foes=(Foe("drowned", "a sunk grandfather and what came up behind him"),),
            treasure=("healing potion from Bettany's shelf",),
            secrets=(
                "Each one that comes up is missing the stone from its feet",
                "The stones have been taken in the order they were laid",
            ),
            leads=("Bettany will take the hero to the Sinking Place at first light",),
            ends="the hero learns that the burial stones are missing",
        ),
        Part(
            "The Sinking Place",
            "Learn who is taking the stones from the dead.",
            "A jetty at the end of the longest walk, a bell, a punt, and black water as still as a "
            "floor. Someone has been diving here at night: there is a rope, a cork float and a "
            "print of a webbed glove. Faces look up from a hand's breadth down. If the bell is "
            "rung they all turn towards it.",
            read="The jetty ends in the middle of nothing. Below its last board, just under the "
            "surface, somebody's grandmother is looking at you.",
            people=("Old Bettany - rings the bell, says the names, won't look down",),
            places=("the jetty", "the bell", "a cork float further out"),
            checks=(
                "Survival 13 to follow a punt's track through the reeds",
                "Athletics 13 to dive; Constitution save 12 against the cold",
                "Perception 12: whispering, always the same word, 'Alder'",
            ),
            foes=(Foe("swamp", "something that hunts by the float"),),
            treasure=("a stone with a name cut in it", "a ring worth 10 gp from the mud"),
            secrets=(
                "Alder was a girl sunk alive forty years ago to end a fever, and no stone had her "
                "name",
            ),
            leads=("The punt's track goes to the island nobody visits, Sallow Hump",),
            ends="the hero follows the track towards Sallow Hump",
        ),
        Part(
            "The Fever Year",
            "Learn who Alder was.",
            "The village has a story it tells and one it doesn't. The chapel register has a page "
            "cut out. Three old people are left who were there: Bettany, Nessa's father, and the "
            "miller, who has locked himself in. One of them voted against. The hero can press, "
            "comfort or trick it out of them, while more knocking starts each night.",
            read="In the register, between two christenings, a page has been cut out so neatly "
            "that you only see it with your thumb.",
            people=(
                "Aldous Crowle - Nessa's father, wanders in his mind, calls the hero 'Alder'",
                "Joss Mire - miller, one of the six who carried her, barricaded in",
                "Old Bettany - was seventeen, was Alder's friend, said nothing",
            ),
            places=("the reed chapel", "the mill on its island", "Aldous's bedside"),
            checks=(
                "Persuasion 13 with Bettany; she wants to be asked",
                "Investigation 13 finds the cut page pressed in the hymn board",
                "Intimidation 14 opens the mill, but Joss runs",
            ),
            foes=(Foe("drowned", "the ones who come for Joss after dark"),),
            treasure=("the missing page", "a child's bone whistle"),
            secrets=(
                "Alder had a twin, Rowan, sent away the same week",
                "Rowan came back this spring under the name of Sedge, the eel-seller",
            ),
            leads=(
                "The eel-seller sleeps out on Sallow Hump, and is the only one never knocked for",
            ),
            ends="the hero connects Alder with the eel-seller on Sallow Hump",
        ),
        Part(
            "Sallow Hump",
            "Find the eel-seller.",
            "An island of willows, with a hut in the middle and sixty burial stones laid round it "
            "in a spiral. Rowan, past fifty and calm, isn't hiding. She meant to find her sister "
            "among them and take her home. Something found Rowan instead: the thing at the bottom "
            "that the fever was sent by, which has been speaking in Alder's voice.",
            read="The stones run round the hut in a curl, each with a name, each swept clean. A "
            "woman is gutting eels on the step. 'You've been a while,' she says.",
            people=("Rowan, called Sedge - patient, wronged, half in thrall to the voice",),
            places=("the spiral of stones", "the hut", "a pool with no bottom behind it"),
            checks=(
                "Insight 13: twice she answers somebody who isn't there",
                "Arcana 13: the spiral isn't a search, it's a door",
                "Persuasion 14 gets her to say what the voice wants tonight",
            ),
            foes=(Foe("fey", "the willows and what lives in them"),),
            treasure=("wand of secrets, used to find stones", "smoked eels, very good"),
            secrets=(
                "The last stone, for the middle, has no name on it. It is meant for Alder",
                "Laid there, it lets the thing up instead",
            ),
            leads=("At moonrise every knocker walks to the pool",),
            ends="moonrise comes, or the hero goes to the pool",
        ),
        Part(
            "The Pool with No Bottom",
            "Lay the drowned to rest, and what drives them.",
            "The dead of Hallow Fen stand round the water in their good clothes. The Fever Mother "
            "rises among them, using Alder's voice and then many others. She can be fought, and "
            "she can be starved: every sunk person who is named aloud goes still and leaves her "
            "weaker. Alder herself is here, small and very tired. Somebody ought to give her a "
            "stone with her name, or take her home.",
            read="Sixty people stand in the reeds with water running out of their cuffs. The pool "
            "breathes out. 'Hungry,' it says, in a little girl's voice.",
            people=(
                "Alder - eleven for forty years; wants to know if it worked, if the fever stopped",
                "Rowan - will do something foolish and brave",
            ),
            places=("the pool", "the ring of reeds", "Rowan's punt"),
            checks=(
                "Religion 12 or Performance 12 to call the names; each success weakens her",
                "Wisdom save 13 against a loved one's voice",
                "Athletics 13 to pull somebody back from the edge",
            ),
            foes=(
                Foe(
                    "swamp",
                    "a heap of rot and roots with many voices",
                    name="the Fever Mother",
                    boss=True,
                ),
                Foe("drowned", "those nobody has named yet"),
            ),
            treasure=(
                "brooch of shielding, pinned on Alder's coat by her sister",
                "70 gp in sunken offerings",
            ),
            secrets=("The fever stopped the day before she was sunk. Bettany has always known",),
            leads=("The village will have to be told, or lied to again",),
            ends="the Fever Mother is gone or bound, and Alder is at rest",
        ),
        Part(
            "Stones with Names",
            "See what Hallow Fen does with the truth.",
            "The aftermath. Quiet suppers. The village must decide whether Alder's page goes back "
            "in the register, and what Joss and Bettany owe. Rowan needs a place to stay, or a "
            "reason not to. The hatches are nailed shut, or left open with bread, out of manners.",
            people=("Nessa Crowle - asks the hero to cut the first letter of the new stone",),
            leads=("A monk passing through can't remember the name of his own abbey",),
        ),
    ),
)
