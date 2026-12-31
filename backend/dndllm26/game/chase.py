"""Chases, by the Dungeon Master's Guide: somebody runs, and somebody runs after them.

Both sides Dash as often as 3 and their Constitution modifier; after that every Dash takes a DC 10 Constitution save,
or it costs a level of exhaustion. The road does its part: half the time there's something in the way. It's over when
one has the other by the collar, or when they're out of sight.

It begins where a fight ends: a foe gets away and the hero goes after them, or the hero gets away and isn't let go."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Combatant, Encounter, Turn
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.evening.common import hero_of, keep, latest

EVENT = "chase"
OVER = "chase_over"
LOST, SAFE = 240, 200  # feet: this far ahead, and nobody sees them any more
ROUNDS = 12
GRAB = 5
TIRED_DC = 10
CUT_DC, FRIEND_DC, SHOUT_DC, DROP_DC = 13, 13, 13, 12
CUTS = ("Athletics", "Acrobatics", "Survival")
HIDE_FROM = 60  # feet of lead before there's a corner to get behind

# What doesn't run at 30 feet, by the statistics of the rules.
SPEED: dict[str, int] = {
    **dict.fromkeys(("zombie", "ogre_zombie", "gelatinous_cube", "ochre_jelly", "black_pudding", "awakened_shrub", "awakened_tree", "mummy",
                     "violet_fungus", "gray_ooze", "shambling_mound", "crocodile", "mimic", "lemure"), 20),
    **dict.fromkeys(("wolf", "ogre", "ettin", "hill_giant", "stone_giant", "frost_giant", "fire_giant", "cloud_giant", "minotaur", "brown_bear",
                     "polar_bear", "tiger", "boar", "giant_boar", "owlbear", "mastiff", "jackal", "satyr", "blink_dog", "death_dog", "rhinoceros",
                     "elephant", "giant_wolf_spider", "goat", "giant_goat", "giant_weasel", "mule", "pony", "draft_horse", "bulette", "goblin_boss"), 40),
    **dict.fromkeys(("dire_wolf", "worg", "winter_wolf", "hell_hound", "lion", "panther", "hyena", "giant_hyena", "deer", "elk", "camel",
                     "centaur", "mammoth", "triceratops", "storm_giant", "axe_beak", "tyrannosaurus_rex"), 50),
    **dict.fromkeys(("riding_horse", "warhorse", "warhorse_skeleton", "allosaurus", "giant_elk", "unicorn"), 60),
}  # fmt: skip
# Whoever flies, swims, digs or walks through walls isn't run down on foot.
_NOT_ON_FOOT = frozenset(
    """bat giant_bat blood_hawk hawk eagle giant_eagle owl giant_owl raven pteranodon vulture giant_vulture giant_wasp stirge harpy griffon
    hippogriff pegasus manticore chimera wyvern roc insect_swarm swarm_of_bats swarm_of_ravens specter ghost wraith shadow will_o_wisp vampire
    flying_sword flying_snake imp quasit sprite pseudodragon gargoyle vrock nightmare erinyes balor pit_fiend couatl deva planetar solar
    air_elemental invisible_stalker djinni efreeti steam_mephit dust_mephit ice_mephit magma_mephit piranha swarm_of_piranhas reef_shark hunter_shark
    giant_shark killer_whale giant_seahorse plesiosaurus merfolk aboleth kraken ankheg purple_worm xorn earth_elemental darkmantle cloaker
    phase_spider water_elemental archelon dragon_turtle remorhaz rug_of_smothering crawling_claws fire_elemental green_hag night_hag""".split()
)


@dataclass(frozen=True)
class Hurdle:
    """Something in the way: two ways to take it, or lose ten feet going round."""

    what: str
    first: tuple[str, str, int]  # skill, what the button says, DC
    second: tuple[str, str, int]
    hurts: str = ""


STREETS = (
    Hurdle("A cart backs out of a gateway, sideways", ("Athletics", "Over it", 10), ("Acrobatics", "Under it", 12)),
    Hurdle("A crowd is watching a juggler, and nobody looks round", ("Athletics", "Shoulder through", 12), ("Intimidation", "Make them move", 10)),
    Hurdle("Washing lines, with a whole family's clothes on them", ("Acrobatics", "Duck and weave", 10), ("Sleight of Hand", "Pull the right peg", 12)),
    Hurdle("Stairs: wet ones, and a great many", ("Acrobatics", "Four at a time", 12), ("Athletics", "Down the banister", 10), "1d4"),
    Hurdle("A big dog has decided to come along, by the trouser leg", ("Animal Handling", "Talk to it", 10), ("Athletics", "Take it with you", 12)),
    Hurdle("The alley forks, and there's nobody to ask", ("Perception", "Listen for boots", 10), ("Investigation", "Look at the mud", 12)),
    Hurdle("Two men are carrying a pane of glass", ("Acrobatics", "Slide under", 12), ("Deception", "Shout “Fire!”", 10), "1d4"),
    Hurdle("A stall with eggs, and a stallholder with a broom", ("Acrobatics", "Around the eggs", 10), ("Persuasion", "“Sorry! Sorry!”", 12)),
    Hurdle("A wall, and it's higher than it looked", ("Athletics", "Up and over", 12), ("Investigation", "There's a gate somewhere", 10)),
    Hurdle("A funeral comes the other way, slowly", ("Religion", "Bow, and slip through", 10), ("Acrobatics", "Along the wall", 12)),
    Hurdle("Geese", ("Animal Handling", "Be a bigger goose", 12), ("Athletics", "Run faster than geese", 12), "1d4"),
    Hurdle("Two of the watch would like to know why you're running", ("Persuasion", "Tell them", 12), ("Deception", "Tell them something", 12)),
    Hurdle("Up on the roofs, and this one isn't as sound as it looked", ("Acrobatics", "Light on your feet", 12), ("Perception", "Find the beam", 10), "1d6"),
    Hurdle("The street ends at the water, and there are boats", ("Acrobatics", "From boat to boat", 12), ("Athletics", "Swim it", 12)),
    Hurdle("A brewer's cellar, with the hatch open", ("Perception", "See it in time", 10), ("Athletics", "Jump it", 10), "1d6"),
)  # fmt: skip
COUNTRY = (
    Hurdle("A fallen tree, at the height of your chest", ("Athletics", "Vault it", 10), ("Acrobatics", "Roll under", 12)),
    Hurdle("Brambles, as far as you can see", ("Survival", "There's a deer path", 10), ("Athletics", "Straight through", 12), "1d4"),
    Hurdle("A stream that's faster than it looks", ("Athletics", "Wade it", 12), ("Acrobatics", "From stone to stone", 10)),
    Hurdle("The ground turns to mud, and holds on to your boots", ("Survival", "Follow the rushes", 10), ("Athletics", "Pull", 12)),
    Hurdle("A slope of loose stones", ("Acrobatics", "Ride it down", 12), ("Athletics", "Dig your heels in", 10), "1d6"),
    Hurdle("A wild sow, and six little ones", ("Animal Handling", "Slowly, slowly", 12), ("Stealth", "She hasn't seen you", 10), "1d6"),
    Hurdle("Mist lies in the hollow like milk in a bowl", ("Perception", "Listen", 10), ("Survival", "Keep the wind on one cheek", 12)),
    Hurdle("Somebody has just stepped on a wasps' nest", ("Athletics", "Run", 10), ("Nature", "Upwind, and don't flap", 12), "1d4"),
    Hurdle("A herd of deer breaks across the path", ("Animal Handling", "Run with them", 12), ("Acrobatics", "Through the gap", 12)),
    Hurdle("A gully, with a log across it", ("Acrobatics", "Over the log", 10), ("Athletics", "Jump it", 12), "1d6"),
    Hurdle("Branches, all of them at the height of your eyes", ("Perception", "Look where you're going", 10), ("Acrobatics", "Low, and fast", 12), "1d4"),
    Hurdle("Somebody sets snares here", ("Survival", "Think like a poacher", 10), ("Perception", "See the wire", 12)),
    Hurdle("Nettles, as high as your chin", ("Nature", "Dock leaves, and a way round", 10), ("Athletics", "It's only pain", 10), "1d4"),
    Hurdle("A charcoal burner steps out of his hut, with questions", ("Persuasion", "“Which way?”", 10), ("Acrobatics", "Round him", 10)),
)  # fmt: skip
_STUMBLES = {
    "town": ("{who} runs into a man with a tray of pies", "{who} takes a wrong turn, and has to come back", "{who} goes down on wet stones, and up again",
             "{who} gets a bucket of slops from an upstairs window", "a gate that {who} counted on is shut"),
    "wild": ("{who} goes into a rabbit hole to the knee", "{who} gets a branch in the face", "{who} slides down a bank and has to climb it again",
             "a bramble has {who} by the coat", "{who} stops, looks left, looks right, and picks wrong"),
}  # fmt: skip


# --- The one that is going on --------------------------------------------------------------------------


def _state(session: Session, campaign_id: int) -> dict[str, Any]:
    return latest(session, campaign_id, EVENT)


def _put(session: Session, campaign_id: int, state: dict[str, Any]) -> None:
    keep(session, campaign_id, EVENT, state, alone=True)


def on_foot(key: str) -> bool:
    from dndllm26.game.monsters import kind_of

    return key not in _NOT_ON_FOOT and not ("dragon" in key and "kobold" not in key) and kind_of(key) != "ooze"  # fmt: skip


def speed_of(key: str) -> int:
    return SPEED.get(key, 30)


def _pace(hero: Character) -> int:
    """Walking speed, less 5 feet for a level of exhaustion."""
    from dndllm26.game.armor import speed_for
    from dndllm26.game.exhaustion import exhaustion_level

    return max(0, speed_for(hero) - 5 * exhaustion_level(hero))


STEEDS = {"riding horse": 60, "warhorse": 60, "camel": 50, "draft horse": 40, "pony": 40, "mule": 40, "elephant": 40}  # fmt: skip
STEED_BREATH = 5


def _steed(hero: Character) -> str:
    """The fastest thing with four legs that the hero has brought along."""
    from dndllm26.game.treasury import carried

    return max(
        (name for name, _count in carried(hero) if name in STEEDS), key=lambda one: STEEDS[one], default=""
    )  # fmt: skip


def _stride(state: dict[str, Any], hero: Character) -> int:
    return STEEDS[state["steed"]] if state.get("steed") else _pace(hero)


def _breath(constitution: int) -> int:
    return max(1, 3 + constitution)


def after_the_fight(session: Session, encounter: Encounter) -> None:
    """Somebody may be getting away. No commit."""
    from dndllm26.game.combat import enemy_key
    from dndllm26.game.delves import run as delves
    from dndllm26.game.ships.voyage import aboard

    campaign_id = encounter.campaign_id
    if encounter.name.startswith("The pit: ") or delves.inside(session, campaign_id):
        return
    if aboard(session, campaign_id):
        return  # there's nowhere to run to
    hero = hero_of(session, campaign_id)
    if hero is None or hero.current_hp <= 0:
        return
    foes = [
        one for one in session.exec(
            select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "enemy")
        ).all() if on_foot(enemy_key(one))
    ]  # fmt: skip
    if encounter.status == "victory":
        ran = [one for one in foes if json.loads(one.resources_json or "{}").get("fled")]
        if ran:
            _offer(session, campaign_id, encounter, "hunter", [max(ran, key=lambda one: (one.max_hp, -int(one.id or 0)))])  # fmt: skip
    elif encounter.status == "fled":
        up = [one for one in foes if not one.defeated and one.current_hp > 0]
        if up and _after_the_hero(session, campaign_id, up):
            _offer(session, campaign_id, encounter, "quarry", up)


def _after_the_hero(session: Session, campaign_id: int, up: list[Combatant]) -> bool:
    """Whether they come after a hero who runs: somebody with a grudge always does, and others 1 time in 3."""
    from dndllm26.game import nemesis

    grudge = nemesis.current(session, campaign_id)
    if grudge and any(one.name == grudge.name for one in up):
        return True
    return roll_formula("1d6").total <= 2


def _offer(session: Session, campaign_id: int, encounter: Encounter, mode: str, runners: list[Combatant]) -> None:  # fmt: skip
    from dndllm26.game.bosses import foe_save_bonus
    from dndllm26.game.combat import enemy_key
    from dndllm26.game.evening.common import among_people

    # The fastest of them sets the pace.
    front = max(runners, key=lambda one: (speed_of(enemy_key(one)), one.max_hp))
    con = foe_save_bonus(front, "constitution")
    _put(session, campaign_id, {
        "stage": "offer" if mode == "hunter" else "run", "mode": mode, "fight": encounter.id, "ground": "town" if among_people(session, campaign_id) else "wild",
        "who": front.name, "called": _called(front.name), "key": enemy_key(front), "hp": front.current_hp, "max_hp": front.max_hp, "ac": front.armor_class, "speed": speed_of(enemy_key(front)),
        "con": con, "breath": _breath(min(5, con)), "tired": 0, "dex": foe_save_bonus(front, "dexterity"), "sees": 10 + foe_save_bonus(front, "wisdom"),
        "gap": (60 if mode == "hunter" else 30) + 10 * roll_formula("1d6").total, "round": 1, "spent": 0, "helped": [], "hurdle": None, "seen": [], "log": [],
        "pack": [{"key": enemy_key(one), "name": one.name, "hp": one.current_hp} for one in runners],
    })  # fmt: skip


def from_the_law(session: Session, campaign_id: int, key: str, count: int) -> None:
    """The watch, right behind somebody with a sack (crime/trade.py). No commit."""
    from dndllm26.game.combat import ENEMIES
    from dndllm26.game.evening.common import among_people

    foe = ENEMIES[key]
    saves = foe.get("saves") or (0, 1, 1, 0, 1, 0)
    name = str(foe["name"])
    names = [name] if count == 1 else [f"{name} {number + 1}" for number in range(count)]
    _put(session, campaign_id, {
        "stage": "run", "mode": "quarry", "fight": 0, "ground": "town" if among_people(session, campaign_id) else "wild",
        "who": names[0], "called": "the watch", "key": key, "hp": int(foe["hp"]), "max_hp": int(foe["hp"]), "ac": int(foe["ac"]), "speed": speed_of(key),
        "con": saves[2], "breath": _breath(min(5, saves[2])), "tired": 0, "dex": saves[1], "sees": 10 + saves[4], "gap": 30 + 10 * roll_formula("1d6").total,
        "round": 1, "spent": 0, "helped": [], "hurdle": None, "seen": [], "log": [],
        "pack": [{"key": key, "name": one, "hp": int(foe["hp"])} for one in names],
    })  # fmt: skip


def pressing(session: Session, campaign_id: int) -> str:
    """Why the story can't go on just now, or ''."""
    state = _state(session, campaign_id)
    if state.get("stage") == "run" and state["mode"] == "quarry":
        return f"{_up(state['called'])} is right behind you. Run, hide, or turn and fight."
    return ""


