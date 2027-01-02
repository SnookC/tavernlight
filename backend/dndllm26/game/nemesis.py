"""Somebody who remembers the hero: one enemy at a time who got away, and doesn't let it rest.

A foe who can think and who runs from a fight, sees the hero run, or beats them and walks off, is given a
name. From then on the game keeps count: what the hero did to them and what they learned from it, whom
they hire, where they hide. Every few days they do something about it, and the hero hears of it. They come
back stronger each time, and better prepared for just this hero, until one of the two is through with it."""

from __future__ import annotations

import json
import random
import re
from collections import Counter
from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import (
    Campaign,
    Character,
    Combatant,
    Encounter,
    FallenHero,
    GameEvent,
    PendingRoll,
    Turn,
    WorldState,
)
from dndllm26.game.dice import RandomSource
from dndllm26.game.monsters import kind_of

EVENT = "nemesis"
EVERY = 6  # days between two things they do about it
RESTS = 4  # days before they come themselves
OUT_AGAIN = 30  # days that a prison holds them, once
KIN_AFTER, KIN_FIGHTS = (
    10,
    4,
)  # the first day somebody's sister may turn up, and after how many fights won
ASK_DC = 13
THINKS = frozenset({"humanoid", "giant", "dragon", "fiend", "fey", "celestial"})
_CASTERS = frozenset(
    {"mage", "archmage", "priest", "cultist", "cultist_fanatic", "druid", "acolyte"}
)
_LADDER = (
    ("bandit", 1),
    ("thug", 2),
    ("bandit_captain", 4),
    ("guard_captain", 7),
    ("gladiator", 9),
    ("assassin", 12),
)
_CASTER_LADDER = (("cultist", 1), ("cultist_fanatic", 4), ("mage", 10), ("archmage", 17))
_MEN = (("bandit", 1), ("thug", 2), ("berserker", 4), ("knight", 5), ("gladiator", 9))
NAMES = (
    "Rusk", "Vessa", "Harl", "Maud", "Corvin", "Isolde", "Grisha", "Tamsin", "Brannoc", "Oda", "Silas", "Ysanne", "Dorn", "Katla", "Ferris",
    "Morwen", "Ulric", "Hester", "Jarek", "Linnet", "Osric", "Petra", "Varro", "Wilhelmina",
)  # fmt: skip
_HERS = frozenset(
    "Vessa Maud Isolde Tamsin Oda Ysanne Katla Morwen Hester Linnet Petra Wilhelmina".split()
)
_TIES = {
    "sister": True,
    "mother": True,
    "daughter": True,
    "brother": False,
    "father": False,
    "old partner": None,
}
# What a life is worth to those who are left, or a scar to whoever wears it (gp, from this level).
BLOOD_PRICE = ((17, 20_000), (11, 5_000), (5, 500), (1, 50))
PAID_DC, SORRY_DC = 12, 18
HIDEOUTS = (
    "the old tannery", "the salt warehouse", "the chapel with no roof", "the lime kiln", "Crow's Nest Farm", "the flooded quarry",
    "the abandoned hunting lodge", "the hangman's house", "the ferryman's loft", "the ice cellar", "the burned granary", "the watchtower on the hill",
    "the smugglers' steps", "the dry cistern",
)  # fmt: skip
# What a fight teaches, what the scar is called, and how it's said.
SCARS = {
    "ward:fire": "the Burned", "ward:cold": "Frostbite", "ward:lightning": "Stormscar", "ward:acid": "the Pitted", "ward:poison": "the Green",
    "ward:necrotic": "the Gray", "ward:radiant": "Half-Blind", "ward:force": "Cracked-Rib", "ward:psychic": "the Sleepless",
    "ward:thunder": "the Deaf", "armour": "Half-Hand", "shield": "One-Eye", "will": "the Unforgiving", "wary": "Never-Sleeps",
    "venom": "the Patient",
}  # fmt: skip
SAYS = {
    "armour": "wears heavier armor since your blade got through (AC +1)",
    "shield": "carries a shield now, for your arrows (AC +1)",
    "will": "has trained against spells that take hold of a mind or a body (+3 on saving throws)",
    "wary": "sleeps badly and looks behind the door: there's no surprising them any more",
    "venom": "has seen you drink your potions, and puts poison on the blade (1d4 more with each hit)",
}


@dataclass
class Grudge:
    began: int
    name: str
    kind: str
    why: str
    made: int
    first: str = ""  # their name without the epithet
    lessons: list[str] = field(default_factory=list)
    met: int = 0
    men: int = 0
    blade: bool = False
    last: int = 0  # the day of the last fight
    story: list[tuple[int, str]] = field(default_factory=list)
    schemes: int = 0
    hideout: str = ""
    asked: int = 0
    refused: int = 0  # the day they last wouldn't hear of peace
    ended: str = ""  # "slain", "captured" or "truce"
    ended_on: int = 0


# --- What is written down ----------------------------------------------------------------------------


