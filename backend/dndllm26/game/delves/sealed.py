"""Playing the device that keeps a chest shut: the moves the player makes on its card, a hint for a hero who
studies it, the hard way in, and the trap that goes off when it has been wrong too often."""

from __future__ import annotations

import random
import re
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character
from dndllm26.game.delves import puzzles
from dndllm26.game.delves import run as delves
from dndllm26.game.delves.puzzles import Device, State
from dndllm26.game.delves.run import Run
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.skills import skill_bonus

HINT_DC, FORCE_DC = 12, 20
STUDY = ("Investigation", "Arcana", "History", "Religion", "Nature")
_QUOTED = re.compile(r"[\"“]([^\"”]{2,80})[\"”]")
_ANSWERS = re.compile(
    r"\b(?:i (?:answer|reply|say)|(?:my|the) answer is|i give the answer)\b[:,]?\s*(?:that )?(?:it'?s |it is )?(?P<words>[^.!?]{2,60})",
    re.I,
)
_TO_THE_FACE = re.compile(r"\b(?:face|riddle|answer\w*|stone (?:mouth|lips))\b", re.I)


def _attempts(run: Run, room: int) -> tuple[int, list[dict[str, Any]]]:
    """How often it has gone off, and what has been done with it since."""
    done = run.devices.get(room, [])
    last = max((at for at, one in enumerate(done) if one["do"] == "sprung"), default=-1)
    return sum(one["do"] == "sprung" for one in done), done[last + 1 :]


def _device(run: Run) -> Device | None:
    room = run.room
    if not room.puzzle or room.id in run.unsealed:
        return None
    attempt, _done = _attempts(run, room.id)
    return puzzles.make(f"{run.plan.title}:{room.id}", room.puzzle, attempt)


def device(session: Session, campaign_id: int) -> Device | None:
    """The one in this room, while it still holds."""
    run = delves.current(session, campaign_id)
    if run is None or delves.chest_open(session, campaign_id, run):
        return None
    return _device(run)


def _moves(done: list[dict[str, Any]]) -> list[Any]:
    return [one["move"] for one in done if one["do"] == "move"]


def _best(hero: Character) -> str:
    return max(STUDY, key=lambda skill: skill_bonus(hero, skill))


def card(session: Session, campaign_id: int, run: Run) -> dict[str, Any] | None:
    """What the player sees of it. How it's solved stays here."""
    held = None if delves.chest_open(session, campaign_id, run) else _device(run)
    hero = next(
        (one for one in delves._party(session, campaign_id) if one.role == "protagonist"), None
    )
    if held is None or hero is None:
        return None
    attempt, done = _attempts(run, run.at)
    state = puzzles.after(held, _moves(done))
    studied = [one for one in done if one["do"] == "hint"]
    return {
        "kind": held.kind, "title": held.title, "ask": held.ask, "shown": held.shown, "attempt": attempt,
        "chest": run.room.chest, "state": _seen(state), "hint": studied[-1]["told"] if studied else "", "can_hint": not studied,
        "hint_skill": _best(hero), "hint_dc": HINT_DC, "force_dc": FORCE_DC, "watched": _watched(run),
    }  # fmt: skip


def _seen(state: State) -> dict[str, Any]:
    return {"now": state.now, "said": state.said, "left": state.left, "past": state.past}


def _watched(run: Run) -> bool:
    return run.dwells() and run.mood() not in {"asleep", "unaware"}


def _ready(session: Session, campaign_id: int) -> tuple[Run, Device, Character]:
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    run = delves.current(session, campaign_id)
    hero = next(
        (one for one in delves._party(session, campaign_id) if one.role == "protagonist"), None
    )
    held = device(session, campaign_id)
    if run is None or hero is None or held is None:
        raise ConflictError("There's no device here that still holds.")
    if active_encounter(session, campaign_id) or _watched(run):
        raise ConflictError("Not while somebody here is at your throat.")
    return run, held, hero