def let_go(session: Session, campaign_id: int) -> None:
    """The hero does something else: whoever ran is gone. No commit."""
    state = _state(session, campaign_id)
    if state.get("stage") in {"offer", "run"}:
        _put(session, campaign_id, {"stage": "over"})


# --- A round of it --------------------------------------------------------------------------------------


def _twice(hero: Character) -> str:
    """Who can Dash with a bonus action, too."""
    if hero.character_class == "Rogue" and hero.level >= 2:
        return "Cunning Action"
    return "Step of the Wind" if hero.character_class == "Monk" and hero.level >= 2 else ""


RANGES = {
    "shortbow": (80, 320), "longbow": (150, 600), "light crossbow": (80, 320), "heavy crossbow": (100, 400), "hand crossbow": (30, 120), "sling": (30, 120),
    "dart": (20, 60), "pistol": (30, 90), "musket": (40, 120), "dagger": (20, 60), "handaxe": (20, 60), "javelin": (30, 120), "light hammer": (20, 60),
    "spear": (20, 60), "trident": (20, 60),
}  # fmt: skip
_RAYS = {"eldritch_blast": (10, 120), "fire_bolt": (10, 120), "ray_of_frost": (8, 60)}


def _shots(hero: Character) -> list[tuple[str, int, str, tuple[int, int]]]:
    """What the hero can throw, loose or cast after somebody: (name, to hit, dice, range)."""
    from dndllm26.game.casting import spell_numbers
    from dndllm26.game.catalog import proficiency_bonus
    from dndllm26.game.exhaustion import exhaustion_penalty
    from dndllm26.game.scores import modifier
    from dndllm26.game.spell_lists import spells_of
    from dndllm26.game.treasury import base_name, carried, identify
    from dndllm26.game.weapons import WEAPON_DICE, proficient_with

    prof, tired = proficiency_bonus(hero.level), exhaustion_penalty(hero)
    found = []
    for name, _count in carried(hero):
        base = base_name(name)
        if base not in RANGES:
            continue
        item = identify(name)
        plus = item.plus if item and item.kind == "weapon" else 0
        lift = max(modifier(hero, "dexterity"), modifier(hero, "strength") if base not in {"shortbow", "longbow", "sling", "light crossbow", "heavy crossbow", "hand crossbow", "pistol", "musket"} else -9)  # fmt: skip
        hit = lift + plus + (prof if proficient_with(hero, base) else 0) - tired
        found.append((name, hit, f"{WEAPON_DICE[base]}{lift + plus:+d}", RANGES[base]))
    known = spells_of(hero)
    for name, (die, far) in _RAYS.items():
        if name in known:
            many = 1 + (hero.level >= 5) + (hero.level >= 11) + (hero.level >= 17)
            found.append(
                (
                    name.replace("_", " "),
                    spell_numbers(hero)[0] - tired,
                    f"{many}d{die}",
                    (far, far),
                )
            )
    return found