def _rows(session: Session, campaign_id: int) -> list[tuple[int, dict[str, Any]]]:
    return [
        (int(row.id or 0), json.loads(row.payload_json))
        for row in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == EVENT)
            .order_by(col(GameEvent.id))
        ).all()
    ]


def _write(session: Session, campaign_id: int, what: str, **facts: Any) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, EVENT, {"what": what, **facts})
    session.flush()


def everybody(session: Session, campaign_id: int) -> list[Grudge]:
    """All of them, oldest first. At most the last one is still at it."""
    found: list[Grudge] = []
    for id_, one in _rows(session, campaign_id):
        what, day = one["what"], int(one.get("day", 0))
        if what == "made":
            found.append(Grudge(id_, one["name"], one["kind"], one["why"], day, first=one["first"], last=day,
                                lessons=list(one.get("lessons", [])), story=[(day, one["said"])]))  # fmt: skip
            continue
        if not found:
            continue
        now = found[-1]
        if one.get("said"):
            now.story.append((day, one["said"]))
        if what == "met":
            now.met, now.last, now.hideout = now.met + 1, day, ""
            now.men = max(0, now.men - 1)
            now.lessons += [
                lesson for lesson in one.get("lessons", []) if lesson not in now.lessons
            ]
        elif what == "scheme":
            now.schemes += 1
            now.men = min(3, now.men + int(one.get("men", 0)))
            now.blade = now.blade or one["do"] == "blade"
            now.hideout = one.get("hideout") or now.hideout
            now.lessons += [
                lesson for lesson in one.get("lessons", []) if lesson not in now.lessons
            ]
        elif what == "asked":
            now.asked, now.hideout = day, one.get("hideout") or now.hideout
        elif what == "refused":
            now.refused = day
        elif what == "ended":
            now.ended, now.ended_on = one["how"], day
        elif what == "out":
            now.ended, now.last, now.met = "", day, now.met + 1
    return found


def current(session: Session, campaign_id: int) -> Grudge | None:
    known = everybody(session, campaign_id)
    return known[-1] if known and not known[-1].ended else None


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def _hero(session: Session, campaign_id: int) -> Character | None:
    return session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()


def _tell(session: Session, campaign_id: int, line: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))


# --- What a fight teaches ----------------------------------------------------------------------------


def _taught(session: Session, encounter: Encounter) -> list[str]:
    """What the hero did most in this fight, as somebody on the other side of it would see it."""
    from dndllm26.game.damage_types import blow_types
    from dndllm26.game.spells import SPELLS
    from dndllm26.game.weapons import is_ranged

    hero = _hero(session, encounter.campaign_id)
    seen: Counter[str] = Counter()
    for payload in session.exec(
        select(PendingRoll.context_json).where(
            PendingRoll.campaign_id == encounter.campaign_id,
            PendingRoll.purpose == "combat_action",
            PendingRoll.created_at >= encounter.created_at,
        )
    ).all():
        context = json.loads(payload or "{}")
        action = str(context.get("action_id") or "")
        if context.get("encounter_id") != encounter.id or not action:
            continue
        if action.startswith("drink"):
            seen["venom"] += 1
        elif action in SPELLS:
            types = [f"ward:{one}" for one in SPELLS[action].types if f"ward:{one}" in SCARS]
            seen.update(types or ["will"])
        elif action == "sneak_attack":
            seen["wary"] += 2
        elif hero is not None and blow_types(action, hero):
            seen["shield" if is_ranged(hero) else "armour"] += 1
    return [lesson for lesson, _count in seen.most_common()]


def _lesson_line(lesson: str) -> str:
    if lesson.startswith("ward:"):
        kind = lesson.partition(":")[2]
        return f"wears a charm against {kind}, because of what yours did (half damage from {kind})"
    return SAYS[lesson]


# --- After a fight ------------------------------------------------------------------------------------


def after_the_fight(session: Session, encounter: Encounter, events: list[str]) -> None:
    """Whoever walks away from this one may remember it. No commit."""
    from dndllm26.game.combat import _combatants, enemy_key
    from dndllm26.game.evening.pit import bout_of
    from dndllm26.game.mercy import fate_of

    campaign_id = encounter.campaign_id
    from dndllm26.game.realm.rule import among_their_own

    if bout_of(session, encounter) is not None or encounter.status == "active":
        return
    if among_their_own(session, encounter):
        return  # a soldier of the Duke's has the Duke to be angry with
    foes = [one for one in _combatants(session, encounter.id) if one.side == "enemy"]
    if any(json.loads(one.resources_json or "{}").get("hunt") for one in foes):
        return  # a beast with a name has a story of its own (hunts/)
    grudge = current(session, campaign_id)
    if grudge is not None:
        theirs = next((one for one in foes if one.name == grudge.name), None)
        if theirs is not None:
            _again(session, encounter, grudge, fate_of(theirs), theirs.defeated, events)
        return
    if encounter.status == "victory":
        got_away = [one for one in foes if fate_of(one) == "fled"]
        why = "ran from you, and has been laughed at for it"
    elif encounter.status == "fled":
        got_away = [one for one in foes if not one.defeated]
        why = "saw you run, and tells everybody"
    else:
        got_away = [one for one in foes if not one.defeated]
        dead = _fallen(session, encounter)
        why = f"killed {dead}" if dead else "beat you once, and wants to do it properly"
    thinking = [one for one in got_away if kind_of(enemy_key(one)) in THINKS]
    if not thinking:
        return
    foe = max(thinking, key=lambda one: one.max_hp)
    _make(session, campaign_id, foe, enemy_key(foe), why, _taught(session, encounter)[:1], events)


