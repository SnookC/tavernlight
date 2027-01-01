from __future__ import annotations

import re

import json
from collections.abc import Sequence

from sqlmodel import Session, select

from dndllm26.game.one_look import remembered
from dndllm26.game.bastions.house import KEPT as HOME_KEPT
from dndllm26.game.lifecycle import playable_campaign
from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import (
    CampaignAdventure,
    ActionRequest,
    Campaign,
    CampaignOpening,
    Character,
    Encounter,
    GameEvent,
    Quest,
    Turn,
    now_utc,
)
from dndllm26.game.catalog import (
    ABILITIES,
    CLASSES,
    COMBAT_ACTIONS,
    ability_modifier,
    attack_ability,
    magic_class,
    magic_of,
    normalise_resources,
    spell_slots,
    uses_at,
    ANCESTRY_HP_PER_LEVEL,
    proficiency_bonus,
)
from dndllm26.game.allies import tend_beast
from dndllm26.game.attunement import settle_at_rest
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.elixirs import TEMP_HP, wear_off
from dndllm26.game.feats import has_feat
from dndllm26.game.spell_lists import refresh_choices
from dndllm26.game.fighting_styles import SECOND_STYLE, assign_companion_styles, needs_style
from dndllm26.game.magic_items import wears
from dndllm26.game.scores import modifier
from dndllm26.game.weapons import BLADE
from dndllm26.game.curios import sunrise
from dndllm26.game.wondrous import regain_charges
from dndllm26.game.class_features import settle_grants
from dndllm26.game.path_choices import PICKS, SWAPS, learn
from dndllm26.game.path_pools import short_rest as rest_pools
from dndllm26.game.portents import foresee
from dndllm26.game.paths import gained as path_gains
from dndllm26.game.subclasses import SUBCLASS_LEVEL, assign_companion_subclasses, subclass_of

LEVEL_THRESHOLDS = {
    1: 0, 2: 1, 3: 2, 4: 4, 5: 6, 6: 8, 7: 10, 8: 12, 9: 14, 10: 16,
    # Past 10 each level takes three milestones: the high levels are a long road.
    11: 19, 12: 22, 13: 25, 14: 28, 15: 31, 16: 34, 17: 37, 18: 40, 19: 43, 20: 46,
}  # fmt: skip
MAX_LEVEL = max(LEVEL_THRESHOLDS)
ABILITY_INCREASE_LEVELS = frozenset({4, 8, 12, 16, 19})
# Fighters train harder (extra increases at 6 and 14) and rogues at 10, as in the rules.
EXTRA_INCREASE_LEVELS = {"Fighter": frozenset({6, 14}), "Rogue": frozenset({10})}


def ability_increase_levels(character_class: str) -> frozenset[int]:
    return ABILITY_INCREASE_LEVELS | EXTRA_INCREASE_LEVELS.get(character_class, frozenset())


def _require_idle(session: Session, campaign_id: int, *, running: bool = False) -> None:
    if (
        session.exec(
            select(ActionRequest.id)
            .where(ActionRequest.campaign_id == campaign_id)
            .where(ActionRequest.status.in_(["processing", "roll_required"]))
        ).first()
        is not None
        or session.exec(
            select(CampaignOpening.id)
            .where(CampaignOpening.campaign_id == campaign_id)
            .where(CampaignOpening.status == "processing")
        ).first()
        is not None
    ):
        raise ConflictError("Finish the current turn before changing party progression.")
    from dndllm26.game.chase import pressing

    if not running and (why := pressing(session, campaign_id)):
        raise ConflictError(why)


SAFE_PLACES = (
    "inn",
    "boutique",
    "shop",
    "store",
    "bakery",
    "library",
    "academy",
    "monastery",
    "abbey",
    "palace",
    "cottage",
    "farmhouse",
    "hostel",
    "lodge",
    "barracks",
    "tavern",
    "temple",
    "shrine",
    "house",
    "home",
    "keep",
    "castle",
    "manor",
    "town",
    "village",
    "city",
    "guild",
    "fort",
    "abbey",
    "monastery",
)


@remembered
def _safe_to_rest(session: Session, campaign_id: int) -> bool:
    """Whether a long rest here goes undisturbed: under a roof, or inside a Tiny Hut."""
    from dndllm26.game.story_magic import working

    from dndllm26.game.bastions.house import at_home

    return (
        sheltered(session, campaign_id)
        or at_home(session, campaign_id)
        or working(session, campaign_id, "tiny_hut", "magnificent_mansion")
        or _has_a_tower(session, campaign_id)
    )


def _has_a_tower(session: Session, campaign_id: int) -> bool:
    """An instant fortress, or the garden behind a rod of security: a door to close, anywhere."""
    from dndllm26.game.treasury import active_items

    return any(
        item.name in {"instant fortress", "rod of security"}
        for one in session.exec(select(Character).where(Character.campaign_id == campaign_id))
        for item in active_items(one)
    )


# Whatever it was once: "a ruined temple" isn't a place to lay your head. Inns have odd names, so
# "The Dead Rat" is fine.
_NOBODY_THERE = re.compile(
    r"\b(?:ruin(?:s|ed)?|abandoned|deserted|sunken|collapsed|forsaken|(?:dead|lost|cursed) "
    r"(?:city|town|village|temple|house|keep|castle))\b", re.I,
)  # fmt: skip
IN_TOWN = re.compile(
    r"\b(?:streets?|lane|avenue|alley|square|plaza|promenade|boulevard|quays?|docks?|dockside|harbou?r|wharf|"
    r"playhouse|theat(?:er|re)|district|quarter|suburb|office|workshop|courthouse|bathhouse|bank|baths|auction\w*|"
    r"gallery|museum|exchange|mint|counting house|opera|guildhall|city hall|town hall|barracks|stables?|studio|warehouse|brewery|pawnshop)\b", re.I,
)  # fmt: skip


