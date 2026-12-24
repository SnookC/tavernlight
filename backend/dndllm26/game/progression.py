from __future__ import annotations

import re

import json
from collections.abc import Sequence

from sqlmodel import Session, select

from dndllm26.game.lifecycle import playable_campaign
from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import (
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
from dndllm26.game.wondrous import regain_charges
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


def _require_idle(session: Session, campaign_id: int) -> None:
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


SAFE_PLACES = (
    "inn",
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


def _safe_to_rest(session: Session, campaign_id: int) -> bool:
    import re

    from dndllm26.db.models import WorldState

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    place = (state.current_location if state else "").casefold()
    if any(re.search(rf"\b{word}s?\b", place) for word in SAFE_PLACES):
        return True
    from dndllm26.game.market import room_tonight

    return room_tonight(session, campaign_id)


WATCH_DC = 13
_RATION = re.compile(r"\brations?\b")
# Out where no one sells a meal. Streets, markets and gates are not on it: food can be bought there.
WILD_PLACES = (
    "forest", "wood", "woods", "wild", "wilds", "wilderness", "road", "trail", "path", "pass",
    "mountain", "mountains", "hill", "hills", "peak", "cliff", "moor", "heath", "swamp", "marsh",
    "bog", "fen", "mire", "cave", "cavern", "tunnel", "mine", "ruin", "ruins", "dungeon", "crypt",
    "tomb", "barrow", "desert", "dunes", "plain", "plains", "steppe", "tundra", "glacier", "camp",
    "campsite", "clearing", "river", "lake", "shore", "coast", "island", "jungle", "valley",
    "canyon", "gorge", "badlands", "wasteland", "grove", "glade", "thicket", "bridge", "ford",
)  # fmt: skip


def in_the_wild(session: Session, campaign_id: int) -> bool:
    from dndllm26.db.models import WorldState

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    place = (state.current_location if state else "").casefold()
    return not _safe_to_rest(session, campaign_id) and any(
        re.search(rf"\b{word}\b", place) for word in WILD_PLACES
    )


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

    hungry: set[str] = set()
    eaten = 0
    for eater in characters:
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
    watcher = max(awake, key=_perception)
    natural = roll_formula("1d20", random_source=dice).rolls[0]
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
) -> list[str]:
    campaign = playable_campaign(session, campaign_id)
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
    if kind == "long" and not _safe_to_rest(session, campaign_id):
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
            session.commit()
            return [note]
    characters = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    events: list[str] = []
    hungry: set[str] = set()
    if kind == "long" and not downtime and in_the_wild(session, campaign_id):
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
        resources = normalise_resources(
            character.character_class, character.level, json.loads(character.resources_json)
        )
        if kind == "long":
            character.max_hp += int(resources.pop("drained", 0) or 0)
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
            for kept in (
                "background",
                "origin_picks",
                "skill_picks",
                "expertise_picks",
                "extra_expertise",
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
                "prepared",
                "cantrips",
                "spellbook",
                "copied",
                "arcana",
                "spell_changes",
                "reactions_off",
            ):
                if kept in resources:
                    refreshed[kept] = resources[kept]
            from dndllm26.game.exhaustion import ease_after_long_rest

            carried = refreshed | (
                {"exhaustion": resources["exhaustion"]} if "exhaustion" in resources else {}
            )
            tired = [c for c in json.loads(character.conditions_json or "[]") if c == "exhausted"]
            # A hungry night takes no exhaustion away (2024: not until you've eaten).
            resources, still = (
                (carried, tired)
                if character.name in hungry
                else ease_after_long_rest(carried, tired)
            )
            character.conditions_json = json.dumps(still)
            events.append(
                f"{character.name} completes a long rest"
                + (f" (still exhausted, level {resources['exhaustion']})." if still else ".")
            )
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
            events.extend(regain_charges(character, dice=dice))
        events.extend(settle_at_rest(character))
        refresh_choices(character, kind)
        if kind == "long" and (vision := foresee(character)):
            events.append(vision)
        session.add(character)
    events.extend(party_comforts(characters, kind))
    events.extend(celestial_comforts(characters))
    for character in [c for c in characters if c.name in hungry]:
        events.append(_go_hungry(session, character, dice))
    if not events:
        return ["No injured party member could spend a hit die."]
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=" ".join(events)))
    campaign.updated_at = now_utc()
    session.add(campaign)
    if kind == "long":
        from dndllm26.game.clock import sleep_until_morning

        sleep_until_morning(session, campaign_id)
    session.commit()
    return events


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
    offers = []
    for member in awake:
        if has_feat(member, "inspiring_leader"):
            lift = max(modifier(member, "charisma"), modifier(member, "wisdom"))
            offers.append((member.level + max(0, lift), f"{member.name}'s words"))
        if kind == "long" and has_feat(member, "chef"):
            offers.append((proficiency_bonus(member.level), f"{member.name}'s breakfast"))
    if not offers:
        return []
    amount, source = max(offers)  # they don't add up
    for member in awake:
        sheet = json.loads(member.resources_json or "{}")
        sheet[TEMP_HP] = max(int(sheet.get(TEMP_HP, 0) or 0), amount)
        member.resources_json = json.dumps(sheet)
    return [f"{source} put heart into the party: {amount} temporary HP each."]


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


