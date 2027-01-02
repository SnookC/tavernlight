"""“I attack the shadow!” said a cleric, meaning whatever had growled between the crates of a cellar full of rats, and a Shadow came,
undead, and killed her. And a monk who had just been told that the ghost of the playhouse is a man on a rope fought a real one.
Who it is that one strikes at in the dark is what the story says it is."""

from __future__ import annotations

from collections.abc import Sequence
import json
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, GameEvent, Turn

_GHOSTLY = frozenset({"shadow", "specter", "ghost", "wraith", "poltergeist"})
_VAGUE = re.compile(
    r"^(?:the |a |an )?(?:\w+ )?(?:shadows?|shapes?|forms?|figures?|things?|creatures?|beasts?|something|eyes|darkness|silhouettes?|growls?)(?: \d+)?$",
    re.I,
)
_GHOST = r"(?:ghost|spirit|phantom|spect(?:er|re)|apparition|shade|haunting)"
_ONLY_A_MAN = re.compile(
    rf"\b{_GHOST}\b[^.!?]{{0,20}}\b(?:isn['’]t|is not|wasn['’]t|was not|is no|was no) (?:a |an |any |really a |even a )?(?:real |true )?{_GHOST}\b|"
    rf"\b{_GHOST} (?:is|was|turns out to be) (?:only |just |really |nothing but |nothing more than |no more than |in truth )?(?:a|an|somebody|someone|one of the|the) (?:[\w-]+ ){{0,2}}?"
    r"(?:man|woman|stagehand|actor|actress|person|boy|girl|thief|smuggler|servant|trick|fake|fraud|costume|sheet|trickster|impostor)\b|"
    rf"\b(?:man|woman|somebody|someone|actor|actress|stagehand|thief) (?:dressed|disguised|posing|masquerading|pretending to be)(?: up)?(?: as)? (?:a|the) {_GHOST}\b",
    re.I,
)
_UNDEAD = re.compile(
    r"\b(?:undead|incorporeal|formless|bodiless|living shadows?|drain\w*|passes (?:straight |right )?through|no (?:body|face|feet)|unnatural(?:ly)?|from the grave|soul|necromanc\w*|crypt|tomb|grave\w*)\b",
    re.I,
)
_ANIMAL = re.compile(
    r"\b(?:growl\w*|snarl\w*|teeth|fangs|paws?|fur|furry|tail|scurr\w*|squeak\w*|howl\w*|hackles|on all fours|sniff\w*)\b",
    re.I,
)
_PERSON = re.compile(
    r"\b(?:hood\w*|cloak\w*|boots?|footsteps|blade|dagger|sword|knife|whisper\w*|voice|man|woman|breath\w*|mask\w*)\b",
    re.I,
)


def _level(session: Session, campaign_id: int) -> int:
    return max(
        session.exec(select(Character.level).where(Character.campaign_id == campaign_id)).all()
        or [1]
    )


def _told(session: Session, campaign_id: int, scenes: int) -> str:
    return "\n".join(
        session.exec(
            select(Turn.content)
            .where(Turn.campaign_id == campaign_id, col(Turn.speaker).in_(("DM", "Player")))
            .order_by(col(Turn.id).desc())
            .limit(scenes)
        ).all()
    )


def _known_from_a_job(session: Session, campaign_id: int) -> str:
    from dndllm26.game.jobs import TAKEN, open_jobs

    now = {one["title"] for one in open_jobs(session, campaign_id)}
    rows = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == TAKEN
        )
    ).all()
    jobs = [json.loads(one) for one in rows]
    return " ".join(str(one.get("twist") or "") for one in jobs if one.get("title") in now)


def who_it_is(
    session: Session, campaign_id: int, keys: Sequence[str], names: Sequence[str]
) -> tuple[Sequence[str], Sequence[str]]:
    from dndllm26.game.what_waits import foes_here, mustered

    if len(set(keys)) != 1:
        return keys, names
    vague = bool(names) and all(_VAGUE.match(one.strip()) for one in names)
    if vague:  # what the place is dangerous for is what moves there in the dark
        waiting = mustered(foes_here(session, campaign_id)[0])
        if waiting[0]:
            return [waiting[0]] * waiting[1], ()
    if keys[0] not in _GHOSTLY:
        return keys, names
    level = _level(session, campaign_id)
    people = "bandit" if level < 3 else "thug" if level < 6 else "veteran"
    if _ONLY_A_MAN.search(
        f"{_told(session, campaign_id, 8)}\n{_known_from_a_job(session, campaign_id)}"
    ):
        return [people], ["False Ghost"]
    if keys[0] != "shadow" or not vague:
        return keys, names
    told = _told(session, campaign_id, 2)
    if _UNDEAD.search(told):
        return keys, names
    if _ANIMAL.search(told):
        return ["wolf"], ["Wolf"]
    if _PERSON.search(told):
        return [people], ["Hooded Figure"]
    return keys, names
