"""How one gets from one chapter to the next. Every chapter of ours begins with a few lines that were written for it, and a storyteller
who was asked to read them out did so in one case of three. Now there's a move that leads there, and whoever makes it reads them."""

from __future__ import annotations

from collections.abc import Sequence
import re

# (story, chapter) -> the move that leads into it, as an idea for the player.
DOORSTEPS: dict[tuple[int, int], str] = {
    (1, 1): "Go and see the other three Keepers.",
    (1, 2): "Climb up to the rooms over the saddler's.",
    (1, 3): "Climb down into the dry well.",
    (1, 4): "Go on past the barred door.",
    (1, 5): "Go on to the hall of the gate.",
    (2, 1): "Go to the lighthouse and climb up to the lamp.",
    (2, 2): "Go to the Lantern Feast.",
    (2, 3): "Have yourself rowed out to Gull Rock.",
    (2, 4): "Go back up to the lamp room before midnight.",
    (3, 1): "Walk out to the end of the jetty.",
    (3, 2): "Look into the old register at the reed chapel.",
    (3, 3): "Pole out to Sallow Hump.",
    (3, 4): "Go to the pool at moonrise.",
    (4, 1): "Go and look at the forty-first cell.",
    (4, 2): "Go down the weight shaft to the Underworks.",
    (4, 3): "Go through the fourth door.",
    (4, 4): "Climb up to the great wheel.",
    (5, 1): "Take your place on the rope and walk on into the ash.",
    (5, 2): "Go on with the wagons to Pillar Well.",
    (5, 3): "Go on with the wagons as far as the fork.",
    (5, 4): "Go down the old miners' stair, into the mountain.",
    (6, 1): "Go up to the captain's rooms.",
    (6, 2): "Set out for the north, over the ice.",
    (6, 3): "Go past the last standing stone, and in.",
    (6, 4): "Be at Harrock's gate at the full moon.",
    (7, 1): "Go in to the first hall of the temple.",
    (7, 2): "Go on down to the flooded choir.",
    (7, 3): "Go on past the choir, to where the shaft opens.",
    (7, 4): "Take the stair that goes on down below the bell.",
    (8, 1): "Go to the wine house with the scorpion on its sign.",
    (8, 2): "Go to the Night Market, after midnight.",
    (8, 3): "Go to the auction at moonrise.",
    (8, 4): "Go down into the sand cellar.",
    (9, 1): "Walk on, in under the trees.",
    (9, 2): "Step into the Green King's court.",
    (9, 3): "Go down into the root cellar.",
    (9, 4): "Go to the clearing and wait for the sun.",
    (10, 1): "Accept the invitation to dinner.",
    (10, 2): "Go down under the chapel, to the wall.",
    (10, 3): "Go down to the grain wharves tonight.",
    (10, 4): "Be in the cathedral at noon.",
    (11, 1): "Ask the Provost who might still come to help.",
    (11, 2): "Take your place at the gate before dark.",
    (11, 3): "Go and look at the postern gate.",
    (11, 4): "Fall back to the bridge.",
    (12, 1): "Travel on to Sel, where the water stands up.",
    (12, 2): "Travel on to Ur-Tamar, the City of Doors.",
    (12, 3): "Set out over the plain for Kharat.",
    (12, 4): "Go in, to the engine.",
    (13, 1): "Go to the Three Kettles before dawn.",
    (13, 2): "Take the river stairs down under the town.",
    (13, 3): "Go up the Hill and call on Doctor Lisle.",
    (13, 4): "Go down to the deepest cistern.",
    (14, 1): "Take your chair: the first course is coming.",
    (14, 2): "Slip down to the ice cellar.",
    (14, 3): "Be back in your chair for the roast.",
    (14, 4): "Sit down to the seventh course.",
    (15, 1): "Set out with the sledges for the ridges.",
    (15, 2): "Go aboard the ship in the ice.",
    (15, 3): "Take the great stairs down into the ice.",
    (15, 4): "Look up at the one on the dais.",
    (16, 1): "Set out for the Mirror with the party.",
    (16, 2): "Go down the street to the gate.",
    (16, 3): "Step out onto the Queen's Walk.",
    (16, 4): "Go on through the plain door.",
    (17, 1): "Go to the counter and have yourself announced.",
    (17, 2): "Follow the small holes to where they end.",
    (17, 3): "Ask for an audience with the owner.",
    (17, 4): "Go and see where the thunder comes from.",
    (18, 1): "Drive on to Gallows Cross.",
    (18, 2): "Climb inside and have a look at your passengers.",
    (18, 3): "Drive on to the ford.",
    (18, 4): "Drive on to Hanger Hill for fresh horses.",
    (18, 5): "Drive on to Corran before the sun is up.",
    (19, 1): "Go down under the third arch of the bridge.",
    (19, 2): "Go to court for the first day.",
    (19, 3): "Call at the House of Pell.",
    (19, 4): "Go to the old lock-house.",
    (19, 5): "Go to court for the last day.",
    (20, 1): "Get into the coach at the crossroads.",
    (20, 2): "Go in to your new house.",
    (20, 3): "Go in to dinner with the other heirs.",
    (20, 4): "Go and look for the missing page in the library.",
    (20, 5): "Go before the Court of Appeal.",
    (21, 1): "Take a spade to the new grave.",
    (21, 2): "Take the north road after the fiddler.",
    (21, 3): "Go in under Farthing Hill.",
    (21, 4): "Go back to the village, and to the one who threw it.",
    (21, 5): "Go back under the hill before midnight.",
    (26, 1): "Go and have a look at the knights' horses.",
    (26, 2): "Go to the bookmaker's tent.",
    (26, 3): "Go down to the old tannery by the river.",
    (26, 4): "Ride out into the lists for the final.",
    (27, 1): "Go through to the yard, where the others are.",
    (27, 2): "Slip up to the governor's rooms.",
    (27, 3): "Climb down through the trapdoor under the bed.",
    (27, 4): "Go back up: the boat is in, and so is the water.",
    (28, 1): "Put your boot beside the first footprint.",
    (28, 2): "Go down to the camp behind the ridge.",
    (28, 3): "Step through the waterfall.",
    (28, 4): "Be in the camp when the sun is where it was.",
    (29, 1): "Follow the tracks across the field.",
    (29, 2): "Get into the vestry.",
    (29, 3): "Go and see the schoolmaster.",
    (29, 4): "Wait in the lane for what comes.",
    (30, 1): "Take off whatever rattles, and go into the quiet mile.",
    (30, 2): "Put out the candle and go into the city.",
    (30, 3): "Step out onto the bridge.",
    (30, 4): "Go in through the gate that has no lock.",
    (22, 1): "Go and have a look at the enemy's kitchen.",
    (22, 2): "Go to the Goose and Truce and ask for the man who buys hay.",
    (22, 3): "Be at the bridge tomorrow at noon.",
    (22, 4): "Look into the old lime kiln.",
    (23, 1): "Go on down, past the seventh step.",
    (23, 2): "Take the second stair down.",
    (23, 3): "Go on to the undercroft.",
    (23, 4): "Go up to the lowest door.",
    (24, 1): "Go to the Sheaf and put the button on the counter.",
    (24, 2): "Go out to the field tonight and hold out your hand.",
    (24, 3): "Go to the Sheaf tonight and ask to be dealt in.",
    (24, 4): "Keep watch at the farmhouse door until they come.",
    (25, 1): "Go in to supper.",
    (25, 2): "Slip away to the harp room.",
    (25, 3): "Go back to your place at the high table.",
    (25, 4): "Go to the side table, where the treaty lies.",
}

