"""The fighting pit: one bout an evening, to the knock-out, for a purse and whatever the hero bets on it.

There's a board with twenty names on it. Whoever beats the lowest one that's still a match for them moves
up to the next, and whoever beats the last is the champion, and has a challenger once a week. Friends may
come along; then the other side brings friends too. The pit has one rule, and it's kept: nobody dies in it.
A hero who goes down loses the bet, and wakes up on a table in the back with 1 hit point and all their things.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Combatant, Encounter, GameEvent
from dndllm26.game.evening.common import (
    LATE,
    among_people,
    coins,
    every,
    hero_of,
    keep,
    tell,
)

BOUT, OVER, TITLE = "bout", "bout_over", "bout_title"
PREFIX = "The pit: "
BETS = (5, 10, 25, 50, 100, 250, 500, 1_000, 2_500, 5_000, 10_000)
# What a bet on oneself pays on top of the stake, in hundredths, by how the odds stand.
PAYS = {"Easy": 25, "Fair": 50, "Hard": 100, "Deadly": 200}
REST = 7  # days between two challengers


@dataclass(frozen=True)
class Fighter:
    kind: str
    name: str
    line: str  # how they come in
    purse: int


BOARD = (
    Fighter("commoner", "Pip Underhay", "Pip is the baker's boy. His mother is in the front row, and she's shouting advice.", 5),
    Fighter("bandit", "Twice-Round Tam", "Tam walks around the ring twice, waving, and trips on the second round.", 10),
    Fighter("guard", "Honest Corporal Bray", "The corporal folds his uniform over the rail. Tonight he's only Bray.", 15),
    Fighter("orc", "Old Grudge", "Old Grudge has lost here two hundred times and has never once been sorry.", 25),
    Fighter("thug", "Marta Threefingers", "Marta holds up her good hand to the crowd, and the crowd counts along.", 35),
    Fighter("pirate", "The Bosun", "The Bosun spits on the sand, rubs it in with his foot, and calls it swabbed.", 45),
    Fighter("tiger", "Duchess", "They open the far gate and stand well back. Duchess is a tiger, and she isn't in a hurry.", 60),
    Fighter("bandit_captain", "Captain Halloway", "Halloway bows to the ladies, the gentlemen, and the way out, in case.", 100),
    Fighter("berserker", "Red Ingrith", "Ingrith is screaming already. It turns out that she always does.", 125),
    Fighter("ogre", "Lump", "Lump has to duck under the lamps. Somebody has knitted him a scarf.", 150),
    Fighter("knight", "Sir Aldric Penhallow", "Sir Aldric salutes. He's here for the exercise, he says, and nobody laughs.", 200),
    Fighter("veteran", "Quiet Bette", "Bette was in three wars. She puts her pipe down on the rail, where she can find it again.", 225),
    Fighter("minotaur", "The Horns", "The gate doesn't open. The gate comes off.", 250),
    Fighter("guard_captain", "Captain Roe of the Night Watch", "Half the crowd boos, and the other half has paid its fines.", 350),
    Fighter("ettin", "Hob and Nob", "Hob wants to go left. Nob wants to go right. Both of them want you.", 400),
    Fighter("gladiator", "Valka the Unbowed", "Valka taps the sand twice with her spear, and it goes quiet to the last bench.", 700),
    Fighter("troll", "Mossback", "The buckets of water along the ring are for the torches. Nobody asks why there are so many.", 750),
    Fighter("stone_giant", "The Quarryman", "He comes in sitting down, through the wagon gate, and gets up in the ring. It takes a while.", 1_000),
    Fighter("fire_giant", "The Smith of Cinder Lane", "The front row moves to the second row. The second row doesn't mind at all.", 2_000),
    Fighter("storm_giant", "Thunder-on-the-Water", "The last name on the board. The lamps burn blue, and there's a smell of rain.", 5_000),
)  # fmt: skip
CHALLENGERS = (
    Fighter("gladiator", "Valka's Little Sister", "She's a head taller than Valka, and has come about the family name.", 300),
    Fighter("mage", "Professor Quillon", "He has brought a cushion, a book, and a very small wand.", 300),
    Fighter("pirate_captain", "Bloody Mary Tarn", "Her whole crew is in the stands, and all of them are singing.", 300),
    Fighter("chimera", "The Three Aunts", "One of them roars, one of them bleats, and the third is on fire.", 350),
    Fighter("giant_ape", "King of the Docks", "He's holding the anchor of a ship. The ship's owner is in the stands, weeping.", 400),
    Fighter("tyrannosaurus_rex", "Teeth", "Nobody knows who caught it, and nobody wants to be asked.", 400),
    Fighter("frost_giant", "Hrimgerd", "She has walked for nine days to get here, and she isn't tired.", 500),
    Fighter("hydra", "The Family", "It says one name on the board, and there are five heads in the gate.", 500),
    Fighter("cloud_giant", "The Baron Upstairs", "He lets down his own chair on a rope, sits in it, finishes his wine, and gets up.", 600),
    Fighter("archmage", "Archmage Sorrel Vane", "She has a wager of her own on this. She's looking at you as if at a sum.", 800),
    Fighter("iron_golem", "The Iron Lady", "Four horses pull her in. Then they're led out again, quickly.", 900),
    Fighter("purple_worm", "What the Well Diggers Found", "The sand in the ring is moving.", 1_000),
)  # fmt: skip
SECONDS = (
    ("guard", 1, "a pit hand"), ("thug", 2, "a bruiser"), ("berserker", 4, "a pit wolf"), ("knight", 5, "a hedge knight"),
    ("gladiator", 9, "a ring veteran"),
)  # fmt: skip
NOT_YET = "The pit fills up after dark."


# --- Where the hero stands ----------------------------------------------------------------------------


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())


def _cost(kind: str) -> int:
    from dndllm26.game.combat import ENEMY_COSTS

    return ENEMY_COSTS.get(kind, 1)


def _beaten(session: Session, campaign_id: int) -> set[int]:
    return {
        int(one["rung"]) for one in every(session, campaign_id, OVER)
        if one["won"] and int(one["rung"])
    }  # fmt: skip


def is_champion(session: Session, campaign_id: int) -> bool:
    titles = every(session, campaign_id, TITLE)
    return bool(titles and titles[-1]["held"])


def next_rung(session: Session, campaign_id: int, level: int) -> int:
    """The lowest name that's still a match for the hero and hasn't been beaten; the last is always one."""
    beaten = _beaten(session, campaign_id)
    for rung, one in enumerate(BOARD, start=1):
        if rung not in beaten and 2 * _cost(one.kind) >= level:
            return rung
    return len(BOARD)


def _challenger(session: Session, campaign_id: int, level: int) -> Fighter:
    """This week's, and one who's worth the champion's while."""
    fits = [one for one in CHALLENGERS if 0.5 <= _cost(one.kind) / max(1, level) <= 1.2]
    week = _day(session, campaign_id) // REST
    return random.Random(f"pit:{campaign_id}:{week}").choice(fits or list(CHALLENGERS))


