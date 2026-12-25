"""What people pay for talk: a secret, a piece of news, a warning. The GM is a generous soul and would
count out five thousand gold for the news that a goat knocked over a fruit stall."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence

from sqlmodel import Session, col, select

from dndllm26.db.models import GameEvent
from dndllm26.game.coins import _coin
from dndllm26.game.inventory import COIN_VALUES
from dndllm26.game.types import CampaignContext

GOLD = COIN_VALUES["gp"]
PAID_FOR_TALK = "paid_for_talk"
# From this level: the most anybody pays for news in one day, in gold pieces. Whom the hero knows, and
# what they hear, is worth more later on.
WORTH = ((17, 500), (11, 250), (5, 100), (1, 25))

_NEWS = (
    r"(?:secrets?(?! (?:door|passage|room|tunnel|chamber|compartment|stair\w*|panel|entrance|way|exit|drawer|hatch))|news|gossip|rumou?rs?|information|intelligence|tip(?:-off)?|warning|whispers?|"
    r"knowledge|something (?:i|we)(?:'ve| have)? (?:know|heard|saw|seen))"
)
_SELLS_NEWS = re.compile(
    rf"\b(?:trade|sell\w*|tell|share|offer|give|have|has|buy|pay|worth|reveal|whisper|bring|swap|for)\b[^.!?]{{0,45}}"
    rf"\b{_NEWS}\b|\b(?:my|another|one more|this|that|the first|a second|here(?:'s| is) a) (?:\w+ )?{_NEWS}\b", re.I,
)  # fmt: skip
_FOR_NEWS = re.compile(
    rf"\bfor (?:your |the |this |that |such |a |an )?(?:\w+ ){{0,2}}{_NEWS}\b|"
    rf"\b{_NEWS}\b[^.!?]{{0,60}}\b(?:reward|pay|worth|compensat\w+)\w*\b|"
    r"\b(?:reward|pay|compensate) you\b[^.!?]{0,40}\bfor (?:\w+ly )?(?:telling|sharing|uncovering|revealing|bringing this|"
    r"reporting|warning|letting (?:me|us) know|your (?:honesty|candou?r|insight|advice|help with this knowledge))\b", re.I,
)  # fmt: skip
# Money that comes from something else, whatever was talked about on the side.
_NOT_TALK = re.compile(
    r"\b(?:treasures?|chests?|hoard|loot|winnings?|prize|jackpot|bet|wager|stakes?|dice|cards|debt|loan|borrow\w*|"
    r"inheritance|refund\w*|give (?:me|us) back|ransom|bounty|blackmail|or i(?:'ll| will) tell|quiet about|"
    r"silence|deposit|shares?|dividends?|takings|wages?|salary|rent|earnings|profits?|sing\w*|song|perform\w*|"
    r"play(?:s|ed|ing)? (?:a |my |the ))\b", re.I,
)  # fmt: skip


def most_for_talk(level: int) -> int:
    return next(most for at, most in WORTH if max(1, level) >= at)


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def left_today(session: Session, campaign_id: int, level: int) -> int:
    """What the town still pays for news today, in gold pieces."""
    rows = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == PAID_FOR_TALK)
        .order_by(col(GameEvent.id).desc())
        .limit(20)
    ).all()
    today = _day(session, campaign_id)
    paid = sum(one["gp"] for one in map(json.loads, rows) if one["day"] == today)
    return max(0, most_for_talk(level) - paid)


def selling_news(said: str) -> bool:
    return bool(_SELLS_NEWS.search(said.replace("’", "'")))


def talk_line(action: str, context: CampaignContext) -> str:
    """For the GM, before anybody opens a purse for a secret."""
    if not selling_news(action):
        return ""
    left = context.world.talk_worth
    if left <= 0:
        return "Nobody pays for any more news today: they listen, and say thank you or something of their own."
    return (
        f"News is worth something only when it's new, true and useful to whoever hears it, and then {left} gp at "
        "the very most. Gossip and small matters get a smile, a drink or a piece of news in return, and no coins."
    )


def worth_of_talk(
    session: Session, campaign_id: int, gained: Sequence[str], told: str, said: str, level: int
) -> tuple[list[str], str]:
    """The finds, with what somebody paid for a secret brought down to what a secret is worth, and the
    line that tells the player. No commit."""
    from dndllm26.game.campaigns import add_event

    said, told = said.replace("’", "'"), told.replace("’", "'")
    coins = [item for item in gained if (coin := _coin(item)) and coin[1]]
    if not coins or _NOT_TALK.search(f"{said} {told}"):
        return list(gained), ""
    if not (_FOR_NEWS.search(told) or selling_news(said)):
        return list(gained), ""
    paid = sum(int(coin[1] or 0) * COIN_VALUES[coin[0]] for item in coins if (coin := _coin(item)))
    left = left_today(session, campaign_id, level)
    fair = min(paid, left * GOLD)
    if fair >= GOLD:
        add_event(
            session, campaign_id, PAID_FOR_TALK,
            {"day": _day(session, campaign_id), "gp": fair // GOLD},
        )  # fmt: skip
    if fair == paid:
        return list(gained), ""
    kept = [item for item in gained if item not in coins]
    if fair < GOLD:
        return kept, "The purse goes away again: nobody pays for more news today."
    return [*kept, f"{fair // GOLD} gp"], (
        f"You count the coins: {fair // GOLD:,} gp. That's as much as anybody pays for news."
    )