@remembered
def settled(session: Session, campaign_id: int) -> bool:
    """Somewhere the hero can spend days: a safe place, a street in town, or anywhere there with
    somebody trading."""
    from dndllm26.db.models import WorldState
    from dndllm26.game.traders import shop_here

    if _safe_to_rest(session, campaign_id):
        return True
    if in_the_wild(session, campaign_id):
        return False
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    place = state.current_location if state else ""
    if IN_TOWN.search(place) and not _NOBODY_THERE.search(place):
        return True
    from dndllm26.game.holdings import owned
    from dndllm26.game.places import at_somebodys, same_place

    if any(same_place(one.title, place) for one, _bad in owned(session, campaign_id)):
        return True  # at a place of one's own there's always somebody to talk business with

    # At the wizard's, coming from the pawnshop: that's in town too.
    before = at_somebodys(session, campaign_id, place)
    if before and not _NOBODY_THERE.search(before) and not any(
        re.search(rf"\b{word}\b", before.casefold()) for word in WILD_PLACES
    ):  # fmt: skip
        if IN_TOWN.search(before) or any(
            re.search(rf"\b{word}s?\b", before.casefold()) for word in (*SAFE_PLACES, "bazaar", "market")
        ):  # fmt: skip
            return True
    return shop_here(session, campaign_id) is not None


@remembered
def sheltered(session: Session, campaign_id: int) -> bool:
    """Somewhere civilised: a safe place by its name, or with a room taken for the night."""
    from dndllm26.game.delves.run import inside

    from dndllm26.game.journeys.travel import afoot

    if inside(session, campaign_id) or afoot(session, campaign_id):
        return False  # a roof, yes, but not everybody under it is asleep
    from dndllm26.db.models import WorldState

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    place = (state.current_location if state else "").casefold()
    if _NOBODY_THERE.search(place):
        return False
    if any(re.search(rf"\b{word}s?\b", place) for word in SAFE_PLACES):
        return True
    from dndllm26.game.market import room_tonight

    return room_tonight(session, campaign_id)


WATCH_DC = 13
_RATION = re.compile(r"\brations?\b|\bgoodberr(?:y|ies)\b")
# Out where no one sells a meal. Streets, markets and gates are not on it: food can be bought there.
WILD_PLACES = (
    "forest", "wood", "woods", "wild", "wilds", "wilderness", "road", "trail", "path", "pass",
    "mountain", "mountains", "hill", "hills", "peak", "cliff", "moor", "heath", "swamp", "marsh",
    "bog", "fen", "mire", "cave", "cavern", "tunnel", "mine", "ruin", "ruins", "dungeon", "crypt",
    "tomb", "barrow", "desert", "dunes", "plain", "plains", "steppe", "tundra", "glacier", "camp",
    "campsite", "clearing", "river", "lake", "shore", "coast", "island", "jungle", "valley",
    "canyon", "gorge", "badlands", "wasteland", "grove", "glade", "thicket", "bridge", "ford",
)  # fmt: skip


@remembered
def in_the_wild(session: Session, campaign_id: int) -> bool:
    """Out where nobody sells a meal, whatever shelter the party has made for itself."""
    from dndllm26.db.models import WorldState
    from dndllm26.game.delves.run import inside

    from dndllm26.game.journeys.travel import afoot

    if inside(session, campaign_id) or afoot(session, campaign_id):
        return True

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    place = (state.current_location if state else "").casefold()
    if sheltered(session, campaign_id) or not any(
        re.search(rf"\b{word}\b", place) for word in WILD_PLACES
    ):
        return False
    from dndllm26.game.holdings import owned
    from dndllm26.game.places import same_place

    # In a mine or on a bridge of one's own there is always somebody with a pot on the fire.
    return not any(same_place(one.title, place) for one, _bad in owned(session, campaign_id))


def _rations_in(character: Character) -> list[tuple[str, int]]:
    from dndllm26.game.inventory import parse_entry

    found = []
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        if parsed and _RATION.search(parsed[0]):
            found.append(parsed)
    return found


def party_rations(session: Session, campaign_id: int) -> int:
    """Days of food the whole party carries."""
    characters = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    return sum(count for character in characters for _name, count in _rations_in(character))


def _feed_party(characters: list[Character]) -> tuple[set[str], list[str]]:
    """Each hero eats one ration, from their own pack first, then a friend's. Returns who went
    hungry and what to tell the player."""
    from dndllm26.game.inventory import apply_inventory_changes

    from dndllm26.game.treasury import active_items

    hungry: set[str] = set()
    eaten = 0
    for eater in characters:
        if any(item.name == "ioun stone of sustenance" for item in active_items(eater)):
            continue
        donor = next(
            (c for c in [eater, *characters] if _rations_in(c)),
            None,
        )
        if donor is None:
            hungry.add(eater.name)
            continue
        name, _count = _rations_in(donor)[0]
        donor.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(donor.inventory_json or "[]"), [], [f"1 {name}"])
        )
        eaten += 1
    left = sum(count for character in characters for _name, count in _rations_in(character))
    lines = []
    if eaten == 1 and len(characters) == 1:
        lines.append(f"{characters[0].name} eats a ration ({left} left).")
    elif eaten:
        lines.append(f"The party eats {eaten} rations ({left} left).")
    return hungry, lines