def _best_shot(hero: Character, gap: int) -> tuple[str, int, str, bool] | None:
    """(name, to hit, dice, whether it's a long shot) at this distance."""
    in_reach = [
        (name, hit, dice, gap > far[0]) for name, hit, dice, far in _shots(hero) if gap <= far[1]
    ]
    return max(in_reach, key=lambda one: (not one[3], one[1] + _mean(one[2])), default=None)


def _mean(formula: str) -> float:
    import re

    found = re.match(r"(\d+)d(\d+)([+-]\d+)?$", formula)
    return int(found[1]) * (int(found[2]) + 1) / 2 + int(found[3] or 0) if found else 0


def _friends(session: Session, campaign_id: int, state: dict[str, Any]) -> list[Character]:
    return [
        one for one in session.exec(
            select(Character).where(Character.campaign_id == campaign_id, Character.role == "companion")
        ).all() if one.current_hp > 0 and one.id not in state["helped"]
    ]  # fmt: skip


def go(
    session: Session, campaign_id: int, do: str, *, who: int = 0, dice: RandomSource | None = None
) -> dict[str, Any]:
    """One move in a chase: start, first or second or round (a hurdle), dash, twice, cut, shoot, friend, shout, drop, hide, stand, stop."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id, running=True)
    if active_encounter(session, campaign_id):
        raise ConflictError("There's a fight on.")
    state, hero = _state(session, campaign_id), hero_of(session, campaign_id)
    if state.get("stage") not in {"offer", "run"} or hero is None:
        raise ConflictError("There's nobody to run after.")
    if do not in _open(session, campaign_id, state, hero):
        raise ValidationError("That can't be done just now.")
    if do == "start":
        state["stage"] = "run"
        _say(state, f"{state['called']} has {state['gap']} feet of a start. Go!")
    elif do == "stop":
        return _ends(
            session, campaign_id, state, "given up", f"{hero.name} lets {state['called']} run."
        )
    elif do == "stand":
        return _ends(
            session, campaign_id, state, "caught", f"{hero.name} stops running, and turns round."
        )
    elif state["hurdle"] is not None and do in {"first", "second", "round"}:
        if over := _takes(session, campaign_id, state, hero, do, dice):
            return over
    elif over := _runs(session, campaign_id, state, hero, do, who, dice):
        return over
    _put(session, campaign_id, state)
    session.commit()
    return view(session, campaign_id) or {}


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


def _called(name: str) -> str:
    """Vessa is Vessa, and "Bandit 2" is the bandit."""
    import re

    from dndllm26.game.foes_at_large import _named

    return name if _named(name) else f"the {re.sub(r' [0-9]+$', '', name).casefold()}"


def _say(state: dict[str, Any], line: str) -> None:
    state["log"] = [*state["log"], _up(line)][-14:]


def _farther(state: dict[str, Any], feet: int) -> None:
    """What the hero loses, whichever of the two they are."""
    state["gap"] = max(0, state["gap"] + (feet if state["mode"] == "hunter" else -feet))


def _table(state: dict[str, Any]) -> tuple[Hurdle, ...]:
    return STREETS if state["ground"] == "town" else COUNTRY


def _takes(session: Session, campaign_id: int, state: dict[str, Any], hero: Character, do: str, dice: RandomSource | None) -> dict[str, Any] | None:  # fmt: skip
    """What's in the way, before anything else."""
    from dndllm26.game.plain_checks import skill_check

    hurdle = _table(state)[state["hurdle"]]
    state["hurdle"] = None
    if do == "round":
        _farther(state, 10)
        _say(state, f"{hurdle.what}. {hero.name} goes round: 10 feet lost.")
    else:
        skill, _label, dc = hurdle.first if do == "first" else hurdle.second
        total, _natural, shown = skill_check(hero, skill, dice)
        if total >= dc:
            _say(state, f"{hurdle.what}. {shown} against {dc}: clean through.")
        else:
            _farther(state, 25)
            said = f"{hurdle.what}. {shown} against {dc}: 25 feet lost"
            if hurdle.hurts:
                hurt = min(roll_formula(hurdle.hurts, random_source=dice).total, max(0, hero.current_hp - 1))  # fmt: skip
                hero.current_hp -= hurt
                session.add(hero)
                said += f", and {hurt} damage"
            _say(state, f"{said}.")
    return _settled(session, campaign_id, state, hero)