EXTRA_ATTACK = {"Fighter", "Ranger", "Barbarian", "Paladin", "Monk"}
_ORDINALS = {1: "1st", 2: "2nd", 3: "3rd"}


def new_at_level(
    character_class: str, old_level: int, new_level: int, *, path: str | None = None
) -> str:
    """What a level-up unlocks, in a short sentence (empty when nothing new to report)."""
    from dndllm26.game.spell_lists import level_news

    gained: list[str] = level_news(magic_class(character_class, path), old_level, new_level)
    for action_id in CLASSES.get(character_class, {}).get("actions", []):
        definition = COMBAT_ACTIONS.get(action_id, {})
        unlock = int(definition.get("min_level") or 1)
        if old_level < unlock <= new_level:
            gained.append(str(definition["label"]))
    magic = magic_class(character_class, path)
    before = spell_slots(magic, old_level)
    after = spell_slots(magic, new_level)
    for level in sorted(set(after) - set(before), key=int):
        gained.append(f"{_ORDINALS.get(int(level), f'{level}th')}-level spell slots")
    if character_class in EXTRA_ATTACK and old_level < 5 <= new_level:
        gained.append("Extra Attack")
    if character_class == "Rogue" and old_level < 5 <= new_level:
        gained.append("Uncanny Dodge")
    if character_class == "Monk" and old_level < 5 <= new_level:
        gained.append("Stunning Strike")
    if character_class == "Cleric" and old_level < 5 <= new_level:
        gained.append("Destroy Undead")
    if character_class == "Warlock" and old_level < 2 <= new_level:
        gained.append("Agonizing Blast (Charisma added to Eldritch Blast damage)")
    if character_class == "Monk" and old_level < 6 <= new_level:
        gained.append("Empowered Strikes (your blows count as magical)")
    if character_class == "Paladin" and old_level < 10 <= new_level:
        gained.append("Aura of Courage (the party can't be frightened while you stand)")
    if character_class == "Rogue" and old_level < 7 <= new_level:
        gained.append("Reliable Talent (a d20 below 10 counts as 10 on trained skill checks)")
    if character_class == "Barbarian" and old_level < 7 <= new_level:
        gained.append("Feral Instinct (initiative rolled twice, keeping the better)")
    if character_class == "Bard" and old_level < 5 <= new_level:
        gained.append("Font of Inspiration (Bardic Inspiration returns on a short rest)")
    gained += _past_ten(character_class, old_level, new_level)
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


def _past_ten(character_class: str, old_level: int, new_level: int) -> list[str]:
    """What levels 11 to 20 bring beyond spell slots."""
    from dndllm26.game.spell_lists import CANTRIPS_KNOWN

    def reached(level: int) -> bool:
        return old_level < level <= new_level

    gained = []
    if character_class == "Fighter" and reached(11):
        gained.append("Extra Attack (three swings)")
    if character_class == "Fighter" and reached(20):
        gained.append("Extra Attack (four swings)")
    if character_class in CANTRIPS_KNOWN and (reached(5) or reached(11) or reached(17)):
        gained.append("stronger cantrips (another damage die)")
    if character_class == "Monk" and reached(11):
        gained.append("Martial Arts d10")
    if character_class == "Monk" and reached(17):
        gained.append("Martial Arts d12")
    if character_class == "Barbarian" and reached(16):
        gained.append("Rage damage +4")
    if character_class == "Barbarian" and (reached(13) or reached(17)):
        gained.append("Brutal Critical (another weapon die on a critical hit)")
    if character_class in CAPSTONES and reached(MAX_LEVEL):
        gained.append(CAPSTONES[character_class][0])
    return gained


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


def finish_quest(session: Session, campaign: Campaign, quest: Quest) -> None:
    """Mark a quest complete and award its milestone once. Does not commit."""
    from dndllm26.game.deeds import award_deeds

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
    award_deeds(session, campaign.id or 0)


def abandon_quest(session: Session, campaign_id: int, quest_id: int) -> dict[str, object]:
    """The player gives up on a quest: it is marked failed and earns nothing."""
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
    session.commit()
    return {"id": quest.id, "title": quest.title, "status": quest.status}


def complete_quest(session: Session, campaign_id: int, quest_id: int) -> dict[str, object]:
    campaign = playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    quest = session.get(Quest, quest_id)
    if not quest or quest.campaign_id != campaign_id:
        raise NotFoundError("Quest not found.")
    if quest.status != "active":
        raise ConflictError("Only an active quest can be completed.")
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
