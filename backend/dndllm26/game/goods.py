"""Everything else in the shop: the rest of the 2024 equipment chapter at its own prices, what comes in the
ready-made packs, and what a piece of gear is good for when somebody thinks to use it."""

from __future__ import annotations

import json
import re

from dndllm26.db.models import Character

GEAR, TOOLS, PACKS, STABLES = "Gear", "Tools", "Packs", "Stables"
# name as it goes in the pack, price in copper, shelf, how many come in one purchase
GOODS: tuple[tuple[str, int, str, int], ...] = (
    ("greatclub", 20, "Weapons", 1), ("light hammer", 200, "Weapons", 1), ("sickle", 100, "Weapons", 1),
    ("dart", 5, "Weapons", 1), ("flail", 1000, "Weapons", 1), ("lance", 1000, "Weapons", 1),
    ("pike", 500, "Weapons", 1), ("trident", 500, "Weapons", 1), ("war pick", 500, "Weapons", 1),
    ("whip", 200, "Weapons", 1), ("hand crossbow", 7500, "Weapons", 1),
    ("pistol", 25_000, "Weapons", 1), ("musket", 50_000, "Weapons", 1),
    ("sling bullets", 4, "Weapons", 20),
    ("firearm bullets", 300, "Weapons", 10),
    ("backpack", 200, GEAR, 1), ("ball bearings", 100, GEAR, 1), ("barrel", 200, GEAR, 1),
    ("basic poison", 10_000, GEAR, 1), ("basket", 40, GEAR, 1), ("bell", 100, GEAR, 1), ("blanket", 50, GEAR, 1),
    ("block and tackle", 100, GEAR, 1), ("book", 2500, GEAR, 1), ("glass bottle", 200, GEAR, 1),
    ("bucket", 5, GEAR, 1), ("bullseye lantern", 1000, GEAR, 1), ("caltrops", 100, GEAR, 1),
    ("candle", 1, GEAR, 1), ("chain", 500, GEAR, 1), ("chest", 500, GEAR, 1), ("climber's kit", 2500, GEAR, 1),
    ("component pouch", 2500, GEAR, 1), ("costume", 500, GEAR, 1), ("fine clothes", 1500, GEAR, 1),
    ("flask", 2, GEAR, 1), ("grappling hook", 200, GEAR, 1), ("hunting trap", 500, GEAR, 1), ("ink", 1000, GEAR, 1),
    ("ink pen", 2, GEAR, 1), ("iron pot", 200, GEAR, 1), ("iron spikes", 100, GEAR, 10), ("jug", 2, GEAR, 1),
    ("ladder", 10, GEAR, 1), ("lamp", 50, GEAR, 1), ("lock", 1000, GEAR, 1), ("magnifying glass", 10_000, GEAR, 1),
    ("manacles", 200, GEAR, 1), ("map case", 100, GEAR, 1), ("map of the region", 100, GEAR, 1),
    ("mirror", 500, GEAR, 1), ("net", 100, GEAR, 1), ("paper", 20, GEAR, 1), ("parchment", 10, GEAR, 1),
    ("perfume", 500, GEAR, 1), ("pole", 5, GEAR, 1), ("portable ram", 400, GEAR, 1), ("pouch", 50, GEAR, 1),
    ("quiver", 100, GEAR, 1), ("robe", 100, GEAR, 1), ("sack", 1, GEAR, 1), ("shovel", 200, GEAR, 1),
    ("signal whistle", 5, GEAR, 1), ("spyglass", 100_000, GEAR, 1), ("string", 10, GEAR, 1), ("tent", 200, GEAR, 1),
    ("tinderbox", 50, GEAR, 1), ("traveler's clothes", 200, GEAR, 1), ("vial", 100, GEAR, 1),
    ("arcane crystal", 1000, GEAR, 1), ("arcane orb", 2000, GEAR, 1), ("arcane wand", 1000, GEAR, 1),
    ("holy symbol", 500, GEAR, 1), ("sprig of mistletoe", 100, GEAR, 1), ("yew wand", 1000, GEAR, 1),
    ("alchemist's supplies", 5000, TOOLS, 1), ("brewer's supplies", 2000, TOOLS, 1),
    ("calligrapher's supplies", 1000, TOOLS, 1), ("carpenter's tools", 800, TOOLS, 1),
    ("cartographer's tools", 1500, TOOLS, 1), ("cobbler's tools", 500, TOOLS, 1), ("cook's utensils", 100, TOOLS, 1),
    ("glassblower's tools", 3000, TOOLS, 1), ("jeweler's tools", 2500, TOOLS, 1),
    ("leatherworker's tools", 500, TOOLS, 1), ("mason's tools", 1000, TOOLS, 1), ("painter's supplies", 1000, TOOLS, 1),
    ("potter's tools", 1000, TOOLS, 1), ("smith's tools", 2000, TOOLS, 1), ("tinker's tools", 5000, TOOLS, 1),
    ("weaver's tools", 100, TOOLS, 1), ("woodcarver's tools", 100, TOOLS, 1), ("disguise kit", 2500, TOOLS, 1),
    ("forgery kit", 1500, TOOLS, 1), ("herbalism kit", 500, TOOLS, 1), ("navigator's tools", 2500, TOOLS, 1),
    ("dice set", 10, TOOLS, 1), ("playing cards", 50, TOOLS, 1), ("dragonchess set", 100, TOOLS, 1),
    ("bagpipes", 3000, TOOLS, 1), ("drum", 600, TOOLS, 1), ("dulcimer", 2500, TOOLS, 1), ("flute", 200, TOOLS, 1),
    ("horn", 300, TOOLS, 1), ("lute", 3500, TOOLS, 1), ("lyre", 3000, TOOLS, 1), ("pan flute", 1200, TOOLS, 1),
    ("shawm", 200, TOOLS, 1), ("viol", 3000, TOOLS, 1),
    ("burglar's pack", 1600, PACKS, 1), ("diplomat's pack", 3900, PACKS, 1), ("dungeoneer's pack", 1200, PACKS, 1),
    ("entertainer's pack", 4000, PACKS, 1), ("explorer's pack", 1000, PACKS, 1), ("priest's pack", 3300, PACKS, 1),
    ("scholar's pack", 4000, PACKS, 1),
    ("riding horse", 7500, STABLES, 1), ("draft horse", 5000, STABLES, 1), ("warhorse", 40_000, STABLES, 1),
    ("pony", 3000, STABLES, 1), ("mule", 800, STABLES, 1), ("camel", 5000, STABLES, 1),
    ("elephant", 20_000, STABLES, 1), ("mastiff", 2500, STABLES, 1), ("riding saddle", 1000, STABLES, 1),
    ("military saddle", 2000, STABLES, 1), ("exotic saddle", 6000, STABLES, 1), ("cart", 1500, STABLES, 1),
    ("wagon", 3500, STABLES, 1), ("carriage", 10_000, STABLES, 1), ("sled", 2000, STABLES, 1),
    ("feed for a day", 5, STABLES, 1),
)  # fmt: skip
CONTENTS: dict[str, tuple[str, ...]] = {
    "burglar's pack": ("backpack", "ball bearings", "bell", "candle (10)", "crowbar", "hooded lantern",
                       "flask of oil (7)", "rations (5)", "rope", "tinderbox", "waterskin"),
    "diplomat's pack": ("chest", "fine clothes", "ink", "ink pen (5)", "lamp", "map case (2)", "flask of oil (4)",
                        "paper (5)", "parchment (5)", "perfume", "tinderbox"),
    "dungeoneer's pack": ("backpack", "caltrops", "crowbar", "flask of oil (2)", "rations (10)", "rope", "tinderbox",
                          "torch (10)", "waterskin"),
    "entertainer's pack": ("backpack", "bedroll", "bell", "bullseye lantern", "costume (3)", "mirror",
                           "flask of oil (8)", "rations (9)", "tinderbox", "waterskin"),
    "explorer's pack": ("backpack", "bedroll", "flask of oil (2)", "rations (10)", "rope", "tinderbox", "torch (10)",
                        "waterskin"),
    "priest's pack": ("backpack", "blanket", "holy water", "lamp", "rations (7)", "robe", "tinderbox"),
    "scholar's pack": ("backpack", "book", "ink", "ink pen", "lamp", "flask of oil (10)", "parchment (10)",
                       "tinderbox"),
}  # fmt: skip
# The pack that each class sets out with (2024 rules).
PACK_OF = {
    "Barbarian": "explorer's pack", "Bard": "entertainer's pack", "Cleric": "priest's pack", "Druid": "explorer's pack",
    "Fighter": "dungeoneer's pack", "Monk": "explorer's pack", "Paladin": "priest's pack", "Ranger": "explorer's pack",
    "Rogue": "burglar's pack", "Sorcerer": "dungeoneer's pack", "Warlock": "scholar's pack", "Wizard": "scholar's pack",
}  # fmt: skip


