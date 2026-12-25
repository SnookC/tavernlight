"""What gems and works of art are worth: the 2024 treasure tables, for whoever has one valued.

Gems and art keep their full price when they're sold. The story seldom says which stone it is, so
"jewels" are worth what a hero of this level would find.
"""

from __future__ import annotations

import re

_STONES = {
    10: "azurite|banded agate|blue quartz|eye agate|hematite|lapis(?: lazuli)?|malachite|moss agate|agate|"
        "obsidian|rhodochrosite|tiger(?:'s)? eye|turquoise",
    50: "bloodstone|carnelian|chalcedony|chrysoprase|citrine|jasper|moonstone|onyx|quartz|sardonyx|"
        "star rose quartz|zircon",
    100: "amber|amethyst|chrysoberyl|coral|garnet|jade|jet|pearl|spinel|tourmaline",
    500: "alexandrite|aquamarine|black pearl|blue spinel|peridot|topaz",
    1000: "black opal|(?:blue |yellow |star )?sapphire|emerald|(?:fire )?opal|star ruby",
    5000: "black sapphire|diamond|jacinth|ruby",
}  # fmt: skip
# From this level: one stone nobody named, a handful of them, and one work of art.
_UNNAMED = ((17, 5000, 20_000, 7500), (11, 1000, 5000, 2500), (5, 100, 500, 250), (1, 10, 50, 25))
_ONE = re.compile(r"\b(?:gem|gemstone|jewel|precious stone)\b", re.I)
_MANY = re.compile(r"\b(?:gems|gemstones|jewels|jewell?ery|precious stones|valuables)\b", re.I)
_ART = re.compile(
    r"\b(?:gold(?:en)?|silver|platinum|ivory|jeweled|jewelled|gilded|bejeweled) (?:\w+ )?(?:ring|necklace|chain|goblet|cup|"
    r"chalice|crown|circlet|brooch|bracelet|statuette|statue|idol|figurine|mask|ewer|bowl|comb|locket|"
    r"pendant|earrings?|scepter|music box|birdcage|mirror|anklet|tiara)\b|\b(?:tapestry|tiara|statuette|chalice)\b", re.I,
)  # fmt: skip
_NOT_A_GEM = re.compile(
    r"\b(?:box|pouch|bag|case|map|note|letter|list|key|book|paper|receipt|dust|of (?!the\b|a\b))",
    re.I,
)


def gem_worth(name: str, level: int = 1) -> int:
    """In gold pieces, for one of these (or for all of "the jewels"); 0 when it isn't a gem or art."""
    plain = " ".join(re.sub(r"\(\d+\)$", "", name).casefold().replace("’", "'").split())
    if not plain or _NOT_A_GEM.search(plain):
        return 0
    for worth in sorted(_STONES, reverse=True):
        # "black pearl" before "pearl": the longest name that ends the entry decides.
        if re.search(rf"\b(?:{_STONES[worth]})s?$", plain):
            better = [
                other for other, stones in _STONES.items()
                if (found := re.search(rf"\b(?:{stones})s?$", plain)) and " " in found.group(0)
            ]  # fmt: skip
            return better[0] if better else worth
    one, many, art = next(row[1:] for row in _UNNAMED if max(1, level) >= row[0])
    if _MANY.search(plain):
        return many
    if _ONE.search(plain):
        return one
    return art if _ART.search(plain) else 0