def _go_hungry(session: Session, character: Character, dice: RandomSource | None) -> str:
    """2024 rules: a day without enough food is a DC 10 Constitution save or a level of
    exhaustion."""
    from dndllm26.game.exhaustion import add_exhaustion
    from dndllm26.game.fatigue import _con_save

    name = character.name
    total = roll_formula("1d20", random_source=dice).total + _con_save(character)
    if total >= 10:
        outcome = "holds up"
    else:
        level = add_exhaustion(session, character, cause="going hungry")
        outcome = "dies of exhaustion" if level >= 6 else f"exhaustion level {level}"
    return (
        f"{name} has nothing to eat: Constitution save {total} vs DC 10, {outcome}. "
        "Buy rations or forage before the next night in the wild."
    )


def _perception(character: Character) -> int:
    from dndllm26.game.skills import skill_bonus

    return skill_bonus(character, "Perception")


def _keep_watch(session: Session, campaign_id: int, dice: RandomSource | None) -> str:
    """The sharpest-eyed conscious party member is on watch when trouble comes."""
    awake = [
        character
        for character in session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all()
        if character.current_hp > 0
    ]
    if not awake:
        return ""
    from dndllm26.game.story_magic import working

    if working(session, campaign_id, "alarm"):
        return "The Alarm wakes everyone at once: the party is up and ready."
    from dndllm26.game.magic_items import wears

    if warned := next((one.name for one in awake if wears(one, "warns")), ""):
        return f"{warned}'s weapon wakes everyone at once: the party is up and ready."
    watcher = max(awake, key=_perception)
    natural = roll_formula("1d20", random_source=dice).rolls[0]
    if any((one.ancestry or "").casefold() == "elf" for one in awake):  # Trance
        natural = max(natural, roll_formula("1d20", random_source=dice).rolls[0])
    bonus = _perception(watcher)
    total = natural + bonus
    check = f"(Perception {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} vs DC {WATCH_DC})"
    if total >= WATCH_DC:
        return (
            f"{watcher.name} keeps watch and spots it in time {check}: the party is up and ready."
        )
    return (
        f"{watcher.name} keeps watch but misses it {check}: it reaches the camp before anyone "
        "is awake."
    )


