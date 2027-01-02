"""Out in the open (2024 Gameplay Toolbox, Environmental Effects): what the sky is like where the party
stands, and what heavy rain, a strong wind, killing cold and killing heat do to them."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, GameEvent, Turn, WorldState
from dndllm26.game.dice import RandomSource

OPEN_DICE: RandomSource | None = None  # tests swap in fixed dice
HEAT = "heat_borne"  # how many hours of heat the party has stood in a row
COLD_DC, HEAT_DC = 10, 5

_FROZEN = re.compile(
    r"\b(?:frozen|glaciers?|tundra|arctic|snow(?:y|s|fields?|bound|-covered)?|icy|ice (?:field|shelf|floe|sea|waste)s?|"
    r"icefields?|permafrost|frostbitten)\b", re.I,
)  # fmt: skip
_SCORCHED = re.compile(
    r"\b(?:deserts?|dunes?|scorch\w*|sand (?:sea|waste)s?|burning (?:lands?|sands?|plains?|wastes?)|salt flats?|"
    r"badlands|lava|volcan\w*|caldera)\b", re.I,
)  # fmt: skip
# The day's weather is rolled for a mild country: this is what it comes to where it isn't.
_IN_THE_COLD = {
    "clear skies": "clear skies and a killing cold", "overcast": "a gray, freezing sky",
    "a light breeze and scattered clouds": "a light, freezing breeze", "light rain": "light snow",
    "thick fog": "freezing fog", "heavy rain": "heavy snow", "a thunderstorm": "a blizzard",
    "biting cold wind": "a strong wind and a killing cold",
}  # fmt: skip
_IN_THE_HEAT = {
    "clear skies": "scorching heat", "overcast": "a dull, heavy heat",
    "a light breeze and scattered clouds": "a hot breeze", "light rain": "scorching heat",
    "thick fog": "a shimmering haze", "heavy rain": "a strong, hot wind", "a thunderstorm": "a sandstorm",
    "biting cold wind": "a cold, clear day",
}  # fmt: skip


def climate(place: str) -> str:
    if _FROZEN.search(place or ""):
        return "cold"
    return "hot" if _SCORCHED.search(place or "") else ""


def weather_at(weather: str, place: str) -> str:
    """The day's weather, as it is in this place."""
    turned = {"cold": _IN_THE_COLD, "hot": _IN_THE_HEAT}.get(climate(place), {})
    return turned.get(weather, weather)


def sheltered(place: str) -> bool:
    from dndllm26.game.darkness import INDOORS, UNDERGROUND
    from dndllm26.game.waters import under_water

    return bool(
        INDOORS.search(place or "") or UNDERGROUND.search(place or "") or under_water(place)
    )


def effects(weather: str, place: str) -> set[str]:
    """What the sky does to somebody under it: fog, storm (lightning to call on), rain (heavy rain or snow),
    sand, wind (a strong one), cold and heat (that kill)."""
    if sheltered(place):
        return set()
    sky = (weather or "").casefold()
    found = {
        "fog": "fog" in sky, "storm": "thunder" in sky,
        "rain": any(one in sky for one in ("heavy rain", "heavy snow", "thunderstorm", "blizzard")),
        "sand": "sandstorm" in sky,
        "wind": any(one in sky for one in ("strong", "biting cold wind", "blizzard", "sandstorm")),
        "cold": "killing cold" in sky or "blizzard" in sky, "heat": "scorching heat" in sky,
    }  # fmt: skip
    return {name for name, there in found.items() if there}


def place_of(session: Session, campaign_id: int) -> str:
    from dndllm26.game.delves.run import inside

    if inside(session, campaign_id):
        return "a cave"  # no sky over an old place, whatever it's called
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    return state.current_location if state else ""


def sky_now(session: Session, campaign_id: int) -> str:
    """The weather where the party is, today."""
    from dndllm26.game.clock import current_time, weather_for

    day = current_time(session, campaign_id)[0]
    return weather_at(weather_for(campaign_id, day), place_of(session, campaign_id))


def about_us(session: Session, campaign_id: int) -> set[str]:
    return effects(sky_now(session, campaign_id), place_of(session, campaign_id))


def hides_things(session: Session, campaign_id: int, skill: str | None) -> str:
    """Heavy rain, heavy snow and sandstorms: disadvantage on Wisdom (Perception)."""
    if (skill or "").casefold() != "perception":
        return ""
    here = about_us(session, campaign_id)
    return "sandstorm" if "sand" in here else "heavy weather" if "rain" in here else ""