def _fallen(session: Session, encounter: Encounter) -> str:
    """The hero, when this fight was the last of them."""
    if _hero(session, encounter.campaign_id) is not None:
        return ""
    dead = session.exec(
        select(FallenHero)
        .where(FallenHero.campaign_id == encounter.campaign_id, FallenHero.role == "protagonist")
        .order_by(col(FallenHero.id).desc())
    ).first()
    return dead.name if dead else ""


def _make(
    session: Session, campaign_id: int, foe: Combatant, kind: str, why: str, lessons: list[str], events: list[str],
) -> None:  # fmt: skip
    from dndllm26.game.foes_at_large import _named

    day = _day(session, campaign_id)
    dice = random.Random(f"nemesis:{campaign_id}:{day}:{foe.name}")
    taken = {one.first for one in everybody(session, campaign_id)}
    epithet = SCARS.get(lessons[0], "") if lessons else ""
    was = foe.name
    if _named(foe.name):
        first, name = foe.name, foe.name
    else:
        first = dice.choice([one for one in NAMES if one not in taken] or list(NAMES))
        name = f"{first} {epithet}".strip()
        foe.name = name
        session.add(foe)
    kept = f" {_up(_lesson_line(lessons[0]))}." if lessons else ""
    who = f"{name}" if was == name else f"{_the(was, why)} has a name: {name}"
    _write(session, campaign_id, "made", name=name, first=first, kind=kind, why=why, day=day, lessons=lessons,
           said=f"{name} {why}.")  # fmt: skip
    opens = "" if who == first else f"{who}. "  # “Maldon. Maldon killed Sable Wren.”
    line = f"{opens}{first} {why}. This isn't over.{kept.replace(' Wears', f' {first} wears', 1) if kept else ''}"
    events.append(line)
    _tell(session, campaign_id, line)


def _the(name: str, why: str = "") -> str:
    plain = re.sub(r"\s+\d+$", "", name).casefold()
    return f"The {plain} who {'beat you' if why.startswith(('beat you', 'killed')) else 'got away'}"


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


def _again(
    session: Session, encounter: Encounter, grudge: Grudge, fate: str, down: bool, events: list[str]
) -> None:  # fmt: skip
    campaign_id, day = encounter.campaign_id, _day(session, encounter.campaign_id)
    if encounter.status == "victory" and fate != "fled" and (down or fate):
        how = {"talked down": "truce", "surrendered": "captured", "knocked out": "captured"}.get(fate, "slain")  # fmt: skip
        _over(session, campaign_id, grudge, how, events)
        return
    new = [one for one in _taught(session, encounter) if one not in grudge.lessons][:1]
    said = {
        "victory": f"{grudge.first} got away from you again.",
        "fled": f"You ran from {grudge.first}.",
        "defeat": f"{grudge.first} beat you, and let you live to know it.",
    }[encounter.status]
    if encounter.status == "defeat" and (dead := _fallen(session, encounter)):
        said = f"{grudge.first} killed {dead}."
    learned = f" {grudge.first} {_lesson_line(new[0])}." if new else ""
    _write(session, campaign_id, "met", day=day, how=encounter.status, lessons=new, said=f"{said}{learned}")  # fmt: skip
    line = f"{said} It won't be the last you see of {grudge.name}."
    events.append(line)
    _tell(session, campaign_id, line)


def _over(session: Session, campaign_id: int, grudge: Grudge, how: str, events: list[str]) -> None:
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.gm_memory import rule_fact
    from dndllm26.game.hoard import pick_treasure
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.progression import award_milestone

    line = {
        "slain": f"{grudge.name} is dead. It took {_times(grudge)}, and it's over.",
        "captured": f"{grudge.name} is your prisoner. It's over, as long as the door holds.",
        "truce": f"{grudge.name} lets it go. Neither of you would have believed it.",
    }[how]
    _write(session, campaign_id, "ended", how=how, day=_day(session, campaign_id), said=line)
    hero = _hero(session, campaign_id)
    if grudge.blade and how != "truce" and hero is not None:
        party = list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())  # fmt: skip
        dice = random.Random(f"nemesis:{campaign_id}:{grudge.began}")
        blade = _their_blade(hero, party, dice)
        prize = blade or pick_treasure(party, dice)
        hero.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(hero.inventory_json or "[]"), [prize], []),
            ensure_ascii=False,
        )
        session.add(hero)
        line += f" What {grudge.first} paid a fortune for is yours now: {prize}."
        if blade:
            line += f" It has {hero.name.split()[0]}'s name on it already, very small."
    events.append(line)
    _tell(session, campaign_id, line)
    rule_fact(session, campaign_id, line)
    campaign = session.get(Campaign, campaign_id)
    if campaign is not None and _day(session, campaign_id) > grudge.made:  # an old one, that is
        award_milestone(session, campaign, f"An old score is settled: {grudge.name}.")
    award_deeds(session, campaign_id)


