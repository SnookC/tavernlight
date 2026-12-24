"""Wild Magic: what happens when a sorcerer's spell gets away from them.

The d20 after a spell cast with a slot, the surge on a 20 and the sorts of thing that follow are the
2024 rules'; the table here is our own, cut to what can happen in a fight. A Sorcerer who has
learned to steer it (level 14) rolls twice and keeps the better.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dndllm26.db.models import Character, Combatant
from dndllm26.game.damage_types import temper
from dndllm26.game.edges import conditions_of
from dndllm26.game.path_fights import Scene
from dndllm26.game.path_pools import left, most
from dndllm26.game.spell_states import (
    add_state,
    drop_state,
    hold,
    key_of,
    sheet_of,
    strike,
    write,
)

SURGES_ON = 20
Effect = Callable[[Scene, Combatant, Character], None]


@dataclass(frozen=True)
class Surge:
    line: str
    worth: Callable[[Scene, Combatant], int]  # how good it is right now, for whoever may choose
    does: Effect | None = None


def _flat(value: int) -> Callable[[Scene, Combatant], int]:
    return lambda _scene, _hero: value


def _hurt(scene: Scene, hero: Combatant) -> int:
    return 9 if hero.current_hp * 2 <= hero.max_hp else 5 if hero.current_hp < hero.max_hp else 1


def _crowd(scene: Scene, _hero: Combatant) -> int:
    return min(9, 5 + len(scene.foes()))


def _lay(state: str) -> Effect:
    return lambda _scene, hero, _character: add_state(hero, state)


def _cast(spell: str, *, slot: int = 0) -> Effect:
    def go(scene: Scene, hero: Combatant, character: Character) -> None:
        from dndllm26.game.casting import casting_by
        from dndllm26.game.spell_effects import cast, fits
        from dndllm26.game.spells import SPELLS

        c = casting_by(scene.session, scene.encounter, hero, character, scene.everyone, spell,
                       scene.events, extra=max(0, slot - SPELLS[spell].level),
                       roll=scene.roll)  # fmt: skip
        c.steadfast = True
        foes = [foe for foe in scene.foes() if fits(spell, foe)]
        target = max(foes, key=lambda foe: foe.current_hp, default=None)
        cast(c, hero if SPELLS[spell].does == "ward" else target)

    return go


def _bolts(scene: Scene, _hero: Combatant, _character: Character) -> None:
    parts = []
    for foe in scene.foes()[:3]:
        hurt, _verdict = temper(key_of(foe), scene.d("4d10"), ("lightning",))
        strike(foe, hurt)
        parts.append(f"{foe.name} {hurt}{' and falls' if foe.defeated else ''}")
    scene.tell(f"The lightning finds {', '.join(parts) or 'nobody'}.")


def _drain(scene: Scene, hero: Combatant, _character: Character) -> None:
    total, parts = 0, []
    for foe in scene.foes()[:3]:
        hurt, _verdict = temper(key_of(foe), scene.d("1d10"), ("necrotic",))
        strike(foe, hurt)
        total += hurt
        parts.append(f"{foe.name} {hurt}{' and falls' if foe.defeated else ''}")
    healed = min(total, hero.max_hp - hero.current_hp)
    hero.current_hp += healed
    scene.tell(f"It takes from {', '.join(parts) or 'nobody'}, and {hero.name} recovers "
               f"{healed} HP.")  # fmt: skip


def _mend(scene: Scene, hero: Combatant, _character: Character) -> None:
    healed = min(scene.d("2d10"), hero.max_hp - hero.current_hp)
    hero.current_hp += healed
    scene.tell(f"{hero.name} recovers {healed} HP.")


def _points(_scene: Scene, hero: Combatant, character: Character) -> None:
    sheet = sheet_of(hero)
    if most(character, "sorcery"):
        sheet.setdefault("path_used", {})["sorcery"] = 0
        write(hero, sheet)


def _slot(scene: Scene, hero: Combatant, character: Character) -> None:
    from dndllm26.game.catalog import magic_of, spell_slots

    sheet, full = sheet_of(hero), spell_slots(magic_of(character), character.level)
    slots = {**full, **sheet.get("spell_slots", {})}
    spent = [one for one in sorted(full, key=int) if int(slots[one]) < full[one]]
    if spent:
        slots[spent[0]] = int(slots[spent[0]]) + 1
        sheet["spell_slots"] = slots
        write(hero, sheet)
        scene.tell(f"A level {spent[0]} slot comes back.")


def _elsewhere(scene: Scene, hero: Combatant, _character: Character) -> None:
    hero.lane = "back" if hero.lane == "front" else "front"
    drop_state(hero, "restrained")
    scene.tell(f"{hero.name} is in the {hero.lane} lane.")


def _unseen(scene: Scene, _hero: Combatant, _character: Character) -> None:
    for friend in scene.party()[:4]:
        add_state(friend, "invisible")


def _dazzle(scene: Scene, _hero: Combatant, _character: Character) -> None:
    for foe in scene.foes("front"):
        hold(foe, "blinded", lasts="turn", label="Wild Magic")


def _poison(scene: Scene, hero: Combatant, _character: Character) -> None:
    everyone = [*scene.foes(), *scene.party()]
    chosen = everyone[scene.d(f"1d{len(everyone)}") - 1]
    add_state(chosen, "poisoned")
    scene.tell(f"{chosen.name} turns green: poisoned.")


def _afraid(_scene: Scene, hero: Combatant, _character: Character) -> None:
    hold(hero, "frightened", lasts="turn", label="Wild Magic")


def _again(_scene: Scene, hero: Combatant, _character: Character) -> None:
    sheet = sheet_of(hero)
    sheet["surge_ready"] = True  # the same as an Action Surge: one more action this turn
    write(hero, sheet)


def _friend(scene: Scene, hero: Combatant, character: Character) -> None:
    from dndllm26.game.allies import call_flumph

    scene.everyone.append(call_flumph(scene.session, scene.encounter, hero))


SURGES: tuple[Surge, ...] = (
    Surge("Music nobody is playing follows {hero} about.", _flat(1)),
    Surge("{hero}'s hair turns blue and stands on end.", _flat(1)),
    Surge("A flumph drifts out of nowhere, very pleased to help.", _flat(5), _friend),
    Surge("Every breath knits {hero}'s wounds: 5 HP a turn.", _hurt, _lay("knitting")),
    Surge("The air holds its breath: the next save against {hero}'s magic will be a hard one.",
          _flat(5), _lay("unsettling")),
    Surge("Power piles up behind {hero}'s eyes: the next damage spell does the most it can.",
          _flat(7), _lay("brimming")),
    Surge("{hero}'s skin turns to something that light slides off: half damage from everything.",
          _flat(7), _lay("proof")),
    Surge("{hero} is a potted plant until their next turn. Blows do double.", _flat(0),
          _lay("plant")),
    Surge("Gravity lets go of {hero}: changing lanes is free now.", _flat(3), _lay("flying")),
    Surge("The whole party fades from sight.", _flat(8), _unseen),
    Surge("A shield of light hangs in the air beside {hero}: +2 AC.", _flat(4), _lay("bulwark")),
    Surge("Time hiccups, and {hero} has another action.", _flat(8), _again),
    Surge("A bead of fire flies from {hero}'s mouth.", _crowd, _cast("fireball")),
    Surge("Darts of light pour from {hero}'s sleeves.", _flat(6), _cast("magic_missile", slot=5)),
    Surge("Copies of {hero} step out of the air.", _flat(6), _cast("mirror_image")),
    Surge("A cloud of colours rolls over the foes.", _crowd, _cast("confusion")),
    Surge("Something behind {hero} is terrifying, and only they can see it.", _flat(0), _afraid),
    Surge("{hero} is somewhere else.", _flat(2), _elsewhere),
    Surge("A sour green smell goes through the room.", _flat(2), _poison),
    Surge("Light blazes from {hero}, and whoever is close goes blind.", _flat(6), _dazzle),
    Surge("Shadows reach out of {hero}'s and grab.", _hurt, _drain),
    Surge("Lightning jumps from {hero}'s fingers.", _crowd, _bolts),
    Surge("Warmth runs through {hero}.", _hurt, _mend),
    Surge("Sparks run back up {hero}'s arms.", _flat(4), _slot),
    Surge("{hero}'s magic is as fresh as in the morning: every sorcery point is back.", _flat(4),
          _points),
)  # fmt: skip


def _happen(scene: Scene, hero: Combatant, character: Character, surge: Surge) -> None:
    scene.tell(f"Wild magic! {surge.line.format(hero=hero.name)}")
    if surge.does is not None:
        surge.does(scene, hero, character)
    for item in scene.everyone:
        scene.session.add(item)


def _roll(scene: Scene) -> Surge:
    return SURGES[scene.d(f"1d{len(SURGES)}") - 1]


def surge(scene: Scene, hero: Combatant, character: Character) -> None:
    """One surge; from level 14, the better of two."""
    found = _roll(scene)
    if character.level >= 14:
        found = max(found, _roll(scene), key=lambda one: one.worth(scene, hero))
    _happen(scene, hero, character, found)


def surge_after(scene: Scene, hero: Combatant, character: Character) -> None:
    """After a spell cast with a slot: for certain if Tides of Chaos were used, else on a 20."""
    sheet = sheet_of(hero)
    if not left(sheet, character, "tides"):
        sheet["path_used"]["tides"] = 0
        write(hero, sheet)
        scene.tell(f"The tides come in again around {hero.name}.")
        surge(scene, hero, character)
    elif scene.d("1d20") >= SURGES_ON:
        surge(scene, hero, character)


def best_surge(scene: Scene, hero: Combatant, character: Character) -> None:
    """Tamed Surge: whichever helps most."""
    states = conditions_of(hero)
    fresh = [one for one in SURGES if "another action" not in one.line]
    if "proof" in states:
        fresh = [one for one in fresh if "half damage" not in one.line]
    _happen(scene, hero, character, max(fresh, key=lambda one: one.worth(scene, hero)))
