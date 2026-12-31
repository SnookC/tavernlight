"""The three magical contagions of the 2024 book (Gameplay Toolbox): Cackle Fever, Sewer Plague and Sight
Rot. How they're caught, what they do, and how they're fought off.

What a hero has is written in their sheet (`resources["plague"]`), and its name stands with their
conditions once it shows."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, Combatant, Turn, WorldState
from dndllm26.game.dice import RandomSource, roll_formula

KEY, IMMUNE = "plague", "plague_immune"
KEPT = (KEY, IMMUNE)
YEAR, RECUPERATION = 365, 3
PLAGUE_DICE: RandomSource | None = None  # tests swap in fixed dice


@dataclass(frozen=True)
class Plague:
    name: str
    catch: int  # the DC to not catch it
    fight: int  # the DC to fight it off
    at_once: bool  # shows at once, or 1d4 days later
    does: str


PLAGUES = {
    one.name: one
    for one in (
        Plague("cackle fever", 10, 13, False,
               "a level of exhaustion that no sleep takes away, and helpless laughter (1d10 psychic) at a wound. "
               "Constitution save, DC 13, after each long rest: three made, and it's over"),
        Plague("sewer plague", 11, 11, False,
               "a level of exhaustion; nights that heal nothing, and hit dice that heal half. Constitution save, "
               "DC 11, each dawn: a level more, or one less, and it's over at none"),
        Plague("sight rot", 15, 0, True,
               "blind until Lesser Restoration or Heal ends it, or three days of ointment made with a herbalism kit"),
    )
}  # fmt: skip
CARRIERS = frozenset({"rat", "giant_rat", "swarm_of_rats", "otyugh", "wererat"})
ONE_IN = 4  # one pack of rats in four carries it
_FILTH = re.compile(
    r"\b(?:sewage|sewer water|raw filth|offal|foul(?:ed)? water|muck of the sewer\w*)\b", re.I
)
_SEWERS = re.compile(
    r"\b(?:sewers?|cesspit|cesspool|refuse heap|midden|dung heap|garbage pit)\b", re.I
)
_WADES = re.compile(r"\b(?:wad(?:e|es|ing)|swim|swims|swimming|crawl\w*|plunge\w*|dive\w*|jump\w*) (?:\w+ ){0,5}?"
                    r"(?:sewage|sewer|filth|muck|sludge|refuse|cess\w*)\b", re.I)  # fmt: skip


def _sheet(hero: Character) -> dict[str, Any]:
    return json.loads(hero.resources_json or "{}")


def _states(hero: Character) -> list[str]:
    return list(json.loads(hero.conditions_json or "[]"))


def _write(hero: Character, sheet: dict[str, Any], states: Sequence[str]) -> None:
    hero.resources_json = json.dumps(sheet)
    hero.conditions_json = json.dumps(sorted(set(states)))


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(col(Character.id))
    ))  # fmt: skip


def _note(session: Session, campaign_id: int, line: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))


def named_in(words: str) -> str:
    """The contagion that these words name, or ""."""
    low = " ".join((words or "").casefold().split())
    return next((name for name in PLAGUES if name in low), "")


def has(hero: Character) -> str:
    return str((_sheet(hero).get(KEY) or {}).get("name", ""))


def showing(hero: Character) -> str:
    """The contagion, once it has broken out."""
    held = _sheet(hero).get(KEY) or {}
    return str(held["name"]) if held.get("shows") else ""


def _save(
    hero: Character, party: Iterable[Character], name: str, dc: int, dice: RandomSource | None
) -> tuple[bool, str]:
    from dndllm26.game.saves import story_save

    lifted = "three days in bed" if (_sheet(hero).get(KEY) or {}).get("rested") else ""
    total, why = story_save(hero, party, "constitution", name, dice, lifted=lifted)
    return total >= dc, f"Constitution save {total} against DC {dc}{why}"


def expose(
    session: Session, campaign_id: int, hero: Character, name: str, how: str,
    dice: RandomSource | None = None,
) -> str:  # fmt: skip
    """A hero meets a contagion: the save, and what comes of it. Returns the line, or "". No commit."""
    from dndllm26.game.clock import current_time

    plague, day = PLAGUES[name], current_time(session, campaign_id)[0]
    sheet = _sheet(hero)
    if sheet.get(KEY) or hero.current_hp <= 0 or int((sheet.get(IMMUNE) or {}).get(name, 0)) > day:
        return ""
    if name == "cackle fever" and hero.ancestry.casefold() == "gnome":
        return ""  # strangely immune
    dice = dice or PLAGUE_DICE
    made, said = _save(hero, _party(session, campaign_id), name, plague.catch, dice)
    if made:
        line = f"{hero.name} doesn't catch {name} from {how} ({said})."
        _note(session, campaign_id, line)
        return line
    wait = 0 if plague.at_once else roll_formula("1d4", random_source=dice).total
    sheet[KEY] = {"name": name, "onset": day + wait, "saves": 0}
    _write(hero, sheet, _states(hero))
    line = f"{hero.name} catches {name} from {how} ({said})."
    if wait:
        line += " It will show in a few days."
    _note(session, campaign_id, line)
    session.add(hero)
    if not wait:
        _breaks_out(session, campaign_id, hero)
    return line


def _breaks_out(session: Session, campaign_id: int, hero: Character) -> None:
    from dndllm26.game.exhaustion import add_exhaustion

    sheet = _sheet(hero)
    held = sheet[KEY]
    held["shows"] = True
    states = [*_states(hero), held["name"]]
    if held["name"] == "sight rot":
        states.append("blinded")
    _write(hero, sheet, states)
    _note(session, campaign_id,
          f"{held['name'].capitalize()} breaks out in {hero.name}: {PLAGUES[held['name']].does}.")  # fmt: skip
    if held["name"] != "sight rot":
        add_exhaustion(session, hero, cause=held["name"])
    session.add(hero)


def _over(hero: Character, day: int = 0) -> None:
    sheet = _sheet(hero)
    held = sheet.pop(KEY, None) or {}
    name = held.get("name", "")
    if name == "cackle fever":
        sheet[IMMUNE] = {**(sheet.get(IMMUNE) or {}), name: day + YEAR}
    gone = {name, "blinded"} if name == "sight rot" else {name}
    _write(hero, sheet, [one for one in _states(hero) if one not in gone])


# --- Days and nights -------------------------------------------------------------------------------
def dawns(session: Session, campaign_id: int, before: int, day: int) -> None:
    """The mornings since `before`: what was brewing breaks out, and Sewer Plague gets its save."""
    from dndllm26.game.exhaustion import add_exhaustion, exhaustion_level

    party = _party(session, campaign_id)
    for hero in party:
        for morning in range(before + 1, day + 1):
            held = _sheet(hero).get(KEY)
            if not held or hero.current_hp <= 0:
                break
            if not held.get("shows"):
                if morning >= int(held.get("onset", 0)):
                    _breaks_out(session, campaign_id, hero)
                continue
            if held["name"] != "sewer plague":
                continue
            made, said = _save(
                hero, party, "sewer plague", PLAGUES["sewer plague"].fight, PLAGUE_DICE
            )
            level = add_exhaustion(session, hero, -1 if made else 1, cause="sewer plague")
            if level <= 0:
                _over(hero, morning)
                _note(session, campaign_id, f"{hero.name} is rid of sewer plague ({said}).")
            elif exhaustion_level(hero) >= 6:
                break
            else:
                _note(
                    session, campaign_id,
                    f"Sewer plague in {hero.name}: {'a little better' if made else 'worse'}, exhaustion level "
                    f"{level} ({said}).",
                )  # fmt: skip
        session.add(hero)
    session.flush()


def keeps_from_sleep(hero: Character) -> bool:
    """Sewer Plague: while the exhaustion lasts, a long rest gives back neither HP nor strength."""
    from dndllm26.game.exhaustion import exhaustion_level

    return showing(hero) == "sewer plague" and exhaustion_level(hero) > 0


def after_sleep(
    session: Session, campaign_id: int, hero: Character, was: Sequence[str], tired: int, nights: int
) -> list[str]:
    """A long rest is over, and the sheet has been made new: what a contagion doesn't let go of is put back
    (`tired`: the exhaustion of the evening before), and Cackle Fever gets its save. Returns lines."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.exhaustion import add_exhaustion, exhaustion_level

    held = _sheet(hero).get(KEY)
    if not held:
        return []
    said: list[str] = []
    name, day = held["name"], current_time(session, campaign_id)[0]
    if held.get("shows"):
        states = [*_states(hero), name]
        if name == "sight rot" and "blinded" in was:
            states.append("blinded")
        _write(hero, _sheet(hero), states)
        if name == "sewer plague" and exhaustion_level(hero) < tired:
            add_exhaustion(session, hero, tired - exhaustion_level(hero))
        if name == "cackle fever" and exhaustion_level(hero) < 1:
            add_exhaustion(session, hero)
    party = _party(session, campaign_id)
    if nights >= RECUPERATION:
        lifted, how = _save(hero, party, name, 15, PLAGUE_DICE)
        sheet = _sheet(hero)
        sheet[KEY]["rested"] = lifted
        _write(hero, sheet, _states(hero))
        said.append(
            f"{hero.name} has stayed in bed ({how}): "
            + ("advantage against the contagion for a day." if lifted else "it hasn't helped.")
        )
    if name == "cackle fever" and held.get("shows"):
        for _night in range(nights):
            made, how = _save(hero, party, name, PLAGUES[name].fight, PLAGUE_DICE)
            sheet = _sheet(hero)
            if made:
                sheet[KEY]["saves"] = int(sheet[KEY].get("saves", 0)) + 1
            done = sheet[KEY].get("saves", 0)
            _write(hero, sheet, _states(hero))
            if done >= 3:
                add_exhaustion(session, hero, -1)
                _over(hero, day)
                said.append(
                    f"{hero.name} is over cackle fever ({how}), and can't catch it for a year."
                )
                break
            said.append(f"Cackle fever in {hero.name}: {how}, {done} of 3 made.")
    return said