def _dashes(session: Session, state: dict[str, Any], hero: Character, times: int, dice: RandomSource | None) -> str:  # fmt: skip
    """Breath for so many Dashes, or a Constitution save for each one more."""
    from dndllm26.game.exhaustion import add_exhaustion
    from dndllm26.game.saves import story_save
    from dndllm26.game.scores import modifier

    said = ""
    if steed := state.get("steed"):
        state["spent"] += times
        if state["spent"] > STEED_BREATH:
            state["steed"], state["spent"] = "", 0
            state["blown"] = True
            return f" The {steed} is blown, and stops. On foot, then."
        return ""
    for _time in range(times):
        state["spent"] += 1
        if state["spent"] <= _breath(modifier(hero, "constitution")):
            continue
        total, _why = story_save(hero, [hero], "constitution", "exhaustion", dice)
        if total >= TIRED_DC:
            said += f" Lungs burning, but the legs go on (Constitution save {total})."
        else:
            level = add_exhaustion(session, hero, cause="a chase")
            said += f" The legs are going (Constitution save {total} against {TIRED_DC}): exhaustion, level {level}."
    return said


def _runs(session: Session, campaign_id: int, state: dict[str, Any], hero: Character, do: str, who: int, dice: RandomSource | None) -> dict[str, Any] | None:  # fmt: skip
    """The hero's move, the other's, and whatever comes next on this road."""
    from dndllm26.game.plain_checks import skill_check

    hunter, pace, gain = state["mode"] == "hunter", _stride(state, hero), 0
    name, them = hero.name, state["called"]
    if do in {"dash", "twice"}:
        gain = pace * (2 if do == "dash" else 3)
        said = f"{name} {'rides' if state.get('steed') else 'runs like the wind' if do == 'twice' else 'runs'}: {gain} feet."
        said += _dashes(session, state, hero, 1 if do == "dash" else 2, dice)
    elif do == "cut":
        skill = _best(hero, CUTS)
        total, _natural, shown = skill_check(hero, skill, dice)
        gain = 2 * pace + 30 if total >= CUT_DC else pace
        said = (
            f"{name} takes the short way ({shown} against {CUT_DC}), and it is one: {gain} feet."
            if total >= CUT_DC else f"{name} takes the short way ({shown} against {CUT_DC}). It isn't. Only {gain} feet."
        )  # fmt: skip
        said += _dashes(session, state, hero, 1, dice)
    elif do == "mount":
        state["steed"], gain = _steed(hero), pace // 2
        state["spent"] = 0  # fresh legs, and four of them
        said = f"{name} is up on the {state['steed']}, and it wants to run."
    elif do == "shoot":
        shot = _best_shot(hero, state["gap"])
        assert shot is not None
        gain, said = pace, _looses(state, hero, shot, dice)
    elif do == "friend":
        friend = next((one for one in _friends(session, campaign_id, state) if one.id == who), None)
        if friend is None:
            raise ValidationError("They can't help just now.")
        state["helped"] = [*state["helped"], friend.id]
        skill = _best(friend, ("Athletics", "Survival", "Stealth", "Acrobatics"))
        total, _natural, shown = skill_check(friend, skill, dice)
        gain = 2 * pace + (40 if total >= FRIEND_DC else 0)
        said = f"{friend.name} {'goes round the other side' if hunter else 'draws them off'} ({shown} against {FRIEND_DC}): "
        said += "40 feet better." if total >= FRIEND_DC else "it was the wrong side."
        said += _dashes(session, state, hero, 1, dice)
    elif do == "shout":
        state["shouted"] = True  # people look up once
        total, _natural, shown = skill_check(
            hero, _best(hero, ("Persuasion", "Intimidation")), dice
        )
        gain = pace + (60 if total >= SHOUT_DC else 0)
        said = f"“Stop, thief!” ({shown} against {SHOUT_DC}.) " + (
            f"Somebody sticks out a foot, and {them} goes flying." if total >= SHOUT_DC else "People look at each other."
        )  # fmt: skip
    elif do == "drop":
        total, _natural, shown = skill_check(hero, _best(hero, ("Sleight of Hand", "Athletics")), dice)  # fmt: skip
        gain = pace + (60 if total >= DROP_DC else 0)
        said = f"{name} brings down whatever stands beside the way ({shown} against {DROP_DC}): " + (
            f"{them} goes over it, head first." if total >= DROP_DC else f"{them} jumps it."
        )  # fmt: skip
    else:  # hide
        total, _natural, shown = skill_check(hero, "Stealth", dice)
        if total >= state["sees"]:
            _say(state, f"{name} is round a corner and into a doorway ({shown} against {state['sees']}).")  # fmt: skip
            return _ends(session, campaign_id, state, "escaped", f"{them} runs past, and the steps grow faint. {name} breathes out.")  # fmt: skip
        gain, said = (
            0,
            f"{name} looks for somewhere to hide ({shown} against {state['sees']}): {them} has seen it.",
        )
    state["gap"] = state["gap"] - gain if hunter else state["gap"] + gain
    _say(state, said)
    if state["hp"] <= 0:
        return _ends(session, campaign_id, state, "brought down", f"{them} goes down, slides, and lies still.")  # fmt: skip
    if hunter and state["gap"] <= GRAB:
        return _settled(session, campaign_id, state, hero)
    theirs = _their_run(state, dice)
    state["gap"] = max(0, state["gap"] + theirs if hunter else state["gap"] - theirs)
    state["round"] += 1
    if over := _settled(session, campaign_id, state, hero):
        return over
    if roll_formula("1d20", random_source=dice).total <= 10:
        fresh = [index for index in range(len(_table(state))) if index not in state["seen"]]
        state["hurdle"] = fresh[_pick(len(fresh), dice)] if fresh else None
        state["seen"] = [*state["seen"], state["hurdle"]]
    return None


