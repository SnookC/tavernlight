"""Six moves long a paladin climbed down a well: the steps went on into the darkness, it grew colder, and from above somebody called to be careful.
A way is as long as it's told. On the third move of going, the hero has got there."""

from __future__ import annotations

from collections.abc import Sequence
import re

_GOES_ON = re.compile(
    r"\b(?:descend\w*|ascend\w*|climb\w* (?:down|up)|go (?:on|down|up|deeper|further|farther|in|inside)|press (?:on|ahead)|continue|keep (?:going|walking|climbing|following)|carry on|proceed|head (?:down|up|in|deeper|toward)|"
    r"step (?:forward|inside|down|into|carefully|deeper)|walk (?:on|down|deeper|toward)|move (?:on|forward|deeper|down|toward)|make my way|follow (?:him|her|them|the|it)|next (?:set of )?(?:steps|stairs)|final steps|venture|advance)\b",
    re.I,
)
_DOES_MORE = re.compile(
    r"[\"“][^\"”]{12,}[\"”]|\?|\b(?:search\w*|ask\w*|tell|talk|speak|open|take|attack|fight|cast|look for|examine|inspect|read|give|wait|rest|stop|go (?:back|home)|leave|turn back)\b",
    re.I,
)
ENOUGH = 2  # moves before this one that did nothing but go


def _goes(move: str) -> bool:
    return bool(_GOES_ON.search(move)) and not _DOES_MORE.search(move)


def there_at_last(action: str, turns: Sequence[tuple[str, str]]) -> str:
    """For the storyteller. `turns`: (speaker, text), the oldest first, without the move that is being told."""
    if not _goes(action):
        return ""
    moves = [text for speaker, text in turns if speaker == "Player"][::-1]
    if moves and moves[0].strip() == action.strip():
        moves = moves[1:]
    run = 0
    for move in moves:
        if not _goes(move):
            break
        run += 1
    if run < ENOUGH:
        return ""
    return (
        f"The hero has done nothing but go on for {run + 1} moves. Now they're there: this scene is the end of the way, and says in its first sentence what's there, in plain words. "
        "Somebody or something is in it that the hero can deal with. No more steps, no more dark ahead, and nobody calls after them to be careful."
    )
