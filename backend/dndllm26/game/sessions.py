"""Call it a night: tally tonight's session, mark where it ended, and let the recap be written."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlmodel import Session, select

from dndllm26.db.models import Campaign, Encounter, GameEvent, Turn, now_utc
from dndllm26.game.campaigns import add_event
from dndllm26.game.deeds import DEEDS
from dndllm26.game.inventory import COIN_ORDER, COIN_VALUES, parse_entry

END = "session_end"
_DEED_TITLES = {deed.id: deed.title for deed in DEEDS}


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def last_end(session: Session, campaign_id: int) -> GameEvent | None:
    return session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == END)
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()


def _start(session: Session, campaign_id: int) -> tuple[datetime | None, int]:
    """When tonight began, and the last event id before it."""
    from dndllm26.game.recap import last_session

    end = last_end(session, campaign_id)
    if end is not None:
        return _aware(end.created_at), end.id or 0
    turns = session.exec(
        select(Turn)
        .where(Turn.campaign_id == campaign_id)
        .order_by(Turn.id.desc())  # type: ignore[union-attr]
        .limit(400)
    ).all()
    block = last_session(list(reversed(turns)))
    return (_aware(block[0].created_at) if block else None), 0


def night_tally(session: Session, campaign_id: int) -> dict[str, object]:
    start, after_event = _start(session, campaign_id)

    def since(moment: datetime) -> bool:
        return start is None or _aware(moment) >= start

    turns = [
        turn
        for turn in session.exec(select(Turn).where(Turn.campaign_id == campaign_id)).all()
        if since(turn.created_at)
    ]
    fights = [
        fight
        for fight in session.exec(select(Encounter).where(Encounter.campaign_id == campaign_id))
        if since(fight.created_at) and fight.status != "active"
    ]
    events = [
        event
        for event in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.id > after_event)  # type: ignore[operator]
            .order_by(GameEvent.id)  # type: ignore[arg-type]
        )
        if since(event.created_at)
    ]

    def payloads(kind: str) -> list[dict]:
        return [
            json.loads(event.payload_json or "{}") for event in events if event.event_type == kind
        ]

    return {
        "moves": sum(turn.speaker == "Player" for turn in turns),
        "fights_won": sum(fight.status == "victory" for fight in fights),
        "fights_other": sum(fight.status != "victory" for fight in fights),
        "loot": _loot([str(item) for p in payloads("loot_found") for item in p.get("items", [])]),
        "quests_done": [
            str(p.get("title", "")) for p in payloads("quest_completed") if p.get("title")
        ],
        "quests_new": [
            str(p.get("title", "")) for p in payloads("quest_started") if p.get("title")
        ],
        "deeds": [
            _DEED_TITLES.get(str(p.get("deed")), str(p.get("deed")))
            for p in payloads("deed_earned")
        ],
        "levels": [
            turn.content
            for turn in turns
            if turn.speaker == "System" and " reaches level " in turn.content
        ],
    }


def _loot(items: list[str]) -> list[str]:
    """Coins added up by kind (largest first), then everything else as found."""
    coins: dict[str, int] = {}
    other: list[str] = []
    for item in items:
        parsed = parse_entry(item)
        if parsed and parsed[0] in COIN_VALUES:
            coins[parsed[0]] = coins.get(parsed[0], 0) + parsed[1]
        else:
            other.append(item)
    totals = [f"{coins[kind]} {kind}" for kind in COIN_ORDER if coins.get(kind)]
    return (totals + other)[:30]


def end_session(session: Session, campaign_id: int) -> dict[str, object]:
    tally = night_tally(session, campaign_id)
    add_event(session, campaign_id, END, tally)
    campaign = session.get(Campaign, campaign_id)
    if campaign is not None:
        campaign.updated_at = now_utc()  # so the vault picks up tonight's tally
        session.add(campaign)
    session.commit()
    return tally