def _rested_this_morning(session: Session, campaign_id: int) -> bool:
    """One long rest a day: today's rest already happened and it's still morning or afternoon."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.fatigue import REST_EVENT

    day, time = current_time(session, campaign_id)
    if time not in {"dawn", "morning", "afternoon"}:
        return False
    last = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == REST_EVENT)
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()
    return last is not None and int(json.loads(last).get("day", -1)) == day


def song_of_rest_roll() -> int:
    return roll_formula("1d6").total


# Class features the rules give back on a short rest.
SHORT_REST_USES = (
    "rage",
    "second_wind",
    "action_surge",
    "flurry_of_blows",
    "turn_undead",
    "wild_shape",
    "fey_presence",
)
SHORT_REST_ONE = frozenset({"rage", "second_wind", "turn_undead", "wild_shape"})
# Conditions that wear off within the hour a short rest takes.
SHORT_REST_ENDS = ("poisoned", "frightened", "charmed", "prone")


def rest_party(
    session: Session,
    campaign_id: int,
    kind: str,
    hit_dice: int,
    *,
    dice: RandomSource | None = None,
    downtime: bool = False,
    in_a_move: bool = False,
    nights: int = 1,
    broken: bool = False,
) -> list[str]:
    campaign = playable_campaign(session, campaign_id)
    if not in_a_move:
        _require_idle(session, campaign_id)
    active = session.exec(
        select(Encounter)
        .where(Encounter.campaign_id == campaign_id)
        .where(Encounter.status == "active")
    ).first()
    if active:
        raise ConflictError("The party cannot rest during an active encounter.")
    if kind == "long" and not downtime and _rested_this_morning(session, campaign_id):
        raise ConflictError(
            "The party only just woke from a long rest. Another one does no good until later "
            "in the day; a short rest is fine."
        )
    uneasy = kind == "long" and not downtime and not broken  # one bad visitor a night is enough
    if uneasy and not _safe_to_rest(session, campaign_id):
        roll = roll_formula("1d6", random_source=dice).rolls[0]
        if roll == 1:
            from dndllm26.game.clock import advance_clock

            note = (
                f"Rest check: {roll} on a d6. The party's rest is broken: something comes in the "
                "night before anyone has recovered."
            )
            watch = _keep_watch(session, campaign_id, dice)
            if watch:
                note = f"{note} {watch}"
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
            advance_clock(session, campaign_id, "night")
            campaign.updated_at = now_utc()
            session.add(campaign)
            if not in_a_move:
                session.commit()
            return [note]
    characters = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    events: list[str] = []
    hungry: set[str] = set()
    from dndllm26.game.story_magic import eaten_at_rest, give_back, working
    from dndllm26.game.exhaustion import exhaustion_level
    from dndllm26.game.plagues import after_sleep, keeps_from_sleep, spreads

    fed = working(session, campaign_id, "create_food_and_water", "heroes_feast")
    if kind == "long" and not downtime and in_the_wild(session, campaign_id) and not fed:
        hungry, meal = _feed_party(list(characters))
        events.extend(meal)
    bard_singer = next(
        (
            c.name
            for c in characters
            if c.character_class == "Bard" and c.level >= 2 and c.current_hp > 0
        ),
        "",
    )
    for character in characters:
        if kind == "long":
            give_back(character)
            eaten_at_rest(character)
        resources = normalise_resources(
            character.character_class, character.level, json.loads(character.resources_json)
        )
        if kind == "long":
            character.max_hp += int(resources.pop("drained", 0) or 0)
            before, tired_by = (
                json.loads(character.conditions_json or "[]"),
                exhaustion_level(character),
            )
            if keeps_from_sleep(character):
                events.append(f"{character.name} tosses all night: sewer plague lets nothing heal.")
            else:
                character.current_hp = character.max_hp
            path = resources.get("subclass")
            refreshed = normalise_resources(
                character.character_class, character.level, {"subclass": path} if path else {}
            )
            if "bardic_inspiration" in refreshed["class_uses"]:
                refreshed["class_uses"]["bardic_inspiration"] = uses_at(
                    "bardic_inspiration", character.level, int(character.charisma)
                )
            refreshed.update(
                {
                    "primary_ability": resources.get("primary_ability")
                    or attack_ability(character.character_class),
                    "class_actions": resources.get(
                        "class_actions", CLASSES[character.character_class]["actions"]
                    ),
                    "hit_dice": character.level,
                }
            )
            # What a night's sleep doesn't take away: the hero's path and unspent increases.
            from dndllm26.game.crafting import KEPT as CRAFT_KEPT
            from dndllm26.game.plagues import KEPT as PLAGUE_KEPT

            for kept in (
                "background",
                "own_past",
                "spoken_of",
                "veteran",
                "hired",
                "origin_picks",
                "skill_picks",
                "expertise_picks",
                "extra_expertise",
                "expertise_pool",
                "granted",
                "skill_pool",
                "subclass",
                "ability_increase_pending",
                "feats",
                "fighting_style",
                SECOND_STYLE,
                PICKS,
                SWAPS,
                BLADE,
                "inspiration",
                "orders",
                "attuned",
                "set_aside",
                "item_hp",
                "wand_charges",
                "stored_spells",
                "iron_flask",
                "efreeti",
                "fated",
                "retinue",
                "deck",
                "prepared",
                "cantrips",
                "spellbook",
                "copied",
                "arcana",
                "spell_changes",
                "reactions_off",
                "keeps_luck",
                *HOME_KEPT,
                *CRAFT_KEPT,
                *PLAGUE_KEPT,
                "trades_picked",
                "languages",
            ):
                if kept in resources:
                    refreshed[kept] = resources[kept]
            from dndllm26.game.exhaustion import ease_after_long_rest
            from dndllm26.game.temple import CONDITION as RAISED, raised_penalty

            carried = refreshed | (
                {"exhaustion": resources["exhaustion"]} if "exhaustion" in resources else {}
            )
            ordeal = raised_penalty(character) - nights
            tired = [c for c in json.loads(character.conditions_json or "[]") if c == "exhausted"]
            # A hungry night takes no exhaustion away (2024: not until you've eaten).
            resources, still = carried, tired
            for _night in range(0 if character.name in hungry else nights):
                resources, still = ease_after_long_rest(resources, still)
            events.append(
                f"{character.name} completes a long rest"
                + (f" (still exhausted, level {resources['exhaustion']})." if still else ".")
            )
            if ordeal > 0:  # back from the dead, and a little less so every morning
                resources[RAISED] = ordeal
                still = [*still, RAISED]
                events.append(
                    f"{character.name} is still −{ordeal} on every d20: death lets go slowly."
                )
            character.conditions_json = json.dumps(still)
            if (
                character.role == "protagonist"
                and character.ancestry.casefold() == "human"
                and not resources.get("inspiration")
            ):
                resources["inspiration"] = True  # 2024 rules: Resourceful
                events.append(f"{character.name} wakes with Heroic Inspiration (Resourceful).")
        else:
            recharged = []
            short_uses = SHORT_REST_USES + (
                ("bardic_inspiration",)
                if character.character_class == "Bard" and character.level >= 5
                else ()
            )
            for action_id in short_uses:
                uses = uses_at(action_id, character.level, int(character.charisma))
                if action_id in resources.get("class_uses", {}) and uses:
                    left = int(resources["class_uses"][action_id])
                    if left < uses:
                        recharged.append(str(COMBAT_ACTIONS[action_id]["label"]))
                    # Some come back one at a time on a short rest (2024 rules), the rest in full.
                    resources["class_uses"][action_id] = (
                        min(uses, left + 1) if action_id in SHORT_REST_ONE else uses
                    )
            recharged.extend(name.casefold() for name in rest_pools(resources, character))
            if about_beast := tend_beast(character, resources):
                events.append(about_beast)
            if (
                resources.get("subclass") == "land"
                and character.level >= 6
                and not resources.get("natural_recovery_used")
            ):
                budget = (character.level + 1) // 2
                full = spell_slots(magic_of(character), character.level)
                regained = 0
                for level in sorted(full, key=int):
                    while (
                        resources["spell_slots"].get(level, 0) < full[level]
                        and int(level) <= budget
                    ):
                        resources["spell_slots"][level] = resources["spell_slots"].get(level, 0) + 1
                        budget -= int(level)
                        regained += 1
                if regained:
                    resources["natural_recovery_used"] = True
                    recharged.append(
                        f"{regained} spell slot{'s' if regained > 1 else ''} (Natural Recovery)"
                    )
            if character.character_class == "Warlock":
                full = spell_slots("Warlock", character.level)
                if resources.get("spell_slots") != full:
                    recharged.append("pact spell slots")
                resources["spell_slots"] = dict(full)
            if character.character_class == "Wizard" and not resources.get("arcane_recovery_used"):
                budget = (character.level + 1) // 2
                full = spell_slots("Wizard", character.level)
                regained = 0
                for level in sorted(full, key=int):
                    while (
                        resources["spell_slots"].get(level, 0) < full[level]
                        and int(level) <= budget
                    ):
                        resources["spell_slots"][level] = resources["spell_slots"].get(level, 0) + 1
                        budget -= int(level)
                        regained += 1
                if regained:
                    resources["arcane_recovery_used"] = True
                    recharged.append(
                        f"{regained} spell slot{'s' if regained > 1 else ''} (Arcane Recovery)"
                    )
            recharged.extend(_class_rest(character, resources))
            if wears(character, "pearl") and not resources.get("pearl_used"):
                full = spell_slots(magic_of(character), character.level)
                spent_levels = [
                    int(level)
                    for level in full
                    if int(level) <= 3 and resources["spell_slots"].get(level, 0) < full[level]
                ]
                if spent_levels:
                    best = str(max(spent_levels))
                    resources["spell_slots"][best] = resources["spell_slots"].get(best, 0) + 1
                    resources["pearl_used"] = True
                    recharged.append(f"a level {best} spell slot (pearl of power)")
            if wears(character, "mends") and 0 < character.current_hp < character.max_hp:
                knit = min(
                    character.max_hp - character.current_hp,
                    roll_formula("6d6", random_source=dice).total,
                )
                character.current_hp += knit
                events.append(f"{character.name}'s ring of regeneration heals {knit} HP.")
            if recharged:
                events.append(f"{character.name} recovers {', '.join(recharged)}.")
            conditions = json.loads(character.conditions_json or "[]")
            passing = [condition for condition in conditions if condition in SHORT_REST_ENDS]
            if passing:
                character.conditions_json = json.dumps(
                    [condition for condition in conditions if condition not in SHORT_REST_ENDS]
                )
                events.append(f"{character.name} is no longer {', '.join(passing)}.")
            available = int(resources.get("hit_dice", character.level))
            spent = min(hit_dice, available) if 0 < character.current_hp < character.max_hp else 0
            if spent:
                hit_die = int(CLASSES[character.character_class]["hit_die"])
                healing = roll_formula(
                    f"{spent}d{hit_die}{modifier(character, 'constitution') * spent:+d}",
                    random_source=dice,
                ).total
                if any(has_feat(friend, "chef") and friend.current_hp > 0 for friend in characters):
                    healing += roll_formula("1d8", random_source=dice).total
                if wears(character, "steadies"):
                    healing *= 2  # a periapt of wound closure
                song = song_of_rest_roll() if bard_singer else 0
                healing += song
                if keeps_from_sleep(character):
                    healing //= 2  # sewer plague
                recovered = min(character.max_hp - character.current_hp, max(0, healing))
                character.current_hp += recovered
                resources["hit_dice"] = available - spent
                events.append(
                    f"{character.name} spends {spent} hit dice and recovers {recovered} HP"
                    + (f" (+{song} from {bard_singer}'s Song of Rest)." if song else ".")
                )
        character.resources_json = json.dumps(resources)
        worn_off = wear_off(character)
        if worn_off and kind == "short":
            events.append(f"{character.name}: {worn_off}")
        if kind == "long":
            events.extend(regain_charges(character, dice=dice, nights=nights))
            events.extend(sunrise(character))
        events.extend(settle_at_rest(character))
        refresh_choices(character, kind)
        if kind == "long":
            from dndllm26.game.path_choices import a_night_brings

            sheet = json.loads(character.resources_json)
            a_night_brings(character, sheet)
            character.resources_json = json.dumps(sheet)
        if kind == "long" and (vision := foresee(character)):
            events.append(vision)
        if kind == "long":
            events.extend(
                after_sleep(session, campaign_id, character, before, tired_by, max(1, nights))
            )
        session.add(character)
    events.extend(party_comforts(characters, kind))
    events.extend(celestial_comforts(characters))
    from dndllm26.game.bastions.house import rested

    session.flush()
    events.extend(rested(session, campaign_id, kind))
    for character in [c for c in characters if c.name in hungry]:
        events.append(_go_hungry(session, character, dice))
    if not events:
        return ["No injured party member could spend a hit die."]
    if kind == "long":
        from dndllm26.game.bonds import by_the_fire

        by_the_fire(session, campaign_id)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=" ".join(events)))
    campaign.updated_at = now_utc()
    session.add(campaign)
    if kind == "long":
        from dndllm26.game.clock import sleep_until_morning

        spreads(session, campaign_id)
        sleep_until_morning(session, campaign_id)
    if not in_a_move:
        session.commit()
    return events


def _class_rest(character: Character, resources: dict) -> list[str]:
    """What an hour's rest brings back to a class beyond its counted uses."""
    from dndllm26.game.exhaustion import ease_after_long_rest

    klass, level, back = character.character_class, character.level, []
    resources.pop("relentless_dc", None)
    if klass == "Sorcerer" and level >= 5 and not resources.get("restoration_used"):
        used = resources.setdefault("path_used", {})
        regained = min(int(used.get("sorcery", 0)), level // 2)
        if regained:
            used["sorcery"] = int(used["sorcery"]) - regained
            resources["restoration_used"] = True
            back.append(f"{regained} sorcery points")
    if klass == "Ranger" and level >= 10 and resources.get("exhaustion"):
        states = json.loads(character.conditions_json or "[]")
        _eased, left_over = ease_after_long_rest(resources, states)
        character.conditions_json = json.dumps(left_over)
        back.append("a level of exhaustion's worth of strength (Tireless)")
    return back


def celestial_comforts(party: Sequence[Character]) -> list[str]:
    """Celestial Resilience: a warlock's patron watches over the party's rests."""
    awake = [member for member in party if member.current_hp > 0]
    blessed = next(
        (member for member in awake
         if subclass_of(member.resources_json) == "celestial" and member.level >= 10),
        None,
    )  # fmt: skip
    if blessed is None:
        return []
    lift = max(0, modifier(blessed, "charisma"))
    mine, theirs = blessed.level + lift, blessed.level // 2 + lift
    for member in awake[:6]:
        sheet = json.loads(member.resources_json or "{}")
        pool = mine if member is blessed else theirs
        sheet[TEMP_HP] = max(int(sheet.get(TEMP_HP, 0) or 0), pool)
        member.resources_json = json.dumps(sheet)
    others = f", {theirs} for each friend" if len(awake) > 1 else ""
    return [f"{blessed.name}'s patron watches over the rest: {mine} temporary HP{others}."]


def party_comforts(party: Sequence[Character], kind: str) -> list[str]:
    """Temporary hit points from an Inspiring Leader's words, or a Chef's breakfast."""
    awake = [member for member in party if member.current_hp > 0]
    player = next((member for member in awake if has_feat(member, "musician")), None)
    hero = next((member for member in awake if member.role == "protagonist"), None)
    tunes = []
    if player and hero and not (sheet := json.loads(hero.resources_json or "{}")).get(
        "inspiration"
    ):  # fmt: skip
        hero.resources_json = json.dumps({**sheet, "inspiration": True})
        tunes = [f"{player.name}'s music leaves {hero.name} with Heroic Inspiration."]
    offers = []
    for member in awake:
        if has_feat(member, "inspiring_leader"):
            lift = max(modifier(member, "charisma"), modifier(member, "wisdom"))
            offers.append((member.level + max(0, lift), f"{member.name}'s words"))
        if kind == "long" and has_feat(member, "chef"):
            offers.append((proficiency_bonus(member.level), f"{member.name}'s breakfast"))
    if not offers:
        return tunes
    amount, source = max(offers)  # they don't add up
    for member in awake:
        sheet = json.loads(member.resources_json or "{}")
        sheet[TEMP_HP] = max(int(sheet.get(TEMP_HP, 0) or 0), amount)
        member.resources_json = json.dumps(sheet)
    return [*tunes, f"{source} put heart into the party: {amount} temporary HP each."]


def apply_levels(session: Session, campaign: Campaign) -> list[str]:
    """Raise the party to the level its milestones earn. Returns announcements for any level-ups."""
    target_level = max(
        level
        for level, threshold in LEVEL_THRESHOLDS.items()
        if campaign.milestone_points >= threshold
    )
    announcements: list[str] = []
    for character in session.exec(
        select(Character).where(Character.campaign_id == campaign.id)
    ).all():
        resources = normalise_resources(
            character.character_class, character.level, json.loads(character.resources_json)
        )
        previous_level = character.level
        previous_hp = character.max_hp
        points = 0
        while character.level < target_level:
            character.level += 1
            gain = max(
                1,
                (int(CLASSES[character.character_class]["hit_die"]) // 2 + 1)
                + ability_modifier(character.constitution),
            ) + ANCESTRY_HP_PER_LEVEL.get(character.ancestry, 0)
            character.max_hp += gain
            character.current_hp += gain
            if character.level in ability_increase_levels(character.character_class):
                if character.role == "protagonist":
                    points += 2  # the player chooses where these go
                else:
                    primary = str(
                        resources.get("primary_ability")
                        or attack_ability(character.character_class)
                    )
                    score = int(getattr(character, primary))
                    setattr(character, primary, max(score, min(20, score + 2)))
        if previous_level < MAX_LEVEL <= character.level:
            _capstone(character)
        stored = json.loads(character.resources_json)
        if character.level > previous_level and "spell_slots" in stored:
            # Slots gained with the new level are ready at once, like in the rules.
            before = spell_slots(magic_of(character), previous_level)
            after = spell_slots(magic_of(character), character.level)
            stored["spell_slots"] = {
                key: int(stored["spell_slots"].get(key, total)) + total - before.get(key, 0)
                if key in stored["spell_slots"]
                else total
                for key, total in after.items()
            }
        if character.level > previous_level:
            # Uses gained with the new level are ready at once, like new spell slots.
            held = stored.setdefault("class_uses", {})
            for action_id in list(held):
                before_uses = uses_at(action_id, previous_level) or 0
                after_uses = uses_at(action_id, character.level) or 0
                if after_uses > before_uses:
                    held[action_id] = int(held[action_id]) + after_uses - before_uses
        resources = normalise_resources(character.character_class, character.level, stored)
        if "tough" in resources.get("feats", []) and character.level > previous_level:
            character.max_hp += 2 * (character.level - previous_level)
            character.current_hp += 2 * (character.level - previous_level)
        if resources.get("subclass") == "draconic" and character.level > previous_level:
            gained_levels = character.level - previous_level
            character.max_hp += gained_levels
            character.current_hp += gained_levels
        if points:
            resources["ability_increase_pending"] = (
                int(resources.get("ability_increase_pending", 0)) + points
            )
        resources["class_actions"] = CLASSES[character.character_class]["actions"]
        character.resources_json = json.dumps(resources)
        for _level in range(previous_level, character.level):
            refresh_choices(character, "level")
        learn(character, previous_level, character.level)
        settle_grants(character)
        session.add(character)
        if character.level > previous_level:
            news = new_at_level(
                character.character_class,
                previous_level,
                character.level,
                path=subclass_of(resources),
            )
            if (
                character.role == "protagonist"
                and character.character_class != "Fighter"
                and previous_level < 2 <= character.level
                and needs_style(character)
            ):
                news = f"{news} Choose a fighting style on the Party sheet.".strip()
            if (
                character.role == "protagonist"
                and previous_level < SUBCLASS_LEVEL <= character.level
                and not resources.get("subclass")
            ):
                news = f"{news} Choose your path on the Party sheet.".strip()
            announcements.append(
                f"{character.name} reaches level {character.level} "
                f"(+{character.max_hp - previous_hp} max HP)."
                + (f" {news}" if news else "")
                + (" Choose an ability increase on the Party sheet." if points else "")
            )
    announcements.extend(assign_companion_subclasses(session, campaign.id or 0))
    assign_companion_styles(session, campaign.id or 0)
    return announcements


_ORDINALS = {1: "1st", 2: "2nd", 3: "3rd"}


def _growth(character_class: str, old_level: int, new_level: int) -> list[str]:
    """The numbers that grow with a class: its dice, and how often it can do things."""
    from dndllm26.game.combat import bardic_die, rage_damage, sneak_dice
    from dndllm26.game.weapons import martial_arts_die

    dice = {
        "Barbarian": lambda level: f"Rage damage +{rage_damage(level)}",
        "Bard": lambda level: f"Bardic Inspiration {bardic_die(level)[1:]}",
        "Monk": lambda level: f"Martial Arts {martial_arts_die(level)[1:]}",
        "Rogue": lambda level: f"Sneak Attack {sneak_dice(level)}d6",
    }.get(character_class)
    found = [dice(new_level)] if dice and dice(old_level) != dice(new_level) else []
    for action_id in CLASSES.get(character_class, {}).get("actions", []):
        if action_id in {"lay_on_hands", "flurry_of_blows", "bardic_inspiration"}:
            continue  # these grow every level, or with Charisma
        before, after = uses_at(action_id, old_level), uses_at(action_id, new_level)
        if before and after and after > before:
            found.append(f"{COMBAT_ACTIONS[action_id]['label']}: {after} uses")
    return found


def new_at_level(
    character_class: str, old_level: int, new_level: int, *, path: str | None = None
) -> str:
    """What a level-up unlocks, in a short sentence (empty when nothing new to report)."""
    from dndllm26.game.class_features import gained_at
    from dndllm26.game.spell_lists import CANTRIPS_KNOWN, level_news

    magic = magic_class(character_class, path)
    gained = [*gained_at(character_class, old_level, new_level)]
    gained += _growth(character_class, old_level, new_level)
    gained += level_news(magic, old_level, new_level)
    before, after = spell_slots(magic, old_level), spell_slots(magic, new_level)
    for level in sorted(set(after) - set(before), key=int):
        gained.append(f"{_ORDINALS.get(int(level), f'{level}th')}-level spell slots")
    if character_class in CANTRIPS_KNOWN and any(old_level < at <= new_level for at in (5, 11, 17)):
        gained.append("stronger cantrips (another damage die)")
    gained += path_gains(path, old_level, new_level)
    return f"New: {', '.join(gained)}." if gained else ""


# Level 20: abilities that rise past 20 (2024 Primal Champion and Body and Mind).
CAPSTONES: dict[str, tuple[str, tuple[str, ...], int]] = {
    "Barbarian": (
        "Primal Champion (Strength and Constitution +4)",
        ("strength", "constitution"),
        24,
    ),
    "Monk": ("Body and Mind (Dexterity and Wisdom +4)", ("dexterity", "wisdom"), 25),
}


def _capstone(character: Character) -> None:
    found = CAPSTONES.get(character.character_class)
    if not found:
        return
    _name, abilities, ceiling = found
    for ability in abilities:
        before = int(getattr(character, ability))
        after = min(ceiling, before + 4)
        setattr(character, ability, after)
        if ability == "constitution":  # a higher Constitution raises hit points for every level
            extra = (ability_modifier(after) - ability_modifier(before)) * character.level
            character.max_hp += extra
            character.current_hp += extra


def award_milestone(session: Session, campaign: Campaign, reason: str) -> None:
    """Add one milestone, level the party if earned, and tell the player in the story log."""
    campaign.milestone_points += 1
    campaign.updated_at = now_utc()
    session.add(campaign)
    levelled = apply_levels(session, campaign)
    session.add(
        Turn(
            campaign_id=campaign.id,
            speaker="System",
            content=" ".join([reason, *levelled]),
        )
    )


# "Discuss security measures": that's life, and has no end to reach.
NO_END = re.compile(
    r"(?:manage|run|maintain|operate|continue|keep|enjoy|celebrate|rest|sleep|sell|buy|"
    r"purchase|trade|invest|return to|go (?:to|back)|visit|travel|prepare|wait|decide|plan|"
    r"discuss|talk (?:about|over)|consult|advise|give advice)\b", re.I,
)  # fmt: skip


_ONLY_TALK = re.compile(r"(?:discuss|talk (?:about|over)|consult|advise|give advice)\b", re.I)


def drop_errands(session: Session, campaign_id: int) -> None:
    """Quests an older version took down that never end. They go quietly, with the new day. No commit."""
    from dndllm26.game.adventure_store import is_story_quest
    from dndllm26.game.jobs import open_jobs

    jobs = {one["title"] for one in open_jobs(session, campaign_id)}
    for quest in session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id, Quest.status == "active")
    ).all():
        if (_ONLY_TALK.match(quest.title) and quest.title not in jobs
                and not is_story_quest(session, campaign_id, quest.title)):  # fmt: skip
            session.delete(quest)