def spreads(session: Session, campaign_id: int) -> None:
    """A night beside somebody with Cackle Fever."""
    party = _party(session, campaign_id)
    sick = next((one for one in party if showing(one) == "cackle fever"), None)
    for friend in party if sick else []:
        if friend is not sick and not has(friend):
            expose(session, campaign_id, friend, "cackle fever", f"{sick.name}'s laughing")


# --- What ends Sight Rot ---------------------------------------------------------------------------
def settle(hero: Character) -> str:
    """After Lesser Restoration or Heal: eyes that see again have no rot left in them."""
    if has(hero) == "sight rot" and "blinded" not in _states(hero):
        _over(hero)
        return f"The sight rot is out of {hero.name}'s eyes."
    return ""


_OINTMENT = re.compile(r"\b(?:ointment|salve|poultice)\b", re.I)
_MAKES = re.compile(
    r"\b(?:make|mix|brew|prepare|apply|put|smear|rub|use|treat|dab|craft)\w*\b", re.I
)


def ointment(session: Session, campaign_id: int, action: str) -> str:
    """ "I mix an ointment for my eyes": an hour with a herbalism kit keeps Sight Rot down for a day; the
    third dose ends it. Returns the line for the story, or "". No commit."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.inventory import parse_entry

    if "?" in action or not (_OINTMENT.search(action) and _MAKES.search(action)):
        return ""
    party, day = _party(session, campaign_id), current_time(session, campaign_id)[0]
    patient = next((one for one in party if has(one) == "sight rot"), None)
    if patient is None:
        return ""
    if not any(
        "herbalism kit" in parse_entry(str(item))[0].casefold()
        for one in party for item in json.loads(one.inventory_json or "[]")
    ):  # fmt: skip
        return "An ointment against sight rot takes a herbalism kit, and nobody has one."
    sheet = _sheet(patient)
    held = sheet[KEY]
    if int(held.get("salved", -1)) >= day:
        return f"There is ointment on {patient.name}'s eyes already: it lasts the day."
    held["salved"], held["doses"] = day, int(held.get("doses", 0)) + 1
    _write(patient, sheet, [one for one in _states(patient) if one != "blinded"])
    session.add(patient)
    if held["doses"] >= 3:
        _over(patient)
        return f"The third dose of ointment: the sight rot is out of {patient.name}'s eyes."
    return (
        f"An hour's work with the herbalism kit: the ointment keeps the sight rot down, and {patient.name} sees "
        f"for a day (dose {held['doses']} of 3)."
    )


def wears_off(session: Session, campaign_id: int, day: int) -> None:
    """Yesterday's ointment is gone."""
    for hero in _party(session, campaign_id):
        held = _sheet(hero).get(KEY) or {}
        if held.get("name") == "sight rot" and "salved" in held and int(held["salved"]) < day:
            if "blinded" not in _states(hero):
                _write(hero, _sheet(hero), [*_states(hero), "blinded"])
                session.add(hero)
                _note(
                    session,
                    campaign_id,
                    f"The ointment has worn off, and {hero.name} is blind again.",
                )