def _seconds(party: list[Character], hero: Character, kind: str) -> list[tuple[str, str]]:
    """Whoever the other side brings along when the hero brings friends: as good a match as the hero has."""
    friends = [one for one in party if one.id != hero.id]
    if not friends:
        return []
    share = _cost(kind) / max(1, hero.level)
    left = share * sum(one.level for one in friends)
    chosen: list[tuple[str, str]] = []
    for _friend in friends[:3]:
        fits = [one for one in SECONDS if one[1] <= max(1, min(left, _cost(kind)))]
        key, cost, name = fits[-1]
        chosen.append((key, name))
        left -= cost
    return chosen


def bets_for(level: int, gold: int) -> list[int]:
    from dndllm26.game.ventures import cap_for

    most = min(gold, max(5, cap_for(level) // 10))
    return [one for one in BETS if one <= most][-4:]


def _tonight(session: Session, campaign_id: int, hero: Character) -> tuple[Fighter, int]:
    """Who waits in the ring, and which name on the board it is; 0 is a challenger."""
    if is_champion(session, campaign_id):
        return _challenger(session, campaign_id, hero.level), 0
    rung = next_rung(session, campaign_id, hero.level)
    return BOARD[rung - 1], rung


def _why_not(session: Session, campaign_id: int) -> str:
    from dndllm26.game.clock import current_time

    day, time = current_time(session, campaign_id)
    if not among_people(session, campaign_id):
        return "There's no ring out here. Try in town."
    fought = [one for one in every(session, campaign_id, OVER)]
    if fought and int(fought[-1]["day"]) == day:
        return "One bout an evening is the rule of the house. Come back tomorrow."
    if is_champion(session, campaign_id) and fought and day < int(fought[-1]["day"]) + REST:
        return f"You're the champion. The next challenger is here on day {int(fought[-1]['day']) + REST}."
    return "" if time in LATE else NOT_YET


def view(session: Session, campaign_id: int) -> dict[str, Any]:
    from dndllm26.game.combat import fight_danger
    from dndllm26.game.market import purse_copper

    hero = hero_of(session, campaign_id)
    if hero is None:
        return {"open": False, "why": "There's nobody to fight.", "next": None, "bets": [], "board": [],
                "beaten": 0, "champion": False}  # fmt: skip
    why = _why_not(session, campaign_id)
    party = _party(session, campaign_id)
    fighter, rung = _tonight(session, campaign_id, hero)
    seconds = _seconds(party, hero, fighter.kind)
    danger = fight_danger(
        [fighter.kind, *(key for key, _name in seconds)], [one.level for one in party]
    )
    beaten = _beaten(session, campaign_id)
    return {
        "open": not why, "why": why,
        "next": {
            "rung": rung, "name": fighter.name, "kind": _called(fighter.kind), "line": fighter.line,
            "purse": _purse(session, campaign_id, fighter), "danger": danger, "pays": PAYS[danger], "seconds": len(seconds),
            "hurt": hero.current_hp * 2 < hero.max_hp,
        },
        "bets": bets_for(hero.level, purse_copper(hero) // 100),
        "board": [
            {"rung": place, "name": one.name,
             "state": "beaten" if place in beaten else "next" if place == rung else
             "below" if 2 * _cost(one.kind) < hero.level else "ahead"}
            for place, one in enumerate(BOARD, start=1)
        ],
        "beaten": len(beaten), "champion": is_champion(session, campaign_id),
    }  # fmt: skip


def _purse(session: Session, campaign_id: int, fighter: Fighter) -> int:
    from dndllm26.game.evening import feasts

    return fighter.purse * (2 if feasts.gift(session, campaign_id) == "pit" else 1)


def _called(kind: str) -> str:
    from dndllm26.game.combat import ENEMIES

    return str(ENEMIES[kind]["name"]).lower()


# --- A bout -------------------------------------------------------------------------------------------


def begin(session: Session, campaign_id: int, bet: int = 0) -> str:
    """Into the ring. Starts the fight, and returns the line written into the story."""
    from dndllm26.game.combat import active_encounter, start_encounter
    from dndllm26.game.evening.bones import get_up
    from dndllm26.game.market import purse_copper
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if active_encounter(session, campaign_id):
        raise ConflictError("One fight at a time.")
    hero = hero_of(session, campaign_id)
    why = _why_not(session, campaign_id)
    if hero is None or why:
        raise ConflictError(why or "There's nobody to fight.")
    if hero.current_hp < 1:
        raise ConflictError(f"{hero.name} can't stand up, let alone fight.")
    if bet and bet not in bets_for(hero.level, purse_copper(hero) // 100):
        raise ValidationError("Nobody here takes that bet.")
    seen = view(session, campaign_id)
    get_up(session, campaign_id, late=False)
    fighter, rung = _tonight(session, campaign_id, hero)
    seconds = _seconds(_party(session, campaign_id), hero, fighter.kind)
    coins(hero, -bet)
    session.add(hero)
    keep(session, campaign_id, BOUT, {
        "encounter": 0, "rung": rung, "name": fighter.name, "bet": bet, "purse": seen["next"]["purse"],
        "pays": seen["next"]["pays"],
    })  # fmt: skip
    staked = f" {hero.name} has {bet:,} gp on it." if bet else ""
    line = f"The pit. {fighter.line}{staked}"
    tell(session, campaign_id, line)
    names = [fighter.name, *(name[2:].capitalize() for _key, name in seconds)]
    for place, name in enumerate(names):
        if names.count(name) > 1:
            names[place] = f"{name} {names[: place + 1].count(name) + sum(one.startswith(name + ' ') for one in names[:place])}"  # fmt: skip
    start_encounter(
        session,
        campaign_id,
        [fighter.kind, *(key for key, _name in seconds)],
        names,
        [],
        picked=True,
    )
    session.commit()
    return line


def _row(session: Session, campaign_id: int) -> GameEvent | None:
    return session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == BOUT)
        .order_by(col(GameEvent.id).desc())
    ).first()


def called(session: Session, campaign_id: int) -> bool:
    """A bout has been agreed on, and its fight is about to begin."""
    row = _row(session, campaign_id)
    return bool(row and not json.loads(row.payload_json)["encounter"])


def bell(session: Session, encounter: Encounter) -> None:
    """The fight that is beginning is the bout that was agreed on, if there was one."""
    row = _row(session, encounter.campaign_id)
    if row is None or (bout := json.loads(row.payload_json))["encounter"]:
        return
    bout["encounter"] = encounter.id
    row.payload_json = json.dumps(bout)
    encounter.name = PREFIX + str(bout["name"])
    session.add_all([row, encounter])


def bout_of(session: Session, encounter: Encounter) -> dict[str, Any] | None:
    """What was agreed on, when this fight is a bout."""
    if not encounter.name.startswith(PREFIX):
        return None
    row = _row(session, encounter.campaign_id)
    bout = json.loads(row.payload_json) if row else {}
    return bout if bout.get("encounter") == encounter.id else None


def hero_is_down(session: Session, encounter: Encounter, combatants: list[Combatant]) -> bool:
    """In the pit that ends it, whoever else is still on their feet."""
    if bout_of(session, encounter) is None:
        return False
    hero = hero_of(session, encounter.campaign_id)
    return any(hero and one.character_id == hero.id and one.current_hp <= 0 for one in combatants)


def carried_out(session: Session, encounter: Encounter, fallen: Combatant, events: list[str]) -> bool:  # fmt: skip
    """Nobody dies in the pit: whoever would is out cold instead."""
    if bout_of(session, encounter) is None:
        return False
    fallen.current_hp, fallen.defeated = 0, False
    fallen.death_successes, fallen.death_failures = 3, 0
    session.add(fallen)
    events.append(f"{fallen.name} is out cold. The pit hands carry them out of the ring.")
    return True


def _end(session: Session, encounter: Encounter, bout: dict[str, Any], won: bool) -> None:
    from dndllm26.game.clock import advance_clock, current_time

    keep(session, encounter.campaign_id, OVER, {
        "encounter": encounter.id, "rung": bout["rung"], "won": won, "name": bout["name"],
        "day": _day(session, encounter.campaign_id),
    })  # fmt: skip
    if current_time(session, encounter.campaign_id)[1] == "evening":
        advance_clock(session, encounter.campaign_id, "night")


def won(session: Session, encounter: Encounter, foes: list[Combatant], events: list[str]) -> bool:
    """The hero's side is the one that's standing. True when it was a bout, and everything's settled."""
    from dndllm26.game.gm_memory import rule_fact
    from dndllm26.game.mercy import OUT

    bout = bout_of(session, encounter)
    hero = hero_of(session, encounter.campaign_id)
    if bout is None or hero is None:
        return False
    for foe in foes:
        sheet = json.loads(foe.resources_json or "{}")
        if not (sheet.get("fled") or sheet.get("surrendered") or sheet.get("talked_down")):
            sheet[OUT] = True
            foe.resources_json = json.dumps(sheet)
            session.add(foe)
    bet, name = int(bout["bet"]), str(bout["name"])
    gain = bet * int(bout["pays"]) // 100
    coins(hero, int(bout["purse"]) + bet + gain)
    session.add(hero)
    line = f"{hero.name} wins the bout against {name}, and the purse of {int(bout['purse']):,} gp."
    if bet:
        line += f" The bet of {bet:,} gp comes back with {gain:,} gp on top."
    was_champion = is_champion(session, encounter.campaign_id)
    _end(session, encounter, bout, True)
    if int(bout["rung"]) == len(BOARD) and not was_champion:
        keep(session, encounter.campaign_id, TITLE, {"held": True})
        line += (
            f" There's nobody above {name} on the board: {hero.name} is the champion of the pit."
        )
        rule_fact(session, encounter.campaign_id, f"{hero.name} is the champion of the fighting pit.")  # fmt: skip
    elif was_champion:
        line += f" {hero.name} is still the champion."
    events.append(line)
    tell(session, encounter.campaign_id, line)
    return True


def lost(session: Session, encounter: Encounter, events: list[str], how: str = "down") -> bool:
    """The hero is down, has had enough or has walked out: the bet is gone, and nothing else is."""
    from dndllm26.game.gm_memory import rule_fact

    bout = bout_of(session, encounter)
    hero = hero_of(session, encounter.campaign_id)
    if bout is None or hero is None:
        return False
    if how != "left":
        encounter.status = "defeat"
    for one in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all():
        character = session.get(Character, one.character_id) if one.character_id else None
        if one.side != "party" or character is None:
            continue
        one.current_hp = character.current_hp = max(1, one.current_hp)
        one.defeated, one.death_successes, one.death_failures = False, 0, 0
        session.add_all([one, character])
    bet, name = int(bout["bet"]), str(bout["name"])
    line = {
        "down": f"{hero.name} goes down, and the bout is {name}'s. {hero.name} comes round on a table in the back "
        "with 1 hit point, a wet cloth and everything they own.",
        "tap": f"{hero.name} taps the sand, and the bout is {name}'s.",
        "left": f"{hero.name} climbs out of the ring, and the bout is {name}'s.",
    }[how]
    if bet:
        line += f" The bet of {bet:,} gp is gone."
    held = is_champion(session, encounter.campaign_id)
    _end(session, encounter, bout, False)
    if held:
        keep(session, encounter.campaign_id, TITLE, {"held": False})
        line += " So is the title."
        _open_the_top(session, encounter.campaign_id)
        rule_fact(session, encounter.campaign_id, f"{hero.name} has lost the title of champion of the pit to {name}.")  # fmt: skip
    events.append(line)
    tell(session, encounter.campaign_id, line)
    session.add(encounter)
    return True


def _open_the_top(session: Session, campaign_id: int) -> None:
    """A champion who has lost the title has to beat the last name on the board again."""
    for row in session.exec(
        select(GameEvent).where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == OVER)
    ).all():
        facts = json.loads(row.payload_json)
        if int(facts["rung"]) == len(BOARD) and facts["won"]:
            row.payload_json = json.dumps({**facts, "rung": 0})
            session.add(row)


# --- For the storyteller ------------------------------------------------------------------------------


def line_for(session: Session, campaign_id: int) -> str:
    """Said while a bout is on, and of a champion wherever they go."""
    from dndllm26.game.combat import active_encounter

    encounter = active_encounter(session, campaign_id)
    bout = bout_of(session, encounter) if encounter else None
    if bout:
        return (
            f"This fight is a bout in the town's fighting pit, against {bout['name']}: a ring of sand under lamps, a crowd "
            "that has bet on it, a bell. It goes to the knock-out. Nobody is killed here, and both sides know it."
        )
    hero = hero_of(session, campaign_id)
    if hero and is_champion(session, campaign_id):
        return f"{hero.name} is the champion of the fighting pit, and people in town know the face."
    return ""


def card(session: Session, encounter: Encounter) -> dict[str, Any] | None:
    """For the fight screen: what is at stake, and how it went once it's over."""
    bout = bout_of(session, encounter)
    if bout is None:
        return None
    done = next(
        (one for one in reversed(every(session, encounter.campaign_id, OVER))
         if one["encounter"] == encounter.id), None,
    )  # fmt: skip
    return {
        "name": bout["name"], "rung": bout["rung"], "bet": bout["bet"], "purse": bout["purse"],
        "pays": bout["pays"], "won": done["won"] if done else None,
    }  # fmt: skip
