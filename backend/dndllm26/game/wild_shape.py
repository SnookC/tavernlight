"""Wild Shape by the 2024 rules: a druid keeps their own hit points and wits and takes on a beast's
armour and attacks, with temporary hit points on top.

What a druid can become goes by level: beasts of challenge 1/4 from level 2, 1/2 from 4, 1 from 8.
The Circle of the Moon reaches further (a third of their level) and is harder to hit and to hurt.
"""

from __future__ import annotations

from dataclasses import dataclass

from dndllm26.db.models import Character, Combatant
from dndllm26.game.edges import conditions_of
from dndllm26.game.scores import modifier
from dndllm26.game.spell_effects import give_vigor
from dndllm26.game.spell_states import add_state, drop_state, sheet_of, write
from dndllm26.game.subclasses import subclass_of

SHAPE = "wild_shape"  # the state on the fighter
FORM, FORM_AC = "wild_form", "wild_ac"  # on the fighter's sheet
FLIES_FROM = 8
SPEAKS_FROM = 18  # Beast Spells


@dataclass(frozen=True)
class Form:
    name: str
    challenge: float
    ac: int
    attack: int
    damage: str
    kind: str = "piercing"
    swings: int = 1
    topples: bool = False  # whoever it hits goes down
    pack: bool = False  # advantage beside a friend
    venom: str = ""  # poison on top
    flies: bool = False

    @property
    def text(self) -> str:
        bits = [f"AC {self.ac}", f"{f'{self.swings} × ' if self.swings > 1 else ''}{self.damage} "
                f"{self.kind} (+{self.attack} to hit)"]  # fmt: skip
        if self.venom:
            bits.append(f"{self.venom} poison on top")
        if self.topples:
            bits.append("knocks foes down")
        if self.pack:
            bits.append("advantage beside a friend")
        if self.flies:
            bits.append("strikes the back lane too, and no parting swings")
        return " · ".join(bits)


FORMS: dict[str, Form] = {
    "wolf": Form("Wolf", 0.25, 12, 4, "1d6+2", topples=True, pack=True),
    "panther": Form("Panther", 0.25, 13, 5, "1d6+3", "slashing"),
    "boar": Form("Boar", 0.25, 11, 3, "2d6+1"),
    "pteranodon": Form("Pteranodon", 0.25, 13, 3, "1d8+1", flies=True),
    "black_bear": Form("Black Bear", 0.5, 11, 4, "1d6+2", "slashing", 2),
    "ape": Form("Ape", 0.5, 12, 5, "1d4+3", "bludgeoning", 2),
    "crocodile": Form("Crocodile", 0.5, 12, 4, "1d8+2"),
    "brown_bear": Form("Brown Bear", 1, 11, 5, "1d8+3", "slashing", 2, topples=True),
    "dire_wolf": Form("Dire Wolf", 1, 14, 5, "1d10+3", topples=True, pack=True),
    "giant_spider": Form("Giant Spider", 1, 14, 5, "1d8+3", venom="2d6"),
    "tiger": Form("Tiger", 1, 13, 5, "2d6+3", "slashing", topples=True),
    "polar_bear": Form("Polar Bear", 2, 12, 7, "1d8+5", "slashing", 2),
    "sabre_tooth": Form("Sabre-Toothed Tiger", 2, 13, 6, "2d6+4", "slashing", 2),
    "rhinoceros": Form("Rhinoceros", 2, 13, 7, "2d8+5", topples=True),
    "giant_scorpion": Form("Giant Scorpion", 3, 15, 5, "1d8+3", "piercing", 2, venom="2d10"),
    "elephant": Form("Elephant", 4, 12, 8, "2d8+6", "piercing", 2, topples=True),
    "triceratops": Form("Triceratops", 5, 14, 9, "2d8+6", "piercing", 2, topples=True),
    "mammoth": Form("Mammoth", 6, 13, 10, "2d10+7", "piercing", 2, topples=True),
}


def is_moon(character: Character) -> bool:
    return subclass_of(character.resources_json) == "moon" and character.level >= 3


def reach(character: Character) -> float:
    """The highest challenge this druid can become."""
    level = character.level
    usual = 1 if level >= 8 else 0.5 if level >= 4 else 0.25
    return max(usual, level // 3) if is_moon(character) else usual


def forms_for(character: Character) -> dict[str, tuple[str, str]]:
    """The beasts to choose from, the fiercest first: {key: (name, what it's like)}."""
    if character.character_class != "Druid" or character.level < 2:
        return {}
    most = reach(character)
    known = {
        key: form for key, form in FORMS.items()
        if form.challenge <= most and (not form.flies or character.level >= FLIES_FROM)
    }  # fmt: skip
    ordered = sorted(known, key=lambda key: (-known[key].challenge, list(known).index(key)))
    return {key: (known[key].name, known[key].text) for key in ordered}


def vigor_of(character: Character) -> int:
    return character.level * (3 if is_moon(character) else 1)


def shaped(item: Combatant) -> bool:
    return SHAPE in conditions_of(item)


def form_of(item: Combatant) -> Form | None:
    """The beast this fighter is right now, or None. Saves from before 1.7 only say 'wolf'."""
    if not shaped(item):
        return None
    return FORMS.get(str(sheet_of(item).get(FORM)), FORMS["wolf"])


def take_shape(hero: Combatant, character: Character, key: str, events: list[str]) -> None:
    form = FORMS[key]
    sheet = sheet_of(hero)
    sheet[FORM] = key
    sheet[FORM_AC] = max(form.ac, 13 + modifier(character, "wisdom") if is_moon(character) else 0)
    write(hero, sheet)
    pool = give_vigor(hero, vigor_of(character))
    add_state(hero, SHAPE)
    article = "an" if form.name[0] in "AEIOU" else "a"
    events.append(
        f"{hero.name} becomes {article} {form.name.lower()} (AC {sheet[FORM_AC]}, "
        f"{pool} temporary HP)."
    )


def leave_shape(hero: Combatant, events: list[str]) -> None:
    form = form_of(hero)
    if form is None:
        return
    drop_state(hero, SHAPE)
    sheet = sheet_of(hero)
    sheet.pop(FORM, None)
    sheet.pop(FORM_AC, None)
    write(hero, sheet)
    events.append(f"{hero.name} is back in their own shape.")


def can_cast(character: Character, spell: str) -> bool:
    """Whether a druid in beast form can cast this: the Moon's own spells, or all from level 18."""
    from dndllm26.game.spell_lists import always_ready

    if character.level >= SPEAKS_FROM:
        return True
    return is_moon(character) and spell in always_ready(character)