# --- Where they're caught --------------------------------------------------------------------------
def in_the_filth(session: Session, campaign_id: int, action: str) -> str:
    """Wading through a sewer is enough: once a day."""
    from dndllm26.game.clock import current_time

    if "?" in action or not _WADES.search(re.sub(r"[\"“][^\"”]*[\"”]", " ", action)):
        return ""
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    if state is None or not _SEWERS.search(f"{state.current_location} {action}"):
        return ""
    hero = next((one for one in _party(session, campaign_id) if one.role == "protagonist"), None)
    day = current_time(session, campaign_id)[0]
    if hero is None or int(_sheet(hero).get("waded", 0)) == day:
        return ""
    hero.resources_json = json.dumps({**_sheet(hero), "waded": day})
    session.add(hero)
    return expose(session, campaign_id, hero, "sewer plague", "the filth")


def from_the_story(session: Session, campaign_id: int, hero: Character, words: str) -> bool:
    """The GM's own word for it: "Ash: sight rot", or a wound "from the sewage". True if it was one."""
    name = named_in(words) or ("sewer plague" if _FILTH.search(words or "") else "")
    if not name:
        return False
    how = {"sight rot": "the water", "sewer plague": "the filth"}.get(name, "what they drank")
    expose(session, campaign_id, hero, name, how)
    return True