def starting_pack(character_class: str) -> tuple[str, ...]:
    return CONTENTS[PACK_OF.get(character_class, "explorer's pack")]


# What it's good for, in a line: only where it isn't plain from the name.
USES: dict[str, str] = {
    "ball bearings": "In a fight: every foe in front makes a DC 10 Dexterity save or falls. One use.",
    "basic poison": "In a fight, a bonus action: your next hit with a blade or an arrow does 1d4 poison more.",
    "block and tackle": "Say you use it: advantage on Athletics to lift something heavy.",
    "book": "Look something up in it: +5 to Arcana, History, Nature or Religion about its subject.",
    "climber's kit": "Say you use it: advantage on Athletics to climb, and no long falls.",
    "component pouch": "Holds the small things that spells ask for.",
    "costume": "Wear it to pass for somebody: advantage on Deception or Performance.",
    "disguise kit": "Advantage on Deception to pass for somebody you aren't, once you've used it.",
    "exotic saddle": "For a mount that flies or swims.",
    "fine clothes": "Some doors only open to people who dress like this.",
    "forgery kit": "For a hand or a seal that isn't yours (DC 15 or 20).",
    "grappling hook": "Throw it up with a rope on it (Acrobatics DC 13), then climb.",
    "hunting trap": "Set it and wait: DC 13 Dexterity save, or 1d4 damage and held.",
    "lock": "DC 15 to pick.",
    "magnifying glass": "Say you use it: advantage to appraise or inspect something small and detailed.",
    "manacles": "DC 20 to slip, DC 25 to burst.",
    "map of the region": "Consult it: +5 to Survival to find your way.",
    "military saddle": "Advantage on any check to stay in it.",
    "net": "In a fight: a foe that fails its Dexterity save is caught until it tears free (DC 10).",
    "perfume": "Put some on: advantage on Persuasion with a stranger who is near enough to notice.",
    "pole": "Ten feet of it: advantage on Athletics to vault, and on traps, distance.",
    "portable ram": "+4 to break down a door, and advantage if a friend takes the other end.",
    "spyglass": "Things far off look twice as big.",
}  # fmt: skip