def finish_quest(session: Session, campaign: Campaign, quest: Quest, told: str = "") -> None:
    """Mark a quest complete and award its milestone once. Does not commit. `told` is the scene it
    ended in: a job is paid by the person it was for, if they are there."""
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.jobs import open_jobs

    client = next(
        (str(one["who"]) for one in open_jobs(session, campaign.id or 0) if one["title"] == quest.title),
        "",
    )  # fmt: skip
    quest.status = "complete"
    quest.updated_at = now_utc()
    session.add(quest)
    if not quest.reward_claimed and quest.milestone_reward:
        quest.reward_claimed = True
        award_milestone(session, campaign, f"Quest completed: {quest.title}.")
    else:
        session.add(
            Turn(
                campaign_id=campaign.id,
                speaker="System",
                content=f"Quest completed: {quest.title}.",
            )
        )
    from dndllm26.game.jobs import pay_for

    if paid := pay_for(session, campaign.id or 0, quest.title, told):
        session.add(Turn(campaign_id=campaign.id, speaker="System", content=paid))
    from dndllm26.game.holdings import errand_done

    errand_done(session, campaign.id or 0, quest.title)
    if client:
        _helped(session, campaign.id or 0, client)
    award_deeds(session, campaign.id or 0)


def _helped(session: Session, campaign_id: int, client: str) -> None:
    """ "Help Isolde Marsh" ends with the job that she gave: it was the same thing all along."""
    whom = re.escape(client)
    for other in session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id, Quest.status == "active")
    ).all():
        if re.fullmatch(
            rf"(?:help|aid|assist|meet(?:ing)?|see|visit|work for|(?:speak|talk) (?:to|with))(?: with)? {whom}",
            other.title.strip(" .!"), re.I,
        ):  # fmt: skip
            other.status = "complete"
            other.reward_claimed = True
            other.updated_at = now_utc()
            session.add(other)