def act(
    session: Session, campaign_id: int, do: str, move: Any = None, *,
    dice: RandomSource | None = None,
) -> str:  # fmt: skip
    """A move on the card. Returns what came of it."""
    run, held, hero = _ready(session, campaign_id)
    note = {"move": _move, "hint": _hint, "force": _force}[do](
        session, campaign_id, run, held, hero, move, dice
    )
    session.commit()
    return note


def _move(
    session: Session, campaign_id: int, run: Run, held: Device, hero: Character, move: Any,
    dice: RandomSource | None,
) -> str:  # fmt: skip
    if not puzzles.fits(held, move):
        raise ValidationError("That isn't something this device understands.")
    _attempt, done = _attempts(run, run.at)
    delves._write(session, campaign_id, "device", room=run.at, do="move", move=move)
    state = puzzles.after(held, [*_moves(done), move])
    if state.solved:
        unaided = _attempt == 0 and not any(one["do"] == "hint" for one in done)
        return _open(session, campaign_id, run, held, f"{held.title}. {state.said}", "solved", unaided=unaided)  # fmt: skip
    if state.sprung:
        return _goes_off(session, campaign_id, run, held, hero, state.said, dice)
    return state.said


def _hint(
    session: Session, campaign_id: int, run: Run, held: Device, hero: Character, _move_: Any,
    dice: RandomSource | None,
) -> str:  # fmt: skip
    _attempt, done = _attempts(run, run.at)
    if any(one["do"] == "hint" for one in done):
        raise ConflictError("You've studied it already, and it won't tell you any more.")
    skill = _best(hero)
    total, shown = _check(hero, skill, dice)
    told = puzzles.hint(held, _moves(done)) if total >= HINT_DC else ""
    delves._write(session, campaign_id, "device", room=run.at, do="hint", told=told)
    return f"{shown}, against {HINT_DC}. {told or 'It keeps its secret.'}"


def _force(
    session: Session, campaign_id: int, run: Run, held: Device, hero: Character, _move_: Any,
    dice: RandomSource | None,
) -> str:  # fmt: skip
    total, shown = _check(hero, "Athletics", dice)
    if total < FORCE_DC:
        return _goes_off(session, campaign_id, run, held, hero, f"{shown}, against {FORCE_DC}. It holds.", dice)  # fmt: skip
    for way in run.room.ways:
        beyond = run.plan.rooms[way.to]
        if run.known(way) and run.dwells(beyond) and run.mood(beyond) in {"asleep", "busy"}:
            delves._write(session, campaign_id, "mood", room=beyond.id, mood="attack")
    said = f"{held.title}. {shown}, against {FORCE_DC}: stone cracks, and something inside it breaks. They'll have heard that next door."
    return _open(session, campaign_id, run, held, said, "broken")


def _check(hero: Character, skill: str, dice: RandomSource | None) -> tuple[int, str]:
    bonus = skill_bonus(hero, skill)
    natural = roll_formula("1d20", random_source=dice).total
    total = natural + bonus
    return total, f"{skill} {natural} {'+' if bonus >= 0 else '−'} {abs(bonus)} = {total}"


def _goes_off(
    session: Session, campaign_id: int, run: Run, held: Device, hero: Character, said: str,
    dice: RandomSource | None,
) -> str:  # fmt: skip
    """Its trap, and then it's set again: another riddle, other levers."""
    from dndllm26.game.harm import hurt
    from dndllm26.game.traps import TRAPS

    attempt, _done = _attempts(run, run.at)
    fits = [one for one in TRAPS if one.name in run.plan.theme.traps and not one.falls]
    fits = fits or [one for one in TRAPS if one.name == "poisoned darts"]
    trap = random.Random(f"{run.plan.title}:{run.at}:{attempt}").choice(fits)
    delves._write(session, campaign_id, "device", room=run.at, do="sprung")
    line = f"{said} {held.title} goes off: {delves._a(trap.name)}."
    delves._tell(session, campaign_id, line)
    party = delves._party(session, campaign_id)
    hurt(session, campaign_id, hero, party, trap, dice)
    delves._note(session, campaign_id, f"{held.title} went off, and has set itself anew.")
    return f"{line} It sets itself again, and it isn't the same as before."


