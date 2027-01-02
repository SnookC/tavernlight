"""Every storyteller knows Elara. She keeps the inn in one story, has lost her brother in the next and sells herbs in the
third, and Arlo is never far away. Somebody new gets a name that nobody has worn out yet, before the player reads it."""

from __future__ import annotations

from collections.abc import Iterable
import random
import re
import zlib

# The ones that come up again and again, and whether it's a woman or a man.
WORN: dict[str, str] = {
    **dict.fromkeys(
        "Elara Elarra Elaria Lyra Lila Lyla Liora Seraphina Seraphine Sera Ariana Elena Elenor Eleanor Eliza Elise Elowen Selene Selena Amara Lyssa Thalia "
        "Zara Kira Anya Mira Myra Evelyn Evangeline Aeliana Alara Althea Celeste Sylvia Sylvie Lirael Marla Marianne Lilith Lena".split(), "woman",
    ),
    **dict.fromkeys(
        "Arlo Garth Gareth Garrett Garret Finn Finnian Finley Fynn Elric Eldric Eldrin Eldon Eldred Eldris Elias Elian Eli Kael Kaelen Kaelan Jarek Jareth "
        "Marcus Alaric Alric Throg Thorin Thorgar Thrain Borin Borgrim Grom Jansen Harlan Harlon Darius Cedric Roderick Ragnar Bjorn "
        "Orin Ronan Zephyrus Eamon Edrick Draven Dorian Lucian Varen Varian Theron Theo Tobin Torin Torvin Tarek Malachi Magnus Malric Gideon Callum Kieran".split(), "man",
    ),
    **dict.fromkeys("Thorne Marlowe Hawthorne".split(), "house"),
}  # fmt: skip

POOLS: dict[str, tuple[str, ...]] = {
    "woman": tuple(
        "Wilmet Idony Averil Petronel Brannagh Merewen Sidony Jocosa Maudlin Ebba Ragnhild Cicely Thomasin Beata Clemency Emblyn Fenna Gisela Isbel Jonet Kerensa Loveday "
        "Primrose Quilla Sanchia Tibby Verity Winifred Yrsa Zillah Alditha Bice Damaris Eseld Frideswide Goda Hawise Iva Katrijn Lettice Mildred Nerys Phoebe Rixende Sibley "
        "Tace Ulla Veda Wynne Bettris Cateline Denise Ermengard Floria Geva Hilde Imke Jutta Keziah Lowena Gisla Noor Osanna Pleasance Renske Swanhild Trude ".split()
    ),
    "man": tuple(
        "Eustace Fulke Radulf Kenelm Lambert Noll Piers Osmer Sampson Tancred Umfrey Valentin Wystan Aubrey Conrad Digory Gervase Hamo Ingram Joris Leofric Maynard Orlando "
        "Lambrecht Rollo Simkin Tybalt Ulf Walter Zacharias Bevis Cuthbert Dirk Gilbert Hendrick Isidore Klaus Lubin Ottokar Nils Ruben Sander Udo Veit Wendel Adso Berthold "
        "Dietmar Engel Folkert Gottfried Jurgen Koenraad Ludolf Morcant Norbert Pepin Reinhold Steffen Sigmar Uther Volker Theobald Ysbrand".split()
    ),
    "house": tuple(
        "Birdwhistle Cobbett Drinkwater Entwistle Fairweather Goodenough Inchbald Jellicoe Kettlewell Lovibond Nightingale Ollerenshaw Pettifer "
        "Quarles Rainbird Sowerby Thistlewood Uttley Vosper Wigmore Bracegirdle Copplestone Fothergill Gathercole Haverstock Ironmonger Lightfoot".split()
    ),
}  # fmt: skip
_WORD = re.compile(r"[A-Z][a-z]+")
_OURS = {*WORN, *(one for pool in POOLS.values() for one in pool)}


def names_in(texts: Iterable[str]) -> str:
    """Which of these names a campaign has used already: whoever was called Elara yesterday is Elara today."""
    return " ".join(sorted({one for text in texts for one in _WORD.findall(text)} & _OURS))


class FreshNames:
    """One scene's. Whoever has been named before keeps their name, whoever gave it to them."""

    def __init__(self, known: str) -> None:
        self._known = set(_WORD.findall(known))
        self._chance = random.Random(zlib.crc32(known.encode("utf-8", "ignore")))
        self._given: dict[str, str] = {}
        self._waiting = ""

    def _name(self, old: str) -> str:
        if old in self._known or old not in WORN:
            return old
        if old not in self._given:
            pool = POOLS[WORN[old]]
            free = [one for one in pool if one not in self._known and one not in self._given.values()]  # fmt: skip
            self._given[old] = self._chance.choice(free) if free else old
        return self._given[old]

    def all_in(self, text: str) -> str:
        return _WORD.sub(lambda found: self._name(found.group(0)), text)

    def feed(self, piece: str) -> str:
        """What may be shown by now: a name that has only half arrived waits for its other half."""
        text = self._waiting + piece
        cut = len(text) - len(re.search(r"[A-Za-z'’]*$", text).group(0))  # type: ignore[union-attr]
        self._waiting = text[cut:]
        return self.all_in(text[:cut])

    def rest(self) -> str:
        left, self._waiting = self._waiting, ""
        return self.all_in(left)
