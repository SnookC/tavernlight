"""Revivify: bring back a hero who has only just died, for a 3rd-level slot and 300 gp of diamond.

"Just died" means no move has been made since the death: once the story moves on, the chance is gone.
"""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Character, FallenHero, GameEvent, Turn
from dndllm26.game.catalog import normalise_resources, slot_for
from dndllm26.game.inventory import COIN_VALUES, apply_inventory_changes, parse_entry

REVIVERS = {"Cleric": 5, "Paladin": 9}
PRICE_GP = 300


def _wealth_cp(character: Character) -> int:
    total = 0
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(entry)
        if parsed and parsed[0] in COIN_VALUES:
            total += parsed[1] * COIN_VALUES[parsed[0]]
    return total


def _diamond(character: Character) -> str | None:
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(entry)
        if parsed and "diamond" in parsed[0]:
            return parsed[0]
    return None


def _payer(party: list[Character]) -> tuple[Character, str] | None:
    """Whoever can pay: a diamond first, otherwise 300 gp from one purse."""
    for member in party:
        if _diamond(member):
            return member, "a diamond"
    for member in party:
        if _wealth_cp(member) >= PRICE_GP * COIN_VALUES["gp"]:
            return member, f"{PRICE_GP} gp of diamond dust"
    return None


def _fresh(session: Session, campaign_id: int) -> list[FallenHero]:
    """Heroes who died after the last move the player made."""
    last_move = session.exec(
        select(Turn.created_at)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "Player")
        .order_by(Turn.created_at.desc())
    ).first()
    fallen = session.exec(
        select(FallenHero).where(FallenHero.campaign_id == campaign_id).order_by(FallenHero.id)
    ).all()
    return [dead for dead in fallen if last_move is None or dead.died_at > last_move]


def _casters(party: list[Character]) -> list[Character]:
    able = []
    for member in party:
        need = REVIVERS.get(member.character_class)
        if need is None or member.level < need or member.current_hp <= 0:
            continue
        resources = normalise_resources(
            member.character_class, member.level, json.loads(member.resources_json or "{}")
        )
        if slot_for(resources.get("spell_slots", {}), "3"):
            able.append(member)
    return able


def revivify_options(session: Session, campaign_id: int) -> list[dict]:
    from dndllm26.game.combat import active_encounter

    if active_encounter(session, campaign_id):
        return []
    party = list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())
    casters = _casters(party)
    payer = _payer(party)
    if not casters or payer is None:
        return []
    return [
        {
            "fallen_id": dead.id,
            "name": dead.name,
            "caster_id": casters[0].id,
            "caster": casters[0].name,
            "cost": f"a 3rd-level slot and {payer[1]}",
        }
        for dead in _fresh(session, campaign_id)
    ]


def revivify(session: Session, campaign_id: int, fallen_id: int, caster_id: int) -> str:
    from dndllm26.game.progression import _require_idle

    from dndllm26.game.combat import active_encounter

    if active_encounter(session, campaign_id):
        raise ConflictError("Revivify can be cast once the fight is over.")
    _require_idle(session, campaign_id)
    dead = session.get(FallenHero, fallen_id)
    if dead is None or dead.campaign_id != campaign_id:
        raise NotFoundError("That hero is not among this campaign's fallen.")
    if dead not in _fresh(session, campaign_id):
        raise ConflictError("Too much time has passed: Revivify only works right after a death.")
    party = list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())
    caster = next((member for member in _casters(party) if member.id == caster_id), None)
    if caster is None:
        raise ConflictError("That hero can't cast Revivify right now.")
    payer = _payer(party)
    if payer is None:
        raise ConflictError("Revivify needs a diamond or 300 gp, and nobody has enough.")
    resources = normalise_resources(
        caster.character_class, caster.level, json.loads(caster.resources_json or "{}")
    )
    slot = slot_for(resources["spell_slots"], "3")
    resources["spell_slots"][str(slot)] -= 1
    caster.resources_json = json.dumps(resources)
    member, paid = payer
    cost = _diamond(member) if paid == "a diamond" else f"{PRICE_GP} gp"
    member.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(member.inventory_json or "[]"), [], [str(cost)])
    )
    sheet = json.loads(dead.sheet_json or "{}")
    has_hero = any(member.role == "protagonist" for member in party)
    role = "companion" if dead.role == "protagonist" and has_hero else dead.role
    back = Character(
        campaign_id=campaign_id,
        name=dead.name,
        ancestry=dead.ancestry,
        character_class=dead.character_class,
        role=role,
        level=dead.level,
        backstory=dead.backstory,
        **{
            field: sheet[field]
            for field in (
                "strength",
                "dexterity",
                "constitution",
                "intelligence",
                "wisdom",
                "charisma",
                "max_hp",
                "armor_class",
                "speed",
            )
            if field in sheet
        },
        current_hp=1,
        inventory_json=json.dumps(sheet.get("inventory") or []),
        skills_json=json.dumps(sheet.get("skills") or []),
        saves_json=json.dumps(sheet.get("saves") or []),
        spells_json=json.dumps(sheet.get("spells") or []),
        resources_json=json.dumps(sheet.get("resources") or {}),
        conditions_json="[]",
    )
    session.add_all([caster, member, back])
    session.delete(dead)
    message = (
        f"{caster.name} presses {paid} to {dead.name}'s heart and calls them back: "
        f"{dead.name} returns to life with 1 HP (Revivify)."
    )
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=message))
    session.add(GameEvent(campaign_id=campaign_id, event_type="revived", payload_json="{}"))
    from dndllm26.game.deeds import award_deeds

    award_deeds(session, campaign_id)
    session.commit()
    return message