def after_the_fight(
    session: Session, campaign_id: int, fallen: Sequence[str], heroes: Sequence[Combatant]
) -> None:
    """Rats and otyughs carry Sewer Plague, and give it to whoever they've bitten."""
    beasts = [key for key in fallen if key in CARRIERS]
    if not beasts:
        return
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    foul = "otyugh" in beasts or bool(state and _SEWERS.search(state.current_location))
    if not foul and roll_formula(f"1d{ONE_IN}", random_source=PLAGUE_DICE).total != 1:
        return
    who = "the otyugh" if "otyugh" in beasts else "the rats"
    for one in heroes:
        hero = session.get(Character, one.character_id) if one.character_id else None
        if hero is not None and one.current_hp < one.max_hp:
            expose(session, campaign_id, hero, "sewer plague", f"{who}'s bites")


# --- In a fight ------------------------------------------------------------------------------------
LAUGH_DC = 13


def laughs(
    session: Session, target: Combatant, events: list[str], dice: RandomSource | None = None
) -> bool:
    """Cackle Fever: a wound may set the hero laughing, and that hurts."""
    from dndllm26.game.spell_states import add_state, conditions_of

    hero = session.get(Character, target.character_id) if target.character_id else None
    if hero is None or target.current_hp <= 0 or showing(hero) != "cackle fever":
        return False
    if "laughing" in conditions_of(target):
        return False
    party = _party(session, hero.campaign_id)
    made, how = _save(hero, party, "cackle fever", LAUGH_DC, dice or PLAGUE_DICE)
    if made:
        return False
    hurt = roll_formula("1d10", random_source=dice or PLAGUE_DICE).total
    target.current_hp = max(0, target.current_hp - hurt)
    if target.current_hp:
        add_state(target, "laughing")
    events.append(
        f"The fever makes {target.name} laugh till it hurts: {hurt} psychic damage ({how})."
    )
    return True