def _open(
    session: Session, campaign_id: int, run: Run, held: Device, said: str, how: str, *,
    unaided: bool = False,
) -> str:  # fmt: skip
    """It lets go of the chest, and what's in there lies open. No commit."""
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.finds import lay_open, named
    from dndllm26.game.inspiration import award_inspiration

    delves._write(session, campaign_id, "unsealed", room=run.at, how=how)
    party = delves._party(session, campaign_id)
    items = delves.chest_holds(session, campaign_id, run)
    chest = run.room.chest
    line = f"{said} {chest[:1].upper() + chest[1:]} opens."
    level = max((one.level for one in party), default=1)
    delves._tell(session, campaign_id, f"{line} Here for the taking: {named(items, level)}. Say what you take, or use the card.")  # fmt: skip
    lay_open(session, campaign_id, items)
    delves._note(
        session, campaign_id,
        f"{held.title} has been {how}, and {chest} stands open. The hero found: {named(items, level)}.",
    )  # fmt: skip
    if how == "solved":
        if unaided:
            award_inspiration(session, campaign_id, f"solved {_the(held.title)} without help")
        award_deeds(session, campaign_id)
    return line


def _the(title: str) -> str:
    return title[:1].lower() + title[1:]


def by_magic(session: Session, campaign_id: int, run: Run) -> bool:
    """Knock does for it what it does for a lock. No commit."""
    held = device(session, campaign_id)
    if held is None or _watched(run):
        return False
    _open(session, campaign_id, run, held, f"{held.title}. Every part of it lets go at once, with a loud knock.", "opened by magic")  # fmt: skip
    return True


def answer_in_words(session: Session, campaign_id: int, action: str) -> bool:
    """ "I say to the face: 'an echo'": the answer to a riddle, given in the story. No commit."""
    run = delves.current(session, campaign_id)
    held = device(session, campaign_id) if run is not None else None
    if run is None or held is None or held.kind != "riddle" or _watched(run):
        return False
    quoted = _QUOTED.search(action)
    plain = _ANSWERS.search(re.sub(r"[\"“][^\"”]*[\"”]", " ", action))
    words = quoted[1] if quoted else plain["words"] if plain else ""
    if not words:
        return False
    _attempt, done = _attempts(run, run.at)
    good = puzzles.after(held, [words]).solved
    if not good and not (_TO_THE_FACE.search(action) and len(words.split()) <= 6):
        return False  # they were talking to somebody else
    hero = next(
        (one for one in delves._party(session, campaign_id) if one.role == "protagonist"), None
    )
    if hero is None:
        return False
    said = _move(session, campaign_id, run, held, hero, words, None)
    if not good:
        delves._note(session, campaign_id, f"The hero's answer was wrong. {said}")
    return True


def line_for(session: Session, campaign_id: int, run: Run) -> str:
    """For the storyteller: what stands there, and that it isn't the storyteller's to solve."""
    room = run.room
    if not room.puzzle:
        return ""
    held = device(session, campaign_id)
    title, look = puzzles.LOOKS[room.puzzle]
    if held is None:
        return f"Here too: {look}. It has been dealt with, and does nothing any more."
    words = f' It asks: "{held.shown["text"]}"' if held.kind == "riddle" else ""
    return (
        f"Here too: {look}. It keeps {room.chest} shut, and nothing else opens that.{words} The player works it on a card of its "
        f"own. Describe {_the(title)}. Don't solve it, don't hint at the answer, and don't open the chest."
    )