_FLAME = re.compile(r"\b(?:torch(?:es)?|candles?)\b", re.I)


def still_burns(item: str, sky: set[str]) -> bool:
    """Heavy rain and a strong wind put out open flames. A lantern has glass, and magic doesn't care."""
    return not (
        sky & {"rain", "wind"} and _FLAME.search(item) and "everburning" not in item.casefold()
    )


def sky_line(weather: str, place: str) -> str:
    """For the GM: what the book says this weather does."""
    here = effects(weather, place)
    said = []
    if here & {"rain", "sand"}:
        said.append("it's hard to see or hear far (disadvantage on Perception)")
    if here & {"rain", "wind"}:
        said.append("torches and candles go out")
    if "wind" in here:
        said.append("arrows and thrown things go astray")
    if here & {"cold", "heat"}:
        said.append("being out in it for hours exhausts people (the game rolls for that)")
    return f" In it, {'; '.join(said)}." if said else ""


# --- Cold and heat that kill -----------------------------------------------------------------------
def _has_water(session: Session, campaign_id: int, party: list[Character]) -> bool:
    from dndllm26.game.story_magic import working

    if working(session, campaign_id, "create_food_and_water"):
        return True
    return any(
        re.search(r"\b(?:waterskins?|water ?bags?|decanter of endless water|barrel of water|flask of water)\b",
                  str(item), re.I)
        for one in party for item in json.loads(one.inventory_json or "[]")
    )  # fmt: skip


def _bears_it(hero: Character, kind: str) -> bool:
    from dndllm26.game.folk import born_resistances
    from dndllm26.game.magic_items import immune, resisted

    if kind in born_resistances(hero) | resisted(hero) | immune(hero):
        return True
    drunk = json.loads(hero.resources_json or "{}").get("elixirs") or []
    return any(kind in str(one) for one in drunk)


def _heat_so_far(session: Session, campaign_id: int) -> int:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == HEAT)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return int(json.loads(payload)["hours"]) if payload else 0


def out_in_it(session: Session, campaign_id: int) -> str:
    """Some hours have gone by out there: one save for each part of the day spent in killing cold or heat.
    Returns the line. No commit."""
    from dndllm26.game.armor import ARMOR, _body
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.exhaustion import add_exhaustion
    from dndllm26.game.progression import settled
    from dndllm26.game.saves import story_save

    here = about_us(session, campaign_id)
    so_far = _heat_so_far(session, campaign_id)
    if "heat" not in here and so_far:
        add_event(session, campaign_id, HEAT, {"hours": 0})
    if not here & {"cold", "heat"} or active_encounter(session, campaign_id):
        return ""
    if settled(session, campaign_id):
        return ""  # doors to go in by, wells, and people who live there
    party = list(session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(col(Character.id))
    ))  # fmt: skip
    kind, element = ("cold", "cold") if "cold" in here else ("heat", "fire")
    if kind == "heat":
        if _has_water(session, campaign_id, party):
            return ""
        add_event(session, campaign_id, HEAT, {"hours": so_far + 1})
    dc = COLD_DC if kind == "cold" else HEAT_DC + so_far
    told = []
    for hero in party:
        if hero.current_hp <= 0 or _bears_it(hero, element):
            continue
        total, why = story_save(hero, party, "constitution", f"extreme {kind}", OPEN_DICE)
        if kind == "heat" and ARMOR.get(_body(hero)[1], ("",))[0] in {"medium", "heavy"}:
            other, _why = story_save(hero, party, "constitution", f"extreme {kind}", OPEN_DICE)
            total, why = min(total, other), " (disadvantage: armor)"
        if total >= dc:
            told.append(f"{hero.name} {total}{why} (bears it)")
            continue
        name = hero.name
        level = add_exhaustion(session, hero, cause=f"the {kind}")
        told.append(f"{name} {total}{why} "
                    + ("(dies of it)" if level >= 6 else f"(exhaustion level {level})"))  # fmt: skip
    if not told:
        return ""
    line = f"Hours in the killing {kind}: Constitution save, DC {dc}. {'; '.join(told)}. " + (
        "Shelter or a fire for the night ends it." if kind == "cold" else "Water or shade ends it."
    )
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.flush()
    return line