def _pick(count: int, dice: RandomSource | None) -> int:
    return (dice or random).randint(1, count) - 1


def _best(character: Character, skills: tuple[str, ...]) -> str:
    from dndllm26.game.skills import skill_bonus

    return max(skills, key=lambda one: skill_bonus(character, one))


def _looses(state: dict[str, Any], hero: Character, shot: tuple[str, int, str, bool], dice: RandomSource | None) -> str:  # fmt: skip
    """An arrow, a spell or an axe, on the run: at the long range, two dice and the worse of them."""
    name, hit, damage, far = shot
    rolls = [roll_formula("1d20", random_source=dice).total for _die in range(2 if far else 1)]
    natural = min(rolls)
    shown = f"{natural} {'+' if hit >= 0 else '−'} {abs(hit)} = {natural + hit} against AC {state['ac']}{', at long range' if far else ''}"  # fmt: skip
    if natural != 20 and (natural == 1 or natural + hit < state["ac"]):
        return f"{hero.name} stops for a moment: {name}, {shown}. It misses {state['called']}."
    hurt = max(1, roll_formula(damage, random_source=dice).total)
    if natural == 20:
        hurt += max(0, roll_formula(damage.split("+")[0].split("-")[0], random_source=dice).total)
    state["hp"] -= hurt
    return f"{hero.name} stops for a moment: {name}, {shown}. It hits {state['called']} for {hurt}."