def _their_blade(hero: Character, party: Sequence[Character], dice: random.Random) -> str:
    """The weapon they had made: one that the hero can use, since it was meant for the hero all along."""
    from dndllm26.game.hoard import gear_for, rarity_for
    from dndllm26.game.treasury import carried
    from dndllm26.game.weapons import main_weapon

    weapon = main_weapon(hero)[0]
    if not weapon:
        return ""
    owned = {name for one in party for name, _count in carried(one)}
    better = ("legendary", "very rare", "rare", "uncommon")
    best = rarity_for(hero.level, dice)
    for rarity in better[better.index(best) if best in better else -1 :]:
        fits = [name for name in gear_for(hero, rarity) if weapon in name and name not in owned]
        if fits:
            return dice.choice(fits)
    return ""


def _times(grudge: Grudge) -> str:
    """The first one, all those since, and this one. Somebody's sister had no first one."""
    count = grudge.met + 1 + ("somebody you killed" not in grudge.why)
    return {1: "one fight", 2: "two fights", 3: "three fights"}.get(count, f"{count} fights")


# --- What they do about it ----------------------------------------------------------------------------

_LETTERS = (
    "“I've been told that you sleep on your left side. I'm at {hideout}, and I sleep very well. Come and see.”",
    "“You left something at our last meeting: me. I'm at {hideout}. Bring a priest.”",
    "“I could wait for you. I've decided that I'm bored of it. {Hideout}, whenever you've made your will.”",
    "“People ask me about the scar. I say that it's nearly paid for. I'm at {hideout}.”",
)


def days_go_by(session: Session, campaign_id: int, before: int, day: int) -> None:
    """Called as the days pass: a scheme every few days, and once somebody's sister. No commit."""
    known = everybody(session, campaign_id)
    grudge = known[-1] if known else None
    hero = _hero(session, campaign_id)
    if hero is None:
        return
    if grudge is None or grudge.ended:
        if (
            grudge
            and grudge.ended == "captured"
            and day - grudge.ended_on >= OUT_AGAIN
            and grudge.met < 9
        ):
            if any(
                one.get("what") == "out"
                for id_, one in _rows(session, campaign_id)
                if id_ > grudge.began
            ):
                return
            line = f"Word from the prison: a wall fell down in the night, and {grudge.name} wasn't under it."
            _write(session, campaign_id, "out", day=day, said=line)
            _tell(session, campaign_id, line)
            return
        _kin(session, campaign_id, known, before, day)
        return
    if day // EVERY == before // EVERY or day - grudge.last < 2:
        return
    _scheme(session, campaign_id, grudge, hero, day)


def _scheme(session: Session, campaign_id: int, grudge: Grudge, hero: Character, day: int) -> None:
    dice = random.Random(f"nemesis:{campaign_id}:{grudge.began}:{day}")
    order = ["men", "asks", "blade", "letter", "price", "burns"]
    random.Random(f"nemesis:{campaign_id}:{grudge.began}").shuffle(order)
    do = order[grudge.schemes % len(order)]
    if do == "blade" and grudge.blade:
        do = "men"
    facts: dict[str, Any] = {}
    first, name = grudge.first, hero.name.split()[0]
    told = {text for _day_, text in grudge.story}

    def news(*ways: str) -> str:
        """The first that they haven't heard yet, and any of them when they've heard them all."""
        return next((one for one in ways if one not in told), None) or dice.choice(ways)

    if do == "men":
        facts["men"] = 1
        line = news(
            f"Word from the road: {grudge.name} is hiring. The pay is good, and there's only one question: do you have a quarrel with {name}?",
            f"Word from a farrier: {grudge.name} came by for four new shoes, and there was somebody in the yard holding a second horse.",
            f"Word from a cook: {grudge.name} orders supper for one more than last week, and it's a big one.",
            f"Word from the barracks: somebody handed in the uniform this morning. {grudge.name} pays better.",
        )  # fmt: skip
    elif do == "price":
        facts["men"] = 1
        line = news(
            f"Word from the taverns: there's a price on {name}'s head, {25 * (hero.level + 1):,} gp of it, and {grudge.name} is good for the money.",
            f"Word from the taverns: the price on {name}'s head has gone up, and somebody has drawn a picture. It's not a good likeness. {grudge.name} says it will be.",
            f"Word from a moneylender: {grudge.name} has borrowed against the house. The reason's written down as “{name}”.",
        )  # fmt: skip
    elif do == "asks":
        fresh = [one for one in _habits(hero) if one not in grudge.lessons]
        facts["lessons"] = fresh[:1]
        line = news(
            f"Word from an innkeeper: somebody has bought a drink for everybody who ever saw {name} fight, and wrote it all down. It was {grudge.name}.",
            f"Word from a fencing master: {grudge.name} takes lessons, and brings a straw man along. It has {name}'s hat on.",
            f"Word from a child: a stranger gave it a penny to show how {name} walks. It was {grudge.name}. It was a whole penny.",
        )  # fmt: skip
        if fresh:
            line += f" {first} {_lesson_line(fresh[0])}."
    elif do == "blade":
        line = f"Word from a smith: {grudge.name} has paid a fortune for a weapon with magic in it, and had {name}'s name scratched into it, very small."  # fmt: skip
    elif do == "burns":
        line = news(
            f"Word from the last town: a house has burned down, and it belonged to somebody who spoke well of {name}. {grudge.name} was seen in the crowd, warming both hands.",
            f"Word from a carter: he told a funny story about {name}, and then he had no cart. {grudge.name} hadn't laughed.",
            f"Word from a chapel: somebody has paid for {name}'s funeral, flowers included, and left the day open. It was {grudge.name}.",
        )  # fmt: skip
    else:
        hideout = dice.choice(HIDEOUTS)
        facts["hideout"] = hideout
        text = dice.choice(_LETTERS).format(hideout=hideout, Hideout=_up(hideout))
        line = f"A letter from {grudge.name}: {text}"
    _write(session, campaign_id, "scheme", do=do, day=day, said=line, **facts)
    _tell(session, campaign_id, line)