_SPOKEN = re.compile(r"(?<![\w’'])'((?:[^'\n]|(?<=\w)'(?=\w))+)'(?!\w)")
_SMALL = frozenset("the and with over under from near into that this your their his her old new great little last first back street road where which door doors hall house room rooms table night".split())  # fmt: skip


def in_print(text: str) -> str:
    """'Sit,' says the queen: “Sit,” says the queen. That's how the rest of the story speaks, and then it has a voice."""
    return _SPOKEN.sub(r"“\1”", text)


def _words(text: str) -> set[str]:
    return {one.casefold().rstrip("s") for one in re.findall(r"[^\W\d_]{4,}", text)} - _SMALL


def _bare(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold().replace("’", "").replace("'", "")))


def is_the_step(action: str, doorstep: str) -> bool:
    return bool(doorstep) and _bare(action) == _bare(doorstep)


def steps_in(action: str, doorstep: str, places: Sequence[str], title: str) -> bool:
    """Whether a move leads into the chapter: the idea itself, or going to one of its places."""
    from dndllm26.game.traders import moves_on

    if not doorstep:
        return False
    if _bare(doorstep) in _bare(action):
        return True
    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action)
    return moves_on(said) and bool(_words(said) & _words(" ".join([places[0] if places else "", title])))  # fmt: skip