def _their_run(state: dict[str, Any], dice: RandomSource | None) -> int:
    """How far the other one gets, with a road of their own."""
    speed, who = max(5, state["speed"] - 5 * state["tired"]), state["called"]
    if state["breath"] > 0:
        state["breath"] -= 1
        feet, said = 2 * speed, f"{who} runs {2 * speed} feet"
    else:
        total = roll_formula("1d20", random_source=dice).total + state["con"] - 2 * state["tired"]
        feet = 2 * speed
        if total >= TIRED_DC:
            said = f"{who} is gasping, and still runs {feet} feet"
        else:
            state["tired"] += 1
            said = f"{who} is stumbling with tiredness: {feet} feet, and slower from now on"
    if roll_formula("1d20", random_source=dice).total <= 10:
        total = roll_formula("1d20", random_source=dice).total + state["dex"] - 2 * state["tired"]
        if total < 11:
            line = _STUMBLES[state["ground"]][_pick(len(_STUMBLES["town"]), dice)].format(who=who)
            feet = max(0, feet - 25)
            said += f"; {line}: 25 feet less"
        elif total >= 17:
            feet += 20
            said += "; and there was a gap that nobody else would have seen: 20 feet more"
    _say(state, f"{said}.")
    return feet


# --- How it ends ----------------------------------------------------------------------------------------