def _habits(hero: Character) -> list[str]:
    """What anybody could tell of how this hero fights."""
    from dndllm26.game.weapons import is_ranged

    by_class = {
        "Rogue": ["wary"], "Wizard": ["ward:fire", "will"], "Sorcerer": ["ward:fire", "will"], "Warlock": ["ward:force", "will"],
        "Cleric": ["ward:radiant", "will"], "Druid": ["will"], "Bard": ["will", "ward:psychic"], "Paladin": ["ward:radiant"],
    }.get(hero.character_class, [])  # fmt: skip
    return [*by_class, "shield" if is_ranged(hero) else "armour", "venom"]


def _kin(
    session: Session, campaign_id: int, known: Sequence[Grudge], before: int, day: int
) -> None:
    """Nobody has got away for a long while. But those who didn't had families."""
    from dndllm26.game.combat import enemy_key
    from dndllm26.game.foes_at_large import _named

    since = max((one.ended_on for one in known), default=0)
    if day < max(KIN_AFTER, since + 20):
        return
    dice = random.Random(f"kin:{campaign_id}:{day}")
    if not any(random.Random(f"kin:{campaign_id}:{one}").random() < 0.12 for one in range(before + 1, day + 1)):  # fmt: skip
        return
    dead = [
        one for one in session.exec(
            select(Combatant)
            .join(Encounter, col(Encounter.id) == col(Combatant.encounter_id))
            .where(Encounter.campaign_id == campaign_id, Encounter.status == "victory",
                   Combatant.side == "enemy", Combatant.defeated == True)  # noqa: E712
        ).all()
        if kind_of(enemy_key(one)) == "humanoid" and not json.loads(one.resources_json or "{}").get("fled")
    ]  # fmt: skip
    if len(dead) < KIN_FIGHTS:
        return
    late = dead[-1]
    taken = {one.first for one in known}
    had = {tie for tie in _TIES if any(f"the {tie} of" in one.why for one in known)}
    tie = dice.choice([one for one in _TIES if one not in had] or list(_TIES))
    fits = [one for one in NAMES if _TIES[tie] is None or (one in _HERS) is _TIES[tie]]
    first = dice.choice([one for one in fits if one not in taken] or fits)
    whom = re.sub(r"\s+\d+$", "", late.name)
    whom = whom if _named(whom) else f"the {whom.casefold()}"
    line = f"Word from the road: {whom}, whom you killed, had a {tie}. {first} has sold the house, and bought a horse and a map."
    _write(session, campaign_id, "made", name=first, first=first, kind=enemy_key(late), day=day, lessons=[],
           why=f"is the {tie} of somebody you killed", said=line)  # fmt: skip
    _tell(session, campaign_id, line)


def comes_today(session: Session, campaign_id: int, day: int) -> str:
    """Whether they come for the hero today, as a line for the storyteller; '' on most days."""
    grudge = current(session, campaign_id)
    if grudge is None or day < grudge.last + RESTS:
        return ""
    if random.Random(f"comes:{campaign_id}:{grudge.began}:{day}").random() >= 0.2:
        return ""
    men = (
        f", with {('one', 'two', 'three')[grudge.men - 1]} hired hands" if grudge.men else ", alone"
    )
    return (
        f"{grudge.name}, who {grudge.why}, comes for the hero today{men}. Bring them into this scene by name, with a word to say "
        "about the last time, and stop before the first blow."
    )


