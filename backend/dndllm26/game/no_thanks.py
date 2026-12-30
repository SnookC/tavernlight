"""The hero says no, or says goodbye. "Come with me, we need to discuss security" isn't an order when the
player has just said that it isn't their trade."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import GameEvent, Quest, Turn

_NO = re.compile(
    r"\b(?:i|we)(?:'ll| will)? (?:\w+ly |just )?(?:decline|refuse|excuse (?:myself|ourselves)|take (?:my|our) leave|"
    r"say (?:no\b|goodbye|good-?bye|farewell)|(?:wave|bid|wish)\b[^.!?]{0,25}\b(?:goodbye|good-?bye|farewell)|"
    r"turn (?:it|him|her|them|this|that|the \w+(?: \w+)?) down|shake my head|pass on (?:it|that|this))\b|"
    r"\bno,? (?:thanks|thank you|sir|ma'am|madam|sorry)\b|\bnot interested\b|\bi(?:'d| would) rather not\b|"
    r"\b(?:isn't|is not|not|none of) (?:really )?(?:my|our) (?:trade|business|problem|job|concern|affair|line of work|fight)\b|"
    r"\bi(?:'m| am) (?:not going|not coming|not joining|busy|too busy)\b|\bi(?:'ll| will) pass\b|"
    r"\b(?:find|ask|hire) (?:somebody|someone|anyone) else\b|\bmaybe (?:another (?:day|time)|later)\b|"
    r"\bi (?:won't|will not|can't|don't want to) (?:do (?:it|that|this)|go|come|help|join|take (?:it|that|this|the job|your job))\b", re.I,
)  # fmt: skip
# "Isn't it my business?" and "I refuse to give up" turn nobody down.
_YET = re.compile(
    r"\brefuse to (?:give up|die|believe|leave|let)\b|\bif (?:you|he|she|they)\b", re.I
)

NO_LINE = (
    "The hero turns this down, or says goodbye. That is final: they don't come along, don't follow, don't agree "
    "and don't stay. Whoever asked takes it as they are, in one sentence, and doesn't ask again. Then the scene goes "
    "with the hero, to what they do instead."
)


_HOLDS_BACK = re.compile(
    r"\bgive (?:me|us|it)\b[^.!?]{0,30}\bback\b|\b(?:get|want|have|need) (?:my|our|the) (?:\w+ )?(?:gold|money|coins?|\d[\d,]*(?: \w+)?) back\b|"
    r"\b(?:only|just) (?:asked|asking|looking|curious|wondering)\b|\b(?:haven't|have not|didn't|did not|never) (?:said|say|agreed?|decided?)\b|"
    r"\bsleep on it\b|\bthink (?:it over|about it|it through)\b|\bnot (?:yet|just yet)\b|\bno deal\b|\bchanged? my mind\b|\brefund\b|"
    r"\bbefore i (?:decide|pay|buy|sign|say yes|agree)\b", re.I,
)  # fmt: skip


def holds_back(said: str) -> bool:
    """ "I only asked! Give me back my gold, I want to sleep on it": nothing is bought with that."""
    return bool(_HOLDS_BACK.search(said.replace("’", "'")))


def turns_down(said: str) -> bool:
    said = said.replace("’", "'")
    return any(
        _NO.search(sentence) and not _YET.search(sentence) and not sentence.rstrip().endswith("?")
        for sentence in re.split(r"(?<=[.!?])[\"”]?\s+", said)
    )


def lets_it_lie(session: Session, campaign_id: int, active: list[Quest]) -> str:
    """The quest that came up in the last scene, and that the hero wants no part of, is gone again.
    Returns its title. No commit."""
    moves = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action")
        .order_by(col(GameEvent.id).desc())
        .limit(2)
    ).all()
    if len(moves) < 2:
        return ""
    started = session.exec(
        select(GameEvent.payload_json)
        .where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == "quest_started",
            col(GameEvent.id) > (moves[1] or 0),
        )
        .order_by(col(GameEvent.id).desc())
    ).first()  # fmt: skip
    title = str(json.loads(started).get("title", "")) if started else ""
    quest = next((one for one in active if one.title == title), None)
    if quest is None:
        return ""
    session.delete(quest)
    session.add(
        Turn(campaign_id=campaign_id, speaker="System", content=f"You leave it be: {title}.")
    )
    return title
