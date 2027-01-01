"""Wandering trouble: when the party sets out on a journey, the GM rolls to see if the road is quiet."""

from __future__ import annotations

from datetime import datetime
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game.dice import RandomSource, roll_formula

NOTE_PREFIX = "Encounter check:"
_TRAVEL = re.compile(
    r"\b(?:set (?:off|out)|travel(?:s|led|ling)?|journey|ride|rides|riding|march|"
    r"head (?:out|off|north|south|east|west)|follow (?:the )?(?:road|trail|path|river)|"
    r"take (?:the )?(?:road|trail|path)|cross (?:the )?(?:hills|moor|plains|forest|marsh|river)|"
    r"leave (?:town|the (?:town|city|village)))\b",
    re.IGNORECASE,
)


_FAR = re.compile(
    r"\b(?:road|trail|path|miles?|leagues?|hours?|days?|north|south|east|west|leave (?:town|the (?:town|city|"
    r"village))|out of (?:town|the (?:town|city|village))|wild\w*|forest|woods?|hills?|mountains?|moors?|marsh|"
    r"swamp|caves?|caverns?|quarry|mines?|ruins?|barrow|crypt|coast|island|valley|pastures?|fields?|farm|"
    r"villages?|journey|travel\w*)\b", re.I,
)  # fmt: skip


_TRACKS = re.compile(r"\b(?:foot(?:prints?|steps?)|tracks|cobwebs?|blood|scent|drops)\b", re.I)


def is_travel(action: str, *, in_town: bool = False) -> bool:
    """Whether a move takes the party on the road. Across town, "I set out for the bathhouse" is
    a walk down the street."""
    if in_town and _TRACKS.search(action):
        return False  # a trail of footprints, down in somebody's cellar
    return bool(_TRAVEL.search(action)) and (not in_town or bool(_FAR.search(action)))


def trouble_check(time_of_day: str, dice: RandomSource | None = None) -> tuple[int, bool]:
    roll = roll_formula("1d20", random_source=dice).total
    return roll, roll >= (16 if time_of_day == "night" else 18)


def check_note(roll: int, trouble: bool) -> str:
    if trouble:
        return f"{NOTE_PREFIX} {roll} on a d20. Trouble finds the party on the road."
    return f"{NOTE_PREFIX} {roll} on a d20. The road is quiet."


def walked_since(session: Session, campaign_id: int, when: datetime) -> bool:
    """Whether the party has been on the road since then: every road has its check."""
    return (
        session.exec(
            select(Turn.id).where(
                Turn.campaign_id == campaign_id, Turn.speaker == "System",
                col(Turn.content).startswith(NOTE_PREFIX), Turn.created_at >= when,
            )
        ).first()
        is not None
    )  # fmt: skip


def _trouble_note(session: Session, campaign_id: int) -> tuple[int, str]:
    """The trouble note that the GM still has to act on, and the move that it came with."""
    rows = session.exec(
        select(Turn.id, Turn.speaker, Turn.content)
        .where(Turn.campaign_id == campaign_id)
        .order_by(col(Turn.id).desc())
        .limit(6)
    ).all()
    move = next((content for _id, speaker, content in rows if speaker == "Player"), "")
    for note, speaker, content in rows:
        if speaker == "DM":
            break
        if speaker == "System" and content.startswith(NOTE_PREFIX):
            return (note or 0, move) if "Trouble finds" in content else (0, "")
    return 0, ""


def trouble_pending(session: Session, campaign_id: int) -> bool:
    """A trouble note newer than the GM's last reply means the GM still has to bring it in."""
    return bool(_trouble_note(session, campaign_id)[0])


def whom_they_meet(session: Session, campaign_id: int) -> str:
    """For the GM, while trouble is on its way: who or what it is. '' leaves it to the GM, one time
    in four: a hazard, a stranger, or somebody the story knows already."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.table_rules import avoided_topics
    from dndllm26.game.wilds import on_the_road

    note, move = _trouble_note(session, campaign_id)
    if not note or note % 4 == 0:
        return ""
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    levels = session.exec(
        select(Character.level).where(
            Character.campaign_id == campaign_id, Character.current_hp > 0
        )
    ).all()
    here = (state.current_location, state.scene_summary) if state else ()
    return on_the_road(
        (move, *here), list(levels) or [1], night=current_time(session, campaign_id)[1] == "night",
        seed=f"{campaign_id}:{note}", avoid=avoided_topics(session, campaign_id),
    )  # fmt: skip