# --- Finding them -------------------------------------------------------------------------------------


def ask_around(session: Session, campaign_id: int, dice: RandomSource | None = None) -> str:
    """Once a day, among people: where are they hiding?"""
    from dndllm26.game.plain_checks import skill_check
    from dndllm26.game.progression import _require_idle, playable_campaign, settled
    from dndllm26.game.skills import skill_bonus

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    grudge, hero = current(session, campaign_id), _hero(session, campaign_id)
    if grudge is None or hero is None:
        raise ConflictError("Nobody has a grudge against you that you know of.")
    if grudge.hideout:
        raise ConflictError(f"{grudge.first} is at {grudge.hideout}, for all you know.")
    if not settled(session, campaign_id):
        raise ConflictError("There's nobody to ask out here.")
    day = _day(session, campaign_id)
    if grudge.asked == day:
        raise ConflictError("You've asked everybody today. Try again tomorrow.")
    skill = max(
        ("Investigation", "Persuasion", "Intimidation"), key=lambda one: skill_bonus(hero, one)
    )
    total, _natural, shown = skill_check(hero, skill, dice)
    shown = f"{shown}, against {ASK_DC}"
    hideout = random.Random(f"hideout:{campaign_id}:{grudge.began}:{grudge.met}").choice(HIDEOUTS)
    won = total >= ASK_DC
    said = f"You asked around ({shown}). " + (
        f"{grudge.first} is hiding at {hideout}."
        if won
        else f"People look at their shoes when they hear {grudge.first}'s name."
    )
    _write(session, campaign_id, "asked", day=day, **({"hideout": hideout} if won else {}), said=said if won else "")  # fmt: skip
    _tell(session, campaign_id, said)
    session.commit()
    return said


def at_the_door(session: Session, campaign_id: int, grudge: Grudge) -> bool:
    if not grudge.hideout:
        return False
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    here = (state.current_location if state else "").casefold().replace("’", "'")
    if re.search(r"\b(?:road|way|path|track|trail) (?:to|towards?|for)\b", here):
        return False
    return grudge.hideout.casefold().removeprefix("the ") in here


def call_out(session: Session, campaign_id: int) -> str:
    """The hero stands before the hideout, and says so."""
    from dndllm26.game.combat import active_encounter, start_encounter
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if active_encounter(session, campaign_id):
        raise ConflictError("One fight at a time.")
    grudge, hero = current(session, campaign_id), _hero(session, campaign_id)
    if grudge is None or hero is None or not at_the_door(session, campaign_id, grudge):
        raise ConflictError("They aren't here.")
    line = f"{hero.name} stands before {grudge.hideout} and calls {grudge.name} out by name. The door opens."
    _tell(session, campaign_id, line)
    start_encounter(session, campaign_id, [grudge.kind], [grudge.name], [], picked=True)
    session.commit()
    return line


# --- Making peace -------------------------------------------------------------------------------------


def is_she(grudge: Grudge) -> bool:
    tie = next((hers for word, hers in _TIES.items() if f"the {word} of" in grudge.why), None)
    return grudge.first in _HERS if tie is None else tie


def blood_price(session: Session, campaign_id: int) -> int:
    hero = _hero(session, campaign_id)
    return next(gold for least, gold in BLOOD_PRICE if (hero.level if hero else 1) >= least)


def make_peace(
    session: Session, campaign_id: int, gold: int, dice: RandomSource | None = None, *, in_a_move: bool = False
) -> str:  # fmt: skip
    """At the door, with empty hands: the hero says that they're sorry, and may put money to it. One try a day, and
    whoever does it badly has a fight. Commits, unless it's part of a move."""
    from dndllm26.game.combat import active_encounter, start_encounter
    from dndllm26.game.evening.common import coins
    from dndllm26.game.market import purse_copper
    from dndllm26.game.plain_checks import skill_check
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    if not in_a_move:
        _require_idle(session, campaign_id)
    if active_encounter(session, campaign_id):
        raise ConflictError("Not with blades out.")
    grudge, hero = current(session, campaign_id), _hero(session, campaign_id)
    if grudge is None or hero is None or not at_the_door(session, campaign_id, grudge):
        raise ConflictError("They aren't here.")
    day = _day(session, campaign_id)
    if grudge.refused == day:
        raise ConflictError(f"{grudge.first} has heard enough for one day.")
    if purse_copper(hero) < gold * 100:
        raise ConflictError(f"That's {gold:,} gp, and {hero.name} hasn't got it.")
    price = blood_price(session, campaign_id)
    dc = SORRY_DC - round((SORRY_DC - PAID_DC) * min(1.5, gold / price))
    total, _natural, shown = skill_check(hero, "Persuasion", dice)
    said = f"{hero.name} asks {grudge.first} for peace" + (f", and puts down {gold:,} gp" if gold else "") + f" ({shown} against {dc})."  # fmt: skip
    if total >= dc:
        if gold:
            coins(hero, -gold)
            session.add(hero)
        events: list[str] = []
        _tell(session, campaign_id, said)
        _over(session, campaign_id, grudge, "truce", events)
        line = f"{said} {events[0]}"
    else:
        angry = total <= dc - 8
        line = f"{said} " + (
            f"{grudge.first} listens to the end, and reaches behind the door." if angry
            else f"{grudge.first} shakes {'her' if is_she(grudge) else 'his'} head{', and pushes the money back' if gold else ''}. Not today."
        )  # fmt: skip
        _write(session, campaign_id, "refused", day=day, said="")
        _tell(session, campaign_id, line)
        if angry and not in_a_move:
            start_encounter(session, campaign_id, [grudge.kind], [grudge.name], [], picked=True)
    if not in_a_move:
        session.commit()
    return line


