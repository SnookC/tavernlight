"""What the moves of casters' paths do once chosen from the fight panel. When they're offered is in
path_acts.py with everyone else's; the table of moves is in path_moves.py.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from dndllm26.db.models import Character, Combatant
from dndllm26.game.allies import call_spirit
from dndllm26.game.casting import casting_by, spell_numbers
from dndllm26.game.caster_paths import STARS, bardic_die, lands_ward
from dndllm26.game.damage_types import temper
from dndllm26.game.edges import roll_swing, swing_edges
from dndllm26.game.path_fights import Scene, first, foe_saves, path_dc, too_big
from dndllm26.game.path_pools import left, spend
from dndllm26.game.scores import modifier
from dndllm26.game.spell_effects import cast, give_vigor
from dndllm26.game.spell_states import (
    add_state,
    defense,
    drop_state,
    hold,
    key_of,
    sheet_of,
    strike,
    write,
)
from dndllm26.game.wild_shape import leave_shape

WARD_DICE = 5  # the most sorcery points a Bastion of Law takes


def _party(scene: Scene) -> list[Combatant]:
    return [item for item in scene.everyone if item.side == "party" and not item.defeated]


def _names(items: Sequence[Combatant]) -> str:
    names = [item.name for item in items]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _other_lane(scene: Scene, hero: Combatant, how: str) -> None:
    hero.lane = "back" if hero.lane == "front" else "front"
    drop_state(hero, "restrained")
    scene.tell(f"{hero.name} {how} the {hero.lane} lane.")


def _hurt(
    scene: Scene, foes: Sequence[Combatant], amount: int, kind: str, *, save: str, dc: int
) -> tuple[list[str], list[Combatant]]:
    """An area's damage, half on a save: (how it went for each, who failed)."""
    parts, failed = [], []
    for foe in foes:
        made = foe_saves(scene, foe, save, dc)
        through, _verdict = temper(key_of(foe), amount // 2 if made else amount, (kind,))
        strike(foe, through)
        parts.append(f"{foe.name} for {through}{' (half)' if made else ''}"
                     + (" and drops it" if foe.defeated else ""))  # fmt: skip
        if not made:
            failed.append(foe)
    return parts, failed


def _state(state: str, line: str):
    def lay(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
        add_state(hero, state)
        scene.tell(line.format(hero=hero.name))

    return lay


# --- Bards ------------------------------------------------------------------------------------


def _dance_on(scene, hero, _character, _target, _total) -> None:
    _other_lane(scene, hero, "dances through it all to")


def _mantle(scene, hero, character, _target, total) -> None:
    friends = scene.party()[: max(1, modifier(character, "charisma"))]
    for friend in friends:
        give_vigor(friend, 2 * total)
    scene.tell(f"{hero.name} dazzles: {_names(friends)} gain{'s' if len(friends) == 1 else ''} "
               f"{2 * total} temporary HP (Mantle of Inspiration).")  # fmt: skip


def _command(scene, hero, character, target, _total) -> None:
    c = casting_by(scene.session, scene.encounter, hero, character, scene.everyone, "command",
                   scene.events, roll=scene.roll)  # fmt: skip
    cast(c, target)


def _majesty(scene, hero, character, target, total) -> None:
    add_state(hero, "majestic")
    scene.tell(f"{hero.name} puts on an unearthly majesty.")
    _command(scene, hero, character, target, total)


# --- Clerics ----------------------------------------------------------------------------------


def _preserve(scene, hero, character, _target, _total) -> None:
    pool, parts = 5 * character.level, []
    hurt = [item for item in _party(scene) if item.current_hp * 2 < item.max_hp]
    for friend in sorted(hurt, key=lambda item: item.current_hp / max(1, item.max_hp)):
        healed = min(pool, friend.max_hp // 2 - friend.current_hp)
        if healed <= 0:
            continue
        pool -= healed
        friend.current_hp += healed
        friend.death_successes = friend.death_failures = 0
        parts.append(f"{friend.name} {healed}")
    scene.tell(f"{hero.name} holds up a holy symbol, and wounds close (Preserve Life): "
               f"{', '.join(parts)} HP.")  # fmt: skip


def _war_priest(scene, hero, _character, target, _total) -> None:
    scene.swing(hero, target, "strikes for their god (War Priest)")


def _blessing(spell: str):
    def give(scene, hero, character, target, _total) -> None:
        c = casting_by(scene.session, scene.encounter, hero, character, scene.everyone, spell,
                       scene.events, roll=scene.roll)  # fmt: skip
        c.steadfast = True
        cast(c, target)

    return give


def _dawn(scene, hero, character, _target, total) -> None:
    dc = path_dc(character, "wisdom")
    parts, _failed = _hurt(scene, scene.foes(), total, "radiant", save="constitution", dc=dc)
    scene.tell(f"Dawn breaks around {hero.name}: it burns {', '.join(parts)}.")
    for item in _party(scene):
        drop_state(item, "in_darkness")


def _swap(scene, hero, _character, _target, _total) -> None:
    _other_lane(scene, hero, "trades places with their double and stands in")


# --- Druids -----------------------------------------------------------------------------------


def _leave(scene, hero, _character, _target, _total) -> None:
    leave_shape(hero, scene.events)


def _moonstep(scene, hero, _character, _target, _total) -> None:
    _other_lane(scene, hero, "steps through a moonbeam to")
    hold(hero, "poised", label="Moonlight Step")


def _lands_aid(scene, hero, character, target, total) -> None:
    dc = path_dc(character, "wisdom")
    beside = [foe for foe in scene.foes(target.lane) if foe is not target]
    parts, _failed = _hurt(scene, [target, *beside][:2], total, "necrotic", save="constitution",
                           dc=dc)  # fmt: skip
    scene.tell(f"Thorns burst up around {hero.name}'s foes: {', '.join(parts)} (Land's Aid).")
    hurt = [item for item in _party(scene) if item.current_hp < item.max_hp]
    if hurt:
        friend = min(hurt, key=lambda item: item.current_hp / max(1, item.max_hp))
        healed = min(total, friend.max_hp - friend.current_hp)
        friend.current_hp += healed
        friend.death_successes = friend.death_failures = 0
        scene.tell(f"Flowers open where {friend.name} stands: {healed} HP.")


def _sanctuary(scene, hero, character, _target, _total) -> None:
    ward = lands_ward(character)
    for item in _party(scene):
        add_state(item, "bulwark")
        sheet = sheet_of(item)
        sheet["shelter"] = ward
        write(item, sheet)
    scene.tell(f"Spectral trees rise around the party: +2 AC, and they keep {ward} off "
               "(Nature's Sanctuary).")  # fmt: skip


def _wave(scene, hero, character, target, _total) -> None:
    """The sea's blow: cold and a shove, at one foe, or two from level 14."""
    dc = path_dc(character, "wisdom")
    reach = scene.foes() if character.level >= 6 else scene.foes(target.lane)
    foes = [target, *(foe for foe in reach if foe is not target)]
    dice = f"{max(1, modifier(character, 'wisdom'))}d6"
    for foe in foes[: 2 if character.level >= 14 else 1]:
        if foe_saves(scene, foe, "constitution", dc):
            scene.tell(f"{foe.name} stands its ground against the wave.")
            continue
        hurt, _verdict = temper(key_of(foe), scene.d(dice), ("cold",))
        strike(foe, hurt)
        line = f"A wave breaks over {foe.name} for {hurt} cold damage"
        if foe.defeated:
            line += ", and it doesn't get up"
        elif foe.lane == "front" and not too_big(foe):
            foe.lane = "back"
            line += " and throws it to the back lane"
        scene.tell(line + ".")


def _sea(scene, hero, character, target, total) -> None:
    add_state(hero, "seastorm")
    if character.level >= 10:
        add_state(hero, "flying")
    scene.tell(f"Salt wind and spray whirl up around {hero.name} (Wrath of the Sea).")
    _wave(scene, hero, character, target, total)


def _constellation(state: str, line: str):
    def turn(scene, hero, character, target, total) -> None:
        for other in STARS:
            drop_state(hero, other)
        drop_state(hero, "flying")
        add_state(hero, state)
        if state == "dragonstar" and character.level >= 10:
            add_state(hero, "flying")
        scene.tell(line.format(hero=hero.name))
        if state == "archer" and target is not None:
            _arrow(scene, hero, character, target, total)

    return turn


def _arrow(scene, hero, character, target, _total) -> None:
    good, bad = swing_edges(hero, target, scene.everyone, melee=False, ranged=True)
    shot = roll_swing(spell_numbers(character)[0], good, bad, roll=scene.roll)
    natural = shot.rolls[0]
    if natural == 1 or (natural != 20 and shot.total < defense(target, target.armor_class)):
        scene.tell(f"{hero.name}'s bolt of starlight streaks past {target.name}.")
        return
    dice = "2d8" if character.level >= 10 else "1d8"
    amount = scene.d(dice) + (scene.d(dice) if natural == 20 else 0)
    amount += max(0, modifier(character, "wisdom"))
    hurt, _verdict = temper(key_of(target), amount, ("radiant",))
    strike(target, hurt)
    scene.tell(f"{hero.name}'s bolt of starlight hits {target.name} for {hurt} radiant damage"
               + (", and drops it." if target.defeated else "."))  # fmt: skip


# --- Sorcerers --------------------------------------------------------------------------------


def _soar(scene, hero, _character, _target, _total) -> None:
    first(hero, "soared")
    _other_lane(scene, hero, "flies to")


def _dragon(scene, hero, character, _target, _total) -> None:
    scene.everyone.append(
        call_spirit(scene.session, scene.encounter, character, hero, "draconic_spirit")
    )
    scene.tell(f"{hero.name} calls to their blood, and a dragon spirit answers.")


def _tides(scene, hero, _character, _target, _total) -> None:
    hold(hero, "poised", label="Tides of Chaos")
    scene.tell(f"{hero.name} lets chaos lean their way: advantage on the next attack.")


def _tamed(scene, hero, character, _target, _total) -> None:
    from dndllm26.game.surges import best_surge

    best_surge(scene, hero, character)


def _implode(scene, hero, character, _target, total) -> None:
    dc = path_dc(character, "charisma")
    parts, _failed = _hurt(scene, scene.foes("front"), total, "force", save="strength", dc=dc)
    hero.lane = "back"
    drop_state(hero, "restrained")
    scene.tell(f"{hero.name} is gone, and space closes over where they stood: "
               f"{', '.join(parts)} (Warping Implosion).")  # fmt: skip


def bastion_count(character: Character, hero: Combatant) -> int:
    return max(1, min(WARD_DICE, left(sheet_of(hero), character, "sorcery")))


def _bastion(scene, hero, character, target, total) -> None:
    friend = target or hero
    count = bastion_count(character, hero)
    sheet = sheet_of(hero)
    spend(sheet, character, "sorcery", count)
    write(hero, sheet)
    sheet = sheet_of(friend)
    sheet["bastion"] = total
    write(friend, sheet)
    scene.tell(f"Gears of light close around {friend.name}: a ward of {total} "
               f"({count} sorcery points).")  # fmt: skip


def _cavalcade(scene, hero, _character, _target, _total) -> None:
    pool, parts = 100, []
    for friend in sorted(_party(scene), key=lambda item: item.current_hp / max(1, item.max_hp)):
        healed = min(pool, friend.max_hp - friend.current_hp)
        pool -= healed
        friend.current_hp += healed
        if healed:
            friend.death_successes = friend.death_failures = 0
            parts.append(f"{friend.name} {healed} HP")
        for state in ("poisoned", "frightened", "terrified", "paralyzed", "blinded", "stunned"):
            drop_state(friend, state)
    scene.tell(f"Spirits of order march through and set things right: {', '.join(parts)}."
               if parts else "Spirits of order march through and set things right.")  # fmt: skip


# --- Warlocks ---------------------------------------------------------------------------------


def _fey_step(scene: Scene, hero: Combatant, how: str) -> list[Combatant]:
    """Misty Step: returns the foes left standing around where it began."""
    near = scene.foes("front") if hero.lane == "front" else []
    _other_lane(scene, hero, "vanishes in silver mist and steps out in")
    if how:
        scene.tell(how.format(hero=hero.name))
    return near or scene.foes("front")


def _refresh(scene, hero, _character, _target, total) -> None:
    _fey_step(scene, hero, "")
    pool = give_vigor(hero, total)
    scene.tell(f"The Feywild refreshes {hero.name}: {pool} temporary HP.")


def _taunt(scene, hero, character, _target, _total) -> None:
    dc = path_dc(character, "charisma")
    fooled = [foe for foe in _fey_step(scene, hero, "") if not foe_saves(scene, foe, "wisdom", dc)]
    for foe in fooled:
        hold(foe, "taunted", lasts="turn", by=hero.id, label="Taunting Step")
    scene.tell(f"Laughter hangs in the air: {_names(fooled)} can think of nobody but {hero.name}."
               if fooled else "Laughter hangs in the air, and nobody minds it.")  # fmt: skip


def _disappear(scene, hero, _character, _target, _total) -> None:
    _fey_step(scene, hero, "")
    add_state(hero, "vanished")
    scene.tell(f"Nobody can see {hero.name}.")


def _dread(scene, hero, character, _target, total) -> None:
    dc = path_dc(character, "charisma")
    parts = []
    for foe in _fey_step(scene, hero, ""):
        if foe_saves(scene, foe, "wisdom", dc):
            continue
        hurt, _verdict = temper(key_of(foe), total, ("psychic",))
        strike(foe, hurt)
        parts.append(f"{foe.name} for {hurt}{' and drops it' if foe.defeated else ''}")
    scene.tell(f"The mist screams at {', '.join(parts)} (Dreadful Step)."
               if parts else "The mist screams, and nobody flinches.")  # fmt: skip


def light_dice(character: Character, hero: Combatant, everyone: Sequence[Combatant]) -> int:
    """How many of the pool's dice a healing takes: what the worst wound needs, and no more."""
    lost = max((item.max_hp - item.current_hp for item in everyone
                if item.side == "party" and not item.defeated), default=0)  # fmt: skip
    have = left(sheet_of(hero), character, "healing_light")
    return max(1, min(have, max(1, modifier(character, "charisma")), -(-lost * 2 // 7)))


def _healing_light(scene, hero, character, target, total) -> None:
    friend = target or hero
    count = light_dice(character, hero, scene.everyone)
    sheet = sheet_of(hero)
    spend(sheet, character, "healing_light", count)
    write(hero, sheet)
    healed = min(friend.max_hp - friend.current_hp, total)
    friend.current_hp += healed
    friend.death_successes = friend.death_failures = 0
    whom = "" if friend is hero else f" to {friend.name}"
    scene.tell(f"{hero.name} restores {healed} HP{whom} (Healing Light, {count}d6).")


def _clairvoyant(scene, hero, character, target, _total) -> None:
    if foe_saves(scene, target, "wisdom", path_dc(character, "charisma")):
        scene.tell(f"{target.name} throws {hero.name} out of its mind.")
        return
    hold(target, "read", by=hero.id, label="Clairvoyant Combatant")
    scene.tell(f"{hero.name} knows what {target.name} will do before it does.")


def _thrall(scene, hero, character, _target, _total) -> None:
    thrall = call_spirit(scene.session, scene.encounter, character, hero, "aberrant_spirit")
    give_vigor(thrall, character.level + max(0, modifier(character, "charisma")))
    scene.everyone.append(thrall)
    scene.tell(f"{hero.name} opens a door, and something with too many eyes comes through.")


# --- Wizards ----------------------------------------------------------------------------------


def _portent(scene, hero, character, target, _total) -> None:
    from dndllm26.game.portents import use_portent, worst_portent

    value = worst_portent(sheet_of(hero))
    if value is None:
        return
    first(hero, "portent")
    sheet = sheet_of(hero)
    use_portent(sheet, value)
    write(hero, sheet)
    hold(target, "foretold", amount=value, label="Portent")
    scene.tell(f"{hero.name} has seen this: {target.name}'s next save will be a {value}.")


def _phantasm(scene, hero, character, _target, _total) -> None:
    scene.everyone.append(
        call_spirit(scene.session, scene.encounter, character, hero, "phantom_beast")
    )
    scene.tell(f"{hero.name} sketches a beast in the air, and it leaps out of the drawing.")


CASTER_ACTS: dict[str, Any] = {
    "inspiring_movement": _dance_on,
    "mantle_of_inspiration": _mantle,
    "mantle_of_majesty": _majesty,
    "majestic_command": _command,
    "unbreakable_majesty": _state(
        "unbreakable", "{hero} is suddenly very hard to look at, and harder to strike."
    ),
    "preserve_life": _preserve,
    "war_priest": _war_priest,
    "blessing_of_the_blade": _blessing("spiritual_weapon"),
    "blessing_of_the_shield": _blessing("shield_of_faith"),
    "radiance_of_the_dawn": _dawn,
    "corona_of_light": _state("corona", "{hero} shines like noon, and foes throw up their hands."),
    "invoke_duplicity": _state("duplicity", "There are two of {hero}, and nobody can say which."),
    "transposition": _swap,
    "leave_shape": _leave,
    "moonlight_step": _moonstep,
    "lands_aid": _lands_aid,
    "natures_sanctuary": _sanctuary,
    "wrath_of_the_sea": _sea,
    "sea_wave": _wave,
    "starry_archer": _constellation("archer", "Stars burn in {hero}'s skin: the Archer."),
    "starry_chalice": _constellation("chalice", "Stars burn in {hero}'s skin: the Chalice."),
    "starry_dragon": _constellation("dragonstar", "Stars burn in {hero}'s skin: the Dragon."),
    "starry_arrow": _arrow,
    "turn_archer": _constellation("archer", "The stars in {hero}'s skin turn to the Archer."),
    "turn_chalice": _constellation("chalice", "The stars in {hero}'s skin turn to the Chalice."),
    "turn_dragon": _constellation("dragonstar", "The stars in {hero}'s skin turn to the Dragon."),
    "take_wing": _soar,
    "dragon_wings": _state("flying", "Wings of a dragon unfold from {hero}'s back."),
    "dragon_companion": _dragon,
    "tides_of_chaos": _tides,
    "tamed_surge": _tamed,
    "revelation": _state("flying", "{hero}'s body forgets which way is down."),
    "implosion": _implode,
    "bastion_of_law": _bastion,
    "trance_of_order": _state("trance", "Everything around {hero} falls into step."),
    "cavalcade": _cavalcade,
    "hurl_through_hell": _state("hellbound", "{hero}'s next blow has a door behind it."),
    "refreshing_step": _refresh,
    "taunting_step": _taunt,
    "disappearing_step": _disappear,
    "dreadful_step": _dread,
    "healing_light": _healing_light,
    "clairvoyant_combatant": _clairvoyant,
    "create_thrall": _thrall,
    "overchannel": _state("overchannel", "{hero} opens every channel at once."),
    "portent": _portent,
    "phantasmal_creature": _phantasm,
}


def caster_dice(
    key: str, character: Character, hero: Combatant, everyone: Sequence[Combatant] = ()
) -> str:  # fmt: skip
    """What the player rolls for these moves, or '' when there's nothing to roll."""
    level = character.level
    if key == "mantle_of_inspiration":
        return bardic_die(character)
    if key == "radiance_of_the_dawn":
        return f"2d10+{level}"
    if key == "lands_aid":
        return f"{4 if level >= 14 else 3 if level >= 10 else 2}d6"
    if key == "implosion":
        return "3d10"
    if key == "bastion_of_law":
        return f"{bastion_count(character, hero)}d8"
    if key == "refreshing_step":
        return "1d10"
    if key == "dreadful_step":
        return "2d10"
    if key == "healing_light":
        return f"{light_dice(character, hero, everyone or [hero])}d6"
    return ""