def abandon_quest(session: Session, campaign_id: int, quest_id: int) -> dict[str, object]:
    """The player gives up on a quest: it is marked failed and earns nothing."""
    from dndllm26.game.adventure_store import is_story_quest
    from dndllm26.game.campaigns import add_event

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    quest = session.get(Quest, quest_id)
    if not quest or quest.campaign_id != campaign_id:
        raise NotFoundError("Quest not found.")
    if quest.status != "active":
        raise ConflictError("Only an active quest can be given up.")
    quest.status = "failed"
    session.add(quest)
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    who = hero.name if hero else "The party"
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{who} gives up on the quest: {quest.title}.",
        )
    )
    add_event(session, campaign_id, "quest_abandoned", {"title": quest.title})
    if is_story_quest(session, campaign_id, quest.title):
        session.delete(session.get(CampaignAdventure, campaign_id))  # back to free play
    session.commit()
    return {"id": quest.id, "title": quest.title, "status": quest.status}


def complete_quest(session: Session, campaign_id: int, quest_id: int) -> dict[str, object]:
    from dndllm26.game.adventure_store import is_story_quest

    campaign = playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    quest = session.get(Quest, quest_id)
    if not quest or quest.campaign_id != campaign_id:
        raise NotFoundError("Quest not found.")
    if quest.status != "active":
        raise ConflictError("Only an active quest can be completed.")
    if is_story_quest(session, campaign_id, quest.title):
        raise ConflictError("The adventure closes this one itself, when it has been told.")
    levels_before = {
        character.id: character.level
        for character in session.exec(
            select(Character).where(Character.campaign_id == campaign_id)
        ).all()
    }
    finish_quest(session, campaign, quest)
    session.commit()
    levelled = [
        character.name
        for character in session.exec(
            select(Character).where(Character.campaign_id == campaign_id)
        ).all()
        if character.level > levels_before.get(character.id, character.level)
    ]
    target_level = max(
        level
        for level, threshold in LEVEL_THRESHOLDS.items()
        if campaign.milestone_points >= threshold
    )
    return {
        "quest_id": quest.id,
        "milestone_points": campaign.milestone_points,
        "level": target_level,
        "levelled_characters": levelled,
    }


