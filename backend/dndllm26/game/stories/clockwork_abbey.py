from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=4,
    title="The Clockwork Abbey",
    tone="curious, puzzle-loving mystery",
    setting="A mountain monastery run on gears and prayer, where the great clock has stopped and "
    "the monks have begun forgetting.",
    kind="puzzle mystery in a mountain abbey",
    level=3,
    blurb="The great clock of Saint Orrery stopped at eleven minutes past four. Since then the "
    "monks have been losing things: keys, words, Tuesdays, each other.",
    parts=(
        Part(
            "Eleven Past Four",
            "Learn why the monks of Saint Orrery are forgetting.",
            "The road ends at a gate that opens by itself and announces the hero under the wrong "
            "name. The abbey is warm, kind and falling apart: notes are pinned to everything "
            "('THIS IS THE DOOR', 'YOU HAVE EATEN'). The abbot greets the hero three times. "
            "Every hour the clock doesn't strike, somebody loses something more. The hero will "
            "too, if they stay the night.",
            read="The gatekeeper is made of brass and has a nice voice. 'Welcome back,' it says. "
            "You have never been here before.",
            people=(
                "Abbot Colm - gentle, forgets faces, remembers every tune",
                "Sister Ottoline - keeper of tools, writes everything on her arms",
                "The Porter - a brass gatekeeper, very proud of its manners",
            ),
            places=("the gatehouse", "the refectory with its notes", "the stopped clock tower"),
            checks=(
                "Investigation 12: the notes are in one hand, dated back eleven days",
                "Arcana 13: the clock doesn't tell time here, it holds it",
                "Wisdom save 12 at midnight; on a failure one small memory goes, the player picks",
            ),
            foes=(Foe("clockwork", "a kitchen machine that has forgotten what hands are"),),
            treasure=("Ottoline's spare spectacles", "healing potion"),
            secrets=("Ottoline counts forty-one beds and forty monks",),
            leads=("The clock lacks a part: the Escapement, a gear of dark glass",),
            ends="the hero knows that the clock's heart is missing",
        ),
        Part(
            "The Forty-First Bed",
            "Find the monk nobody remembers.",
            "A cell with a made bed, a shelf of jars and a name scratched off the door. Brother "
            "Ansel lived here for thirty years, and he is gone from every mind and page. His work "
            "remains: small clockwork birds that each carry one sentence. The birds are loose in "
            "the abbey and shy. Caught and wound, they tell in pieces what he did.",
            read="The bed is made. The candle is new. On the sill a brass wren with a key in its "
            "back tips its head and says, in a man's voice, 'Not that one.'",
            people=(
                "The birds - a wren, a crow, an owl and one more; each has a line of Ansel's",
                "Novice Jory - eight days here, forgets least, sees most",
            ),
            places=("the forty-first cell", "the bell loft", "the herb garden under glass"),
            checks=(
                "Animal Handling 12 or Sleight of Hand 13 to catch a bird",
                "Investigation 13 to put the sentences in order",
                "Perception 13: the scratched name, felt with a fingertip, reads Ansel",
            ),
            foes=(Foe("clockwork", "the abbey's own guardians, unsure who belongs"),),
            treasure=("the brass wren", "a jar labelled 'Tuesday, do not open'"),
            secrets=(
                "The birds in order: 'She was ill. I asked the clock for one more day. It gave me "
                "all of them. I am so sorry. I have gone below to give them back.'",
            ),
            leads=("'Below' is the Underworks, reached through the clock's weight shaft",),
            ends="the hero knows that Ansel took the part and went below",
        ),
        Part(
            "The Underworks",
            "Go down through the clock after Brother Ansel.",
            "Beneath the tower the clock goes on for ever: floors that turn, stairs that come "
            "round every quarter hour, pendulums like barn doors. Everything moves in jerks, "
            "since the heart is gone. The way through is a matter of watching and counting. "
            "Three rooms: the Turning Floor, the Weights, the Hall of Hours, where twelve doors "
            "show twelve times of the same day.",
            read="The stair ends in air. You count. On nine, with a groan, another stair swings "
            "in out of the dark, waits, and starts to leave.",
            people=("The Regulator - a voice in the pipes that insists all is well",),
            places=("the Turning Floor", "the Weights", "the Hall of Hours"),
            checks=(
                "Intelligence (Investigation) 13 finds the pattern: nine, three, nine",
                "Acrobatics 13 past the pendulums; 2d6 on a failure",
                "History 13: behind the fourth door it is still eleven past four, that day",
            ),
            foes=(Foe("clockwork", "the Regulator's hands, tidying up"),),
            treasure=("gloves of thievery, a clockmaker's", "a purse of 45 gp from a lost pilgrim"),
            secrets=("The Regulator is keeping people out because Ansel asked it to",),
            leads=("The fourth door opens on the infirmary, eleven days ago",),
            ends="the hero goes through the fourth door",
        ),
        Part(
            "The Same Tuesday",
            "Reach Ansel inside the day that won't end.",
            "Behind the door is the abbey on the day it stopped, over and over, eleven minutes at "
            "a time. Ansel sits by the bed of his daughter Imre, whom he had before he took his "
            "vows. She dies at eleven past four, unless it never gets there. Each round, the "
            "hero can learn or change one thing. Ansel knows it can't go on; Imre knows better "
            "than he does.",
            read="Sun on a white blanket. A woman of thirty is laughing at something the old man "
            "said. The clock on the wall says four o'clock, and the dust in the light is not "
            "falling.",
            people=(
                "Brother Ansel - seventy, exhausted, ashamed, won't let go of her hand",
                "Imre - thirty-one, funny, has worked out what is happening",
            ),
            places=("the infirmary", "the cloister, where the same leaf falls"),
            checks=(
                "Persuasion 14 with Ansel; 11 once Imre speaks for herself",
                "Medicine 13: nothing here can save her, and one thing would ease her",
                "Sleight of Hand 15 to take the glass gear from his sleeve",
            ),
            foes=(Foe("haunted", "the minutes that were taken, wanting to be over"),),
            treasure=("the Escapement, a gear of dark glass",),
            secrets=(
                "The forgotten things are what the clock burns to keep this day going",
                "Imre wants to see the sun move once more",
            ),
            leads=("The gear must go back at the top of the tower, and the clock will fight it",),
            ends="the hero has the gear, by gift or by theft",
        ),
        Part(
            "Winding the Clock",
            "Set the heart back and start time again.",
            "The abbey is coming to pieces and the Regulator, true to its orders, sends all it "
            "has. Up the tower, across the great wheel, to the empty socket. Once the gear is in, "
            "somebody has to wind it: with it goes Imre's last hour, and Ansel wants to be the "
            "one. When the clock strikes, every monk remembers at once.",
            read="The great wheel fills the tower from wall to wall, and at its centre is a hole "
            "the size of your fist. Behind you, on every landing, brass is standing up.",
            people=(
                "The Regulator - will listen to Ansel, or to the abbot's tune",
                "Abbot Colm - turns up in his nightshirt, humming",
            ),
            places=("the great wheel", "the bell stage", "the outer face, over the drop"),
            checks=(
                "Athletics 14 to hold the wheel, Acrobatics 14 along the hand",
                "Performance 13: the abbot's tune is the winding song",
                "Tinker's tools or Sleight of Hand 14 to seat the gear",
            ),
            foes=(Foe("clockwork", "the Regulator's great body", name="the Regulator", boss=True),),
            treasure=("ring of mind shielding, from the clock's own works", "90 gp in votive gold"),
            secrets=("Wind it one turn short and the abbey keeps five minutes a day for goodbyes",),
            leads=("The bell carries for thirty miles, and a caravan on the ash road hears it",),
            ends="the clock strikes, or is broken for good",
        ),
        Part(
            "Wednesday",
            "Let the abbey remember.",
            "The aftermath. Forty-one places at breakfast. The monks remember everything, not all "
            "of it welcome. Ansel has a confession to make. The Porter now greets the hero by the "
            "right name, at length. The hero gets back what they lost, or decides to do without.",
            people=(
                "Sister Ottoline - scrubbing her arms, offers to mend or improve something",
                "The Porter - 'Do come back,' and means it",
            ),
            leads=("The abbot has a letter from the ash road asking for anybody brave",),
        ),
    ),
)
