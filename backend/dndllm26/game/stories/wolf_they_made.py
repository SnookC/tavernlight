from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=29,
    title="The Wolf They Made",
    tone="cold, close and quiet; kind people with a bad secret",
    setting="Hollin, a village in the first snow, with forty chimneys, one inn, and five hunters who have come for the "
    "same fifty pieces of gold.",
    kind="a monster hunt where the tracks lead back to the village",
    level=2,
    blurb="Fifty gold for the head of the beast of Hollin. Its tracks begin in the middle of a field and end at the church "
    "door. Everybody in the village is being very helpful, and nobody has gone out looking for it.",
    parts=(
        Part(
            "Fifty Gold for a Head",
            "Join the hunt for the beast of Hollin.",
            "A peddler dead, a shepherd clawed, and eleven sheep. Greta Winslow, who keeps the inn and is mayor as well, pays "
            "fifty gold for the head, and five hunters have come for it. They share one fire and trust each other not at all. "
            "The villagers bring soup, and blankets, and advice, and every piece of the advice leads away from the village. "
            "Before the fire is low something goes along the wall outside, and lifts the latch, and lets it fall.",
            read="Five hunters sit round one fire, each with his back to a wall. Nobody talks. Then the dog gets up, looks at "
            "the door, and goes and lies down under the farthest bench.",
            people=(
                "Greta Winslow - innkeeper and mayor, fifty; pays fifty gold, and seems to hope that nobody will earn it",
                "Katja Brandvold - hunter, has forty wolves to her name; apologizes to each of them",
                "Lord Peregrine Swann - hunts with one silver arrow and a painter to record it",
            ),
            places=("the taproom of the Sheep's Head", "the yard, with its broken fence", "the field with the eleven sheep"),
            checks=(
                "Perception 13 at the latch: that was a hand, and not a paw",
                "Medicine 12: the peddler died of fright and cold, and the claws came after",
                "Insight 12: Greta counts the villagers in the room, and not the hunters",
            ),
            foes=(Foe("wolves", "real wolves, thin ones, who've come down from the wood because they're running from something"),),
            treasure=("2 gp in advance, and supper", "a wolf trap, oiled"),
            secrets=("The wolves of the wood are afraid of it too",),
            leads=("The peddler lies in the ice house, and nobody has wanted to go and look", "Fresh tracks in the snow, as soon as it's light"),
            ends="the night is over and the hero follows the tracks",
        ),
        Part(
            "Tracks",
            "Follow the tracks.",
            "They're a wolf's tracks, and as big as plates. They begin in the middle of an empty field, as if it had been put "
            "down there. They go twice round each house, and stop under every window where a child sleeps. They go on two legs "
            "for a while. And they end at the door of the church, which is locked. On the way lies one of Lord Swann's men, in "
            "a tree, alive, who'll only say that it had buttons.",
            read="The snow is as clean as a sheet, and the tracks run across it like a sum. You have been following them for "
            "half an hour before you see that the front paws have stopped.",
            people=(
                "Katja Brandvold - walks beside the hero; says that no wolf ever looked into so many windows",
                "Hubert Stile - sexton, seventy; has the key of the vestry, and has lost it, he says, twice",
                "Minna Marl - nine, has watched it from her window and waved",
            ),
            places=("the empty field", "the lane between the houses", "the church door"),
            checks=(
                "Survival 12: it weighs no more than a man",
                "Nature 13: the claws don't wear down, and they're older than the paws",
                "Persuasion 11, or a snowball fight, for Minna",
            ),
            foes=(Foe("wolves", "the hungry ones from the wood, in the lane, at noon, which wolves don't do"),),
            treasure=("a horn button with a thread on it", "a silver arrow, bent"),
            secrets=("Minna ties a bell to her father's foot every night, and in the morning it's on the bedpost",),
            leads=("The button is from a coat, and the coat is from Hollin", "The vestry has a window, and the snow under it is trodden flat"),
            ends="the hero wants to see what's in the church",
        ),
        Part(
            "What Hangs in the Vestry",
            "Find out what hangs in the vestry.",
            "It hangs on a peg, like a coat: the skin of a wolf, as tall as a man, with horn buttons down the front. There's "
            "snow on its feet. Beside it lies a book with three hundred winters in it. When the tax men came over the pass, the "
            "village drew lots, and somebody put on the wolf and frightened them home. It was a good trick, and then it was a "
            "custom. Whoever drew the lot was never asked whether he wanted to. Ten years ago they stopped. The skin didn't.",
            read="There are eleven pegs in the vestry. On ten of them hang surplices, quite still. What hangs on the eleventh "
            "has just stopped moving.",
            people=(
                "Mother Agathe - priest, forty; came here six years ago, found the book, and has written in it since",
                "Hubert Stile - wore it himself, nine winters; still wakes up with his teeth shut",
                "Greta Winslow - comes running, without her coat",
            ),
            places=("the vestry with its eleven pegs", "the bell loft", "the crypt, where there are more pegs"),
            checks=(
                "Sleight of Hand 12 at the vestry window, or Persuasion 13 for Hubert's key",
                "Arcana 13: it isn't cursed. It was asked for something every year, and nobody ever thanked it",
                "Investigation 12: there's a hair in the collar, gray, and ink on the cuff",
            ),
            foes=(Foe("haunted", "the old masks and drums of the custom, in the crypt, when somebody touches the skin"),),
            treasure=("the book of winters", "a drum that wolves are afraid of", "healing potion, in the poor box"),
            secrets=("It chooses the one who wants to least. That's how it learned it",),
            leads=("Ink on the cuff: in Hollin there's one person who writes all day", "The longest night of the year is tomorrow"),
            ends="the hero knows that the beast is a skin, and that somebody is in it",
        ),
        Part(
            "The One Who Sleeps Badly",
            "Find out who wears the wolf.",
            "Edwin Marl, the schoolmaster, is the gentlest man in Hollin. He sleeps in the day, when he can, with a chair "
            "against the door, and doesn't know why. He thinks that he walks in his sleep. His daughter Minna knows better, "
            "and has told nobody, because the last time that somebody was different in this village there was a meeting. The "
            "hunters have found out as well, or nearly: Lord Swann has bought torches for everybody.",
            read="On the blackboard stands a sum, and it's wrong. The schoolmaster has fallen asleep over the register. There's "
            "mud on his slippers, and one button is missing from his coat.",
            people=(
                "Edwin Marl - schoolmaster, forty, a widower; apologizes to spiders",
                "Minna Marl - stands in front of him with a poker",
                "Lord Peregrine Swann - has understood half of it and is very pleased",
            ),
            places=("the schoolhouse", "the room upstairs with the bell on the bedpost", "the green, where they're handing out torches"),
            checks=(
                "Persuasion 12 to tell him in a way that he can bear",
                "Insight 12: he'd rather be locked up than do it again, and says so",
                "Intimidation 13 or Persuasion 14 to send forty people with torches home",
            ),
            foes=(Foe("raiders", "two of the hunters, who want the fifty gold and don't much mind whose head it is"),),
            treasure=("the schoolmaster's silver watch, if he's allowed to give it", "40 gp, if somebody hands him over"),
            secrets=("Once he is gone the skin takes the next one, and the gentlest person in Hollin after him is Minna",),
            leads=("Hubert: it has to be thanked, or burned, or worn by somebody who wants to", "Tonight's the longest night, and the peg in the vestry is empty"),
            ends="it gets dark on the longest night",
        ),
        Part(
            "The Longest Night",
            "See Hollin through the longest night of the year.",
            "It comes for him, and it comes empty. A wolf's skin on its hind legs walks up the lane with nobody in it, and "
            "scratches at every door as it was taught to. It wants Edwin, and then it wants a tax man, and there isn't one any "
            "more. It can be fought, and it's strong. It can be burned, if somebody holds it. Somebody can put it on of their "
            "own free will, and find out how three hundred winters feel. Or somebody can ring the bell, call out the village, "
            "and do what nobody ever did: say thank you, and tell it that the work is done.",
            read="The moon is on the snow, and it's as light as day. Up the lane, upright, without any hurry, comes a coat with "
            "nobody in it, and all its buttons are done up.",
            people=(
                "The Wolf of Hollin - a skin, three hundred winters old; does what it was asked to, and was never told to stop",
                "Edwin Marl - will go out to it, if nobody else does",
                "Mother Agathe - has the book, and a voice that reaches the last house",
            ),
            places=("the lane in the moonlight", "the church steps", "the bonfire on the green"),
            checks=(
                "Religion 13 to read out three hundred names, and mean it",
                "Wisdom save 14 for whoever puts it on",
                "Performance 13 to have the whole of Hollin come outside",
            ),
            foes=(Foe("wolves", "the Wolf of Hollin, when it isn't let in", name="The Wolf of Hollin", boss=True),),
            treasure=("eleven horn buttons", "cloak of protection, cut from what's left, if it's given and not taken"),
            secrets=("The peddler sold the village its first tax map. It thought that it was doing them a kindness",),
            leads=("In the morning there are five hunters, one reward and no head",),
            ends="the sun comes up on the longest night",
        ),
        Part(
            "Eleven Pegs",
            "See what Hollin does without a wolf.",
            "Somebody has to tell the peddler's widow, and the village has to decide who. Edwin Marl sleeps for two days, with a "
            "bell on his foot, and it doesn't ring. Greta pays the fifty gold without a word. Katja Brandvold has gone into the "
            "wood to tell the wolves. And on the eleventh peg hangs a school scarf, so that it doesn't look so empty.",
            people=(
                "Minna Marl - has drawn the whole of it, with the hero much too tall",
                "Greta Winslow - asks whether the hero could look as if they were staying, until spring",
            ),
            leads=("The tax man comes over the pass in March. He's new, he's nervous, and he's got a wolfhound",),
        ),
    ),
)  # fmt: skip