def _settled(session: Session, campaign_id: int, state: dict[str, Any], hero: Character) -> dict[str, Any] | None:  # fmt: skip
    them, gap = state["called"], state["gap"]
    if hero.current_hp <= 0:  # the sixth level of exhaustion
        return _ends(session, campaign_id, state, "dropped", f"{hero.name} falls, and doesn't get up.")  # fmt: skip
    if state["mode"] == "hunter":
        if gap <= GRAB:
            return _ends(session, campaign_id, state, "caught", f"{hero.name} has {them} by the collar.")  # fmt: skip
        if gap >= LOST or state["round"] > ROUNDS:
            return _ends(session, campaign_id, state, "lost", f"{them} is gone. {hero.name} stands there with both hands on both knees.")  # fmt: skip
        return None
    if gap <= GRAB:
        return _ends(session, campaign_id, state, "caught", f"{them} has caught up.")
    if gap >= SAFE or state["round"] > ROUNDS:
        return _ends(session, campaign_id, state, "escaped", f"{them} is out of sight, and the shouting stops. {hero.name} has got away.")  # fmt: skip
    return None


def _ends(session: Session, campaign_id: int, state: dict[str, Any], how: str, line: str) -> dict[str, Any]:  # fmt: skip
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.deeds import award_deeds

    _say(state, line)
    _tell(session, campaign_id, state, line)
    keep(session, campaign_id, OVER, {"how": how, "mode": state["mode"], "who": state["who"], "rounds": state["round"], "fight": state["fight"]})  # fmt: skip
    log = state["log"]
    _put(session, campaign_id, {"stage": "over"})
    fight = None
    if how == "caught":
        pack = state["pack"] if state["mode"] == "quarry" else [{"key": state["key"], "name": state["who"], "hp": state["hp"]}]  # fmt: skip
        opening: list[str] = []
        fight = start_encounter(session, campaign_id, [one["key"] for one in pack], [one["name"] for one in pack], opening, picked=True)  # fmt: skip
        _as_they_were(session, fight, pack)
        if opening:
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=" ".join(opening)))
        _not_gone(session, state)
    elif how == "brought down":
        _dead(session, campaign_id, state)
    from dndllm26.game.crime.trade import after_the_chase

    after_the_chase(session, campaign_id, how, fight)
    award_deeds(session, campaign_id)
    session.commit()
    return {"over": how, "log": log, "fight": bool(fight)}


def _tell(session: Session, campaign_id: int, state: dict[str, Any], line: str) -> None:
    """For the story: how long it was, what was in the way, and how it ended. The numbers stay on the card."""
    said = _up(line)
    if state["stage"] == "run" and state["round"] > 1:
        met = [_table(state)[index].what for index in state["seen"] if index is not None]
        way = "; ".join(one[:1].lower() + one[1:] for one in met)
        said = f"A chase, {state['round']} rounds of it{f' ({way})' if way else ''}. {_up(line)}"
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=said))


def _as_they_were(session: Session, fight: Encounter, pack: list[dict[str, Any]]) -> None:
    """The wounds that they ran with are still there."""
    left = list(pack)
    for foe in session.exec(
        select(Combatant).where(Combatant.encounter_id == fight.id, Combatant.side == "enemy")
    ).all():
        was = next((one for one in left if one["name"] == foe.name), None) or next(iter(left), None)
        if was is None:
            continue
        left.remove(was)
        foe.current_hp = max(1, min(foe.max_hp, int(was["hp"])))
        session.add(foe)


def _not_gone(session: Session, state: dict[str, Any]) -> None:
    """In the fight before, they aren't somebody who got away any more."""
    if state["mode"] != "hunter":
        return
    for foe in session.exec(
        select(Combatant).where(Combatant.encounter_id == state["fight"], Combatant.name == state["who"])
    ).all():  # fmt: skip
        sheet = json.loads(foe.resources_json or "{}")
        if sheet.pop("fled", None):
            sheet["caught_up"] = True
            foe.resources_json = json.dumps(sheet)
            session.add(foe)


