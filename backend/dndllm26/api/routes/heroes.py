from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from dndllm26.api.deps import get_session
from dndllm26.api.schemas import HeroCreate, HeroOut
from dndllm26.core.errors import NotFoundError
from dndllm26.db.models import Hero, now_utc
from dndllm26.game.campaigns import seed_default_heroes
from dndllm26.game.backgrounds import (
    BACKGROUNDS,
    OWN,
    OWN_PAST,
    apply_background,
    background_of,
    raises_for,
)
from dndllm26.game.folk import chosen_lineage, set_lineage
from dndllm26.game.catalog import ABILITIES, build_hero_sheet
from dndllm26.game.spoken import KEY as SPOKEN_OF, spoken_of
from dndllm26.game.veterans import veteran_of

backgrounds_router = APIRouter(tags=["heroes"])
router = APIRouter(prefix="/heroes", tags=["heroes"])


@router.get("", response_model=list[HeroOut])
def list_heroes(session: Session = Depends(get_session)) -> list[Hero]:
    seed_default_heroes(session)
    return list(session.exec(select(Hero).order_by(Hero.updated_at.desc())).all())


@router.post("", response_model=HeroOut, status_code=201)
def create_hero(payload: HeroCreate, session: Session = Depends(get_session)) -> Hero:
    supplied = {ability: getattr(payload, ability) for ability in ABILITIES}
    custom = None if any(value is None for value in supplied.values()) else supplied
    own = payload.own_background.model_dump() if payload.own_background else None
    background = payload.background if payload.background != OWN or own else None
    raises = raises_for(
        background, payload.character_class,
        two=payload.raise_two, one=payload.raise_one, even=payload.raise_even, own=own,
    )  # fmt: skip
    sheet = apply_background(
        build_hero_sheet(payload.ancestry, payload.character_class, custom, raises=raises),
        background,
        own,
    )
    set_lineage(sheet["resources"], payload.ancestry, payload.lineage)
    if payload.spoken_of:
        sheet["resources"][SPOKEN_OF] = payload.spoken_of
    hero = Hero(
        name=payload.name,
        ancestry=payload.ancestry,
        character_class=payload.character_class,
        backstory=payload.backstory,
        inventory_json=json.dumps(payload.inventory or sheet["inventory"], ensure_ascii=False),
        **{ability: sheet[ability] for ability in ABILITIES},
        level=sheet["level"],
        max_hp=sheet["max_hp"],
        armor_class=sheet["armor_class"],
        speed=sheet["speed"],
        skills_json=json.dumps(sheet["skills"]),
        saves_json=json.dumps(sheet["saves"]),
        spells_json=json.dumps(sheet["spells"]),
        resources_json=json.dumps(sheet["resources"]),
    )
    session.add(hero)
    session.commit()
    session.refresh(hero)
    return hero


@router.patch("/{hero_id}", response_model=HeroOut)
def update_hero(
    hero_id: int,
    payload: HeroCreate,
    session: Session = Depends(get_session),
) -> Hero:
    hero = session.get(Hero, hero_id)
    if not hero:
        raise NotFoundError("Hero not found.")
    # Leave out what wasn't sent (an edit that sends no scores keeps the hero's own).
    updates = {key: value for key, value in payload.model_dump().items() if value is not None}
    if veteran_of(
        hero.resources_json
    ):  # what they've lived through isn't edited, only how it's told
        updates = {
            key: updates[key] for key in ("name", "backstory", "spoken_of") if key in updates
        }
    background = updates.pop("background", None) or background_of(hero.resources_json)
    own = updates.pop("own_background", None) or json.loads(hero.resources_json or "{}").get(
        OWN_PAST
    )
    lineage = updates.pop("lineage", None) or chosen_lineage(hero.ancestry, hero.resources_json)
    spoken = updates.pop("spoken_of", None) or spoken_of(hero.resources_json)
    for once in ("raise_two", "raise_one", "raise_even"):  # settled when the hero was made
        updates.pop(once, None)
    rebuild = (
        "ancestry" in updates
        or "character_class" in updates
        or any(ability in updates for ability in ABILITIES)
    )
    for key, value in updates.items():
        if key == "inventory":
            hero.inventory_json = json.dumps(value, ensure_ascii=False)
        else:
            setattr(hero, key, value)
    if rebuild:
        rules_changed = "ancestry" in updates or "character_class" in updates
        ability_changed = any(ability in updates for ability in ABILITIES)
        scores = (
            {ability: int(getattr(hero, ability)) for ability in ABILITIES}
            if ability_changed or not rules_changed
            else None
        )
        sheet = apply_background(
            build_hero_sheet(
                hero.ancestry,
                hero.character_class,
                scores,
                raises=raises_for(background, hero.character_class, own=own)
                if scores is None
                else {},
            ),
            background,
            own,
        )
        set_lineage(sheet["resources"], hero.ancestry, lineage)
        if rules_changed and not ability_changed:
            for ability in ABILITIES:
                setattr(hero, ability, sheet[ability])
        hero.max_hp = sheet["max_hp"]
        hero.armor_class = sheet["armor_class"]
        hero.speed = sheet["speed"]
        hero.skills_json = json.dumps(sheet["skills"])
        hero.saves_json = json.dumps(sheet["saves"])
        hero.spells_json = json.dumps(sheet["spells"])
        hero.resources_json = json.dumps(sheet["resources"])
    if spoken:
        hero.resources_json = json.dumps(
            {**json.loads(hero.resources_json or "{}"), SPOKEN_OF: spoken}
        )
    hero.updated_at = now_utc()
    session.add(hero)
    session.commit()
    session.refresh(hero)
    return hero


@router.delete("/{hero_id}")
def delete_hero(hero_id: int, session: Session = Depends(get_session)) -> dict[str, object]:
    hero = session.get(Hero, hero_id)
    if not hero:
        raise NotFoundError("Hero not found.")
    session.delete(hero)
    session.commit()
    return {"status": "deleted", "id": hero_id}


@backgrounds_router.get("/backgrounds")
def backgrounds() -> list[dict[str, object]]:
    """Backgrounds a new hero can have, each with two skills."""
    return [{"key": key, **info} for key, info in BACKGROUNDS.items()]