def unpacked(name: str) -> list[str]:
    """What goes in the hero's pack when they buy this: a ready-made pack is its contents."""
    return list(CONTENTS.get(name, ()))


def _has(character: Character, what: str) -> bool:
    pack = " | ".join(
        str(entry).casefold() for entry in json.loads(character.inventory_json or "[]")
    )
    return re.search(rf"\b(?:{what})\b", pack) is not None


_POSING = re.compile(
    r"\b(?:pretend\w*|disguis\w*|impersonat\w*|pos(?:e|es|ing) as|pass(?:es|ing)? (?:my|him|her)?self off|pass for|"
    r"dress(?:ed|es)? (?:up )?(?:as|like)|costume|uniform|make-?up)\b", re.I,
)  # fmt: skip
_DOOR = re.compile(r"\b(?:doors?|gates?|hatch|portcullis|barricade)\b", re.I)
# what it's called in a pack, how a player says so, the skills it helps, and what else has to be in the move
_ADVANTAGE: tuple[tuple[str, str, frozenset[str], re.Pattern[str] | None, str], ...] = (
    ("costume|uniform", r"costume|uniform|disguis\w*|dress(?:ed)?", frozenset({"deception", "performance"}), _POSING,
     "The costume"),
    ("disguise kit", r"disguise kit|make-?up|disguis\w*", frozenset({"deception", "performance"}), _POSING,
     "The disguise kit"),
    ("magnifying glass", r"magnifying glass|lens|loupe", frozenset({"investigation", "arcana", "history", "medicine",
     "nature", "religion", "perception", ""}), None, "The magnifying glass"),
    ("perfume", r"perfume|scent", frozenset({"persuasion"}), None, "The perfume"),
    ("climber's kit", r"climber'?s'? kit|pitons?|harness|climbing (?:gear|kit)", frozenset({"athletics"}),
     re.compile(r"\bclimb\w*|\bscal(?:e|es|ing)\b|\bcliff\b|\bwall\b", re.I), "The climber's kit"),
    ("pole", r"pole", frozenset({"athletics"}), re.compile(r"\b(?:jump|leap|vault)\w*\b", re.I), "The pole"),
    ("block and tackle", r"block and tackle|pulleys?|tackle", frozenset({"athletics"}),
     re.compile(r"\b(?:lift|raise|hoist|haul|pull|heave|move)\w*\b", re.I), "Block and tackle"),
    ("military saddle", r"saddle|ride|riding|mount(?:ed)?|horse", frozenset({"athletics", "animal handling", "acrobatics"}),
     re.compile(r"\b(?:stay|keep|remain|hold on|hang on|not (?:to )?fall|saddle)\b", re.I), "The military saddle"),
)  # fmt: skip