def _dead(session: Session, campaign_id: int, state: dict[str, Any]) -> None:
    """Brought down on the run: they died in that fight after all, and what they had is there to take."""
    from dndllm26.game import loot, nemesis

    _not_gone(session, state)
    session.flush()
    events: list[str] = []
    loot.collect_loot(session, campaign_id, [state["key"]], events)
    fight = session.get(Encounter, state["fight"])
    if fight is not None:
        nemesis.after_the_fight(session, fight, events)
    if events:
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=" ".join(events)))


# --- Shown ----------------------------------------------------------------------------------------------


def _open(session: Session, campaign_id: int, state: dict[str, Any], hero: Character) -> dict[str, str]:  # fmt: skip
    """What can be done now, and what the button says about it."""
    from dndllm26.game.scores import modifier

    if state["stage"] == "offer":
        return {"start": "", "stop": ""}
    if state["hurdle"] is not None:
        hurdle = _table(state)[state["hurdle"]]
        return {
            "first": f"{hurdle.first[1]}|{hurdle.first[0]}, DC {hurdle.first[2]}",
            "second": f"{hurdle.second[1]}|{hurdle.second[0]}, DC {hurdle.second[2]}",
            "round": "Go round|10 feet lost, and no roll",
        }
    pace, riding = _stride(state, hero), state.get("steed", "")
    left = (STEED_BREATH if riding else _breath(modifier(hero, "constitution"))) - state["spent"]
    price = (
        f"{left} more before {f'the {riding} is blown' if riding else 'you are out of breath'}" if left > 0
        else f"and then the {riding} stops" if riding
        else f"out of breath: Constitution save, DC {TIRED_DC}, or exhaustion"
    )  # fmt: skip
    hunter, can = state["mode"] == "hunter", {}
    if pace > 0:
        can["dash"] = f"{'Ride' if riding else 'Run'}|{2 * pace} feet; {price}"
        if not riding and (name := _twice(hero)):
            can["twice"] = f"Run faster ({name})|{3 * pace} feet, and two Dashes' worth of breath"
        can["cut"] = f"Take a short cut|{_best(hero, CUTS)}, DC {CUT_DC}: {2 * pace + 30} feet, or only {pace}"  # fmt: skip
    if (
        state["ground"] == "wild"
        and not riding
        and not state.get("blown")
        and (steed := _steed(hero))
    ):
        can["mount"] = (
            f"Get on the {steed}|{pace // 2} feet this round, and then {2 * STEEDS[steed]} at a gallop"
        )
    if hunter and (shot := _best_shot(hero, state["gap"])):
        can["shoot"] = f"Let fly: {shot[0]}|{shot[1]:+d} to hit{', at long range' if shot[3] else ''}, and only {pace} feet"  # fmt: skip
    if _friends(session, campaign_id, state):
        can["friend"] = ""
    if hunter and state["ground"] == "town" and not state.get("shouted"):
        can["shout"] = f"“Stop, thief!”|{_best(hero, ('Persuasion', 'Intimidation'))}, DC {SHOUT_DC}: 60 feet better, or only {pace} feet"  # fmt: skip
    if not hunter:
        can["drop"] = f"Pull something down behind you|{_best(hero, ('Sleight of Hand', 'Athletics'))}, DC {DROP_DC}: 60 feet better, or only {pace} feet"  # fmt: skip
        if state["gap"] >= HIDE_FROM:
            can["hide"] = f"Hide|Stealth, DC {state['sees']}; if they see you, you've stood still"
    can["stop" if hunter else "stand"] = "Let them go|" if hunter else "Turn and fight|"
    return can


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    from dndllm26.game.combat import active_encounter

    state, hero = _state(session, campaign_id), hero_of(session, campaign_id)
    if state.get("stage") not in {"offer", "run"} or hero is None or active_encounter(session, campaign_id):  # fmt: skip
        return None
    can = _open(session, campaign_id, state, hero)
    choices = []
    for do, said in can.items():
        if do == "friend":
            for one in _friends(session, campaign_id, state):
                skill = _best(one, ("Athletics", "Survival", "Stealth", "Acrobatics"))
                choices.append({"do": do, "who": one.id, "label": f"Send {one.name.split()[0]} {'round the other side' if state['mode'] == 'hunter' else 'to draw them off'}",
                                "how": f"{skill}, DC {FRIEND_DC}, once: 40 feet better"})  # fmt: skip
            continue
        label, _bar, how = said.partition("|")
        choices.append({"do": do, "who": 0, "label": label or {"start": f"After {state['called']}!", "stop": "Let them go"}[do], "how": how})  # fmt: skip
    hurdle = _table(state)[state["hurdle"]].what if state["hurdle"] is not None else ""
    return {
        "stage": state["stage"], "mode": state["mode"], "who": state["called"], "key": state["key"], "gap": state["gap"], "far": LOST if state["mode"] == "hunter" else SAFE,
        "round": state["round"], "rounds": ROUNDS, "hp": state["hp"], "max_hp": state["max_hp"], "hurdle": hurdle, "choices": choices, "log": state["log"],
        "ground": state["ground"], "hero": hero.name, "klass": hero.character_class,
    }  # fmt: skip