def spend_ability_increase(
    session: Session, campaign_id: int, character_id: int | None, abilities: list[str]
) -> Character:
    """Spend the hero's two ability points: +2 to one ability or +1 to two. 20 is the ceiling."""
    if len(abilities) != 2 or any(ability not in ABILITIES for ability in abilities):
        raise ValueError("Choose two abilities from the six.")
    character = session.get(Character, character_id) if character_id else None
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    resources = json.loads(character.resources_json or "{}")
    pending = int(resources.get("ability_increase_pending", 0))
    if pending < 2:
        raise ConflictError("No ability increase is waiting to be chosen.")
    new = {ability: int(getattr(character, ability)) for ability in abilities}
    for ability in abilities:
        new[ability] += 1
    if any(value > 20 for value in new.values()):
        raise ConflictError("An ability score cannot go above 20.")
    for ability, value in new.items():
        setattr(character, ability, value)
    resources["ability_increase_pending"] = pending - 2
    character.resources_json = json.dumps(resources)
    session.add(character)
    gains = (
        f"{abilities[0].title()} +2"
        if abilities[0] == abilities[1]
        else f"{abilities[0].title()} +1, {abilities[1].title()} +1"
    )
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{character.name} improves: {gains}.",
        )
    )
    session.commit()
    return character