def gear_edge(character: Character, skill: str, action: str) -> str | None:
    """The thing in the pack that gives advantage on this check, when the player says they use it."""
    wanted, said = skill.casefold(), action.replace("’", "'")
    for owned, called, skills, also, label in _ADVANTAGE:
        if (
            wanted in skills
            and re.search(rf"\b(?:{called})\b", said, re.I)
            and (also is None or also.search(said))
            and _has(character, owned)
        ):
            return label
    if wanted == "athletics" and _rams(character, said) and _WITH_A_FRIEND.search(said):
        return "Two on the ram"
    return None


_WITH_A_FRIEND = re.compile(
    r"\b(?:together|with (?:me|him|her|them|[A-Z]\w+)|[A-Z]\w+ and (?:I|me)|(?:we|both|us)\b|help\w*)\b"
)
_LOOKS_IT_UP = re.compile(
    r"\b(?:read|look (?:it |this |that )?up|consult|check|search|leaf|page|study|open)\w*\b[^.!?]{0,50}\b(?:books?|tomes?|"
    r"volumes?|librar\w+)\b|\bin (?:my|the|a) (?:book|tome)\b", re.I,
)  # fmt: skip
_BY_THE_MAP = re.compile(r"\bmaps?\b", re.I)


def _rams(character: Character, action: str) -> bool:
    return bool(
        re.search(r"\b(?:portable )?(?:battering )?ram\b", action, re.I) and _DOOR.search(action)
    ) and _has(character, "ram")


def gear_bonus(character: Character, skill: str | None, action: str) -> tuple[int, str]:
    """A flat bonus from something the player uses: (5, "The book"). (0, '') without."""
    wanted = (skill or "").casefold()
    if wanted in {"arcana", "history", "nature", "religion"} and _LOOKS_IT_UP.search(action):
        return (5, "The book") if _has(character, "books?|tomes?") else (0, "")
    if wanted == "survival" and _BY_THE_MAP.search(action) and _has(character, "maps?"):
        return 5, "The map"
    if wanted == "athletics" and _rams(character, action):
        return 4, "The ram"
    return 0, ""