_PEACE = re.compile(
    r"\b(?:pay|give|hand|offer|put down|here(?:'s| is| are)|count out|deal|agreed)\b", re.I
)


def peace_in_words(session: Session, campaign_id: int, said: str, last_scene: str) -> tuple[str, int]:  # fmt: skip
    """ "I pay Rusk the twenty thousand": the price of peace, counted out at the door. Returns the line for the GM
    and the gold that went, or ("", 0). No commit."""
    from dndllm26.game.offers import _SUM, _price
    from dndllm26.game.paying import _sums

    grudge = current(session, campaign_id)
    if grudge is None or not at_the_door(session, campaign_id, grudge) or not _PEACE.search(said) or said.rstrip().endswith("?"):  # fmt: skip
        return "", 0
    asked = max((_price(one[0]) // 100 for one in _SUM.finditer(last_scene)), default=0)
    gold = max((one // 100 for one in _sums(said)), default=0) or asked
    if not gold or gold * 4 < blood_price(session, campaign_id):
        return "", 0
    try:
        line = make_peace(session, campaign_id, gold, in_a_move=True)
    except ConflictError:
        return "", 0
    return line, gold if not (left := current(session, campaign_id)) or left.began != grudge.began else 0  # fmt: skip


# --- In a fight ---------------------------------------------------------------------------------------


def _cost(kind: str) -> int:
    from dndllm26.game.combat import ENEMY_COSTS

    return ENEMY_COSTS.get(kind, 1)


def stands_as(grudge: Grudge, level: int) -> str:
    """Whom they've become: people grow with the hero, and an ogre is an ogre."""
    from dndllm26.game.combat import ENEMIES

    if kind_of(grudge.kind) != "humanoid":
        return grudge.kind
    most = max(_cost(grudge.kind), round(level * 0.8))
    ladder = _CASTER_LADDER if grudge.kind in _CASTERS else _LADDER
    fits = [kind for kind, cost in ladder if cost <= most and kind in ENEMIES]
    return fits[-1] if fits and _cost(fits[-1]) > _cost(grudge.kind) else grudge.kind


def _is_them(grudge: Grudge, name: str) -> bool:
    said = name.casefold()
    return bool(said) and (grudge.name.casefold() in said or re.search(rf"\b{re.escape(grudge.first.casefold())}\b", said) is not None)  # fmt: skip


def _lately(session: Session, campaign_id: int) -> str:
    """The last scene, and what the player did in it."""
    said: list[str] = []
    for one in session.exec(
        select(Turn)
        .where(Turn.campaign_id == campaign_id, col(Turn.speaker).in_(["DM", "Player"]))
        .order_by(col(Turn.id).desc())
        .limit(3)
    ).all():
        said.append(one.content)
        if one.speaker == "DM":
            break
    return " ".join(said)


def musters(
    session: Session, campaign_id: int, keys: Sequence[str], names: Sequence[str]
) -> tuple[list[str], list[str], bool]:
    """When it's them who the hero is about to fight: as they are now, and with whoever they pay. The last
    of the three says whether it is them."""
    keys, names = list(keys), list(names) + [""] * max(0, len(keys) - len(names))
    grudge, hero = current(session, campaign_id), _hero(session, campaign_id)
    at = next((place for place, name in enumerate(names[: len(keys)]) if grudge and _is_them(grudge, name)), None)  # fmt: skip
    if grudge and at is None and keys and not any(name.strip() for name in names):
        # Nobody has named anybody. When the scene has them in it, it's them.
        told = _lately(session, campaign_id)
        same = {kind_of(keys[0]), kind_of(grudge.kind)}
        at = 0 if len(same) == 1 and _is_them(grudge, told) else None
    if grudge is None or hero is None or at is None:
        return keys, names, False
    party = list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())
    own = max(1, hero.level // 3) * max(1, len(party))
    man = [kind for kind, cost in _MEN if cost <= own][-1] if own >= 1 else "bandit"
    rest = [
        (key, name)
        for place, (key, name) in enumerate(zip(keys, names, strict=False))
        if place != at
    ]
    hands = [
        f"{grudge.first}'s {which} hired hand" for which in ("first", "second", "third", "fourth")
    ]
    rest = rest or [
        (man, name) for name in (hands if grudge.men > 1 else [f"{grudge.first}'s hired hand"])[: grudge.men]
    ]  # fmt: skip
    return (
        [stands_as(grudge, hero.level), *(key for key, _name in rest)],
        [grudge.name, *(name for _key, name in rest)],
        True,
    )


def takes_the_field(session: Session, encounter: Encounter, fighters: Sequence[Combatant]) -> list[str]:  # fmt: skip
    """What they've learned and bought, put to use. No commit."""
    grudge = current(session, encounter.campaign_id)
    foe = next((one for one in fighters if grudge and one.side == "enemy" and one.name == grudge.name), None)  # fmt: skip
    if grudge is None or foe is None:
        return []
    sheet = json.loads(foe.resources_json or "{}")
    wards = [one.partition(":")[2] for one in grudge.lessons if one.startswith("ward:")]
    sheet.update({"nemesis": True, "wards": wards, "will": 3 if "will" in grudge.lessons else 0})
    tougher = 1 + 0.15 * min(4, grudge.met)
    foe.max_hp = foe.current_hp = round(foe.max_hp * tougher)
    foe.armor_class += ("armour" in grudge.lessons) + ("shield" in grudge.lessons)
    foe.attack_bonus += min(2, grudge.met // 2) + grudge.blade
    if "venom" in grudge.lessons:
        foe.damage_formula = _more(foe.damage_formula, "1d4")
    if "wary" in grudge.lessons:
        states = [one for one in json.loads(foe.conditions_json or "[]") if one != "surprised"]
        foe.conditions_json = json.dumps(states)
        foe.initiative += 5
    foe.resources_json = json.dumps(sheet)
    session.add(foe)
    ready = [_lesson_line(one) for one in grudge.lessons]
    if not ready and not grudge.met:
        return []
    return [f"{grudge.name} has come prepared: {'; '.join(ready)}." if ready else f"{grudge.name} is stronger than the last time."]  # fmt: skip


def _more(formula: str, dice: str) -> str:
    """ "2d6+3" and "1d4" make "2d6+1d4+3"."""
    base = re.match(r"^(.*?\d*d\d+)([+-]\d+)?$", formula.replace(" ", ""))
    return f"{base[1]}+{dice}{base[2] or ''}" if base else formula


def on_their_guard(fighters: Sequence[Combatant]) -> AbstractContextManager[None]:
    """While a round is played: what their charms keep off."""
    from dndllm26.game.combat import enemy_key
    from dndllm26.game.damage_types import warding

    wards = {}
    for one in fighters:
        kept = json.loads(one.resources_json or "{}").get("wards") if one.side == "enemy" else None
        if kept:
            wards[enemy_key(one)] = tuple(kept)
    return warding(wards)


# --- Told and shown -----------------------------------------------------------------------------------


def line_for(session: Session, campaign_id: int) -> str:
    grudge = current(session, campaign_id)
    if grudge is None:
        return ""
    lately = grudge.story[-1][1] if len(grudge.story) > 1 else ""
    if at_the_door(session, campaign_id, grudge):
        lately += (
            f" The hero stands at {'her' if is_she(grudge) else 'his'} door now. What would make it right is {blood_price(session, campaign_id):,} gp and a true word, "
            "no other sum, and only the game says whether there's peace."
        )
    return (
        f"{grudge.name} ({'a woman: she, her' if is_she(grudge) else 'a man: he, him'}) has a grudge against the hero: {grudge.why}.{f' Lately: {lately}' if lately else ''} The game keeps track of "
        f"{grudge.first}: people may talk of them, but nobody else kills them, catches them or makes peace for the hero."
    )


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    from dndllm26.game.progression import settled

    known = everybody(session, campaign_id)
    if not known:
        return None
    grudge = known[-1]
    hero = _hero(session, campaign_id)
    here = settled(session, campaign_id)
    kind = stands_as(grudge, hero.level) if hero else grudge.kind
    return {
        "name": grudge.name, "first": grudge.first, "kind": kind, "why": grudge.why, "ended": grudge.ended,
        "learned": [_up(_lesson_line(one)) for one in grudge.lessons], "men": grudge.men, "met": grudge.met,
        "story": [{"day": day, "text": text} for day, text in grudge.story][-8:],
        "hideout": grudge.hideout if not grudge.ended else "", "at_the_door": not grudge.ended and at_the_door(session, campaign_id, grudge),
        "can_ask": not grudge.ended and here and not grudge.hideout and grudge.asked != _day(session, campaign_id),
        "say": f"I go to {grudge.hideout}." if grudge.hideout else "", "price": blood_price(session, campaign_id),
        "listens": grudge.refused != _day(session, campaign_id),
        "settled": [{"name": one.name, "how": one.ended} for one in known if one.ended],
    }  # fmt: skip
