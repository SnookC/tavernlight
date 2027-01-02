"""The keeper of the light is stubborn, honest and chained to a rock in the third chapter. In the first one a storyteller found her dead
beside a mill, in a village that isn't on any map, and called her "him". An adventure knows who its people are."""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import re

from sqlmodel import Session

from dndllm26.game.pronouns import known_as
from dndllm26.game.stories.voices import in_their_words, plain
from dndllm26.game.stories import BY_NUMBER
from dndllm26.game.stories.shape import Part, Story

_A_NAME = re.compile(
    r"^((?!The\b|Dr\b|Friends\b|Echoes\b)[A-Z][\w’-]+(?:(?: of the| of| the| von)? [A-Z][\w’-]+)*)(?!['’]s)"
)
_SHE = frozenset(
    "Gwenda Nettie Ursula Clementine Sixpence Hester Ines Dorcas Cordelia Philomena Lavinia Esmeralda Greta Katja Minna Agathe Leontine Nocturne Linden Cleft Umbriel "
    "Dunya Pip Linnet Issa Ysolde Odile Josune Perpetua Sabeth Edda Hesper Ottilie Nan Maud Ione Bettany Posy Marjory Nell Honoria Hanne Aldith Lotte Agnes Peg Brannock Brighid "
    "Philippa Tilly Ottoline Sunniva Hedwig Johanna Nessa Alder Oda Marget Six Corisande Dot Olivane Teal Marta Berit Fontaigne Ilse Sabine Runa Ash Mirel Zofia Signe Marit Orla "
    "Hodge Imre Yasmin Hanneke Suleyma Ferouze Wenna Nefret Ankheret Griet Isaura Jelena Pascoe Pim Aurumvex Yevka Eddy Marrow-Anne Tansy Verdigris Rust Halima Livia Aurelia Thistle".split()
)
_HE = frozenset(
    "Godfrey Bert Reynard Wilfred Rafe Silas Tobit Auberon Lionel Jem Mungo Ezekiel Crowe Peregrine Hubert Edwin Emmerich Skirrit Ossian Thrale Thorn "
    "Hobb Bram Corvane Garrick Tam Finnick Tobiah Ruy Amos Fitch Barnaby Aldern Robin Ambrose Jasper Crispin Jory Otto Roderic Edmund Dunstan Harker Cormac Lucan Basil Hoch Florian "
    "Anselm Wil Aldous Joss Wick Pinch Col Hob Hollis Ansel Colm Amadou Fell Hask Isidor Orran Sorrel Osric Tomas Gorm Silt Ned Aumeric Oyelaran Mudge Percival Corwin Stokes Dov Samir "
    "Azhar Emeric Thibault Radomir Milo Linus Osmund Hadrian Skoll Bartholomew Everard Hroth Quibble Cass Ashgrave Null Drusus Matthias Varro Prickle".split()
)
_TITLES = frozenset("Marshal Squire Governor Ambassador Regent Captain Lady Lord Sir Dame Mother Father Brother Sister Doctor Professor Old Young Uncle Aunt Queen King Prince Princess Gaffer Widow The Master Mistress Baron Baroness Abbot Abbess Provost Guildmistress Harbormaster Mayor Saint Sergeant Corporal Constable Magistrate Clerk Cook Guildmaster Vicar Goodwife Clerk-Principal First Speaker Chancellor Duke Count Prince-Bishop Bishop Margravine Madame Mister Novice Abbot Advocate Elder Surgeon Granny Grandmother Big Legate Centurion Empress General Inspector Jarl Alderman Cantor Dashing Honorable Little".split())  # fmt: skip
_NOT_ALIVE = re.compile(
    r"\b(?:dead|ghosts?|corpse|body|skeleton|late|killed|murdered|slain|spirit|grave|tomb|bones|drowned|died|death|dies|undead|wraith|lich|statue|haunts?|buried|centur\w+)\b", re.I
)  # fmt: skip


def _texts(part: Part) -> tuple[str, ...]:
    return (
        part.goal, part.summary, part.read, *part.people, *part.places, *part.checks, *part.secrets, *part.leads, part.ends, *(one.note for one in part.foes),
    )  # fmt: skip


def first_name(name: str) -> str:
    return next((one for one in name.split() if one not in _TITLES), name.split()[-1])


@lru_cache(maxsize=64)
def cast(number: int) -> tuple[tuple[str, str, bool], ...]:
    """(name, "he", "she" or "", whether they're alive for certain) for everybody with a name in a story."""
    story: Story = BY_NUMBER[number]
    texts = [one for part in story.parts for one in _texts(part)]
    found: dict[str, tuple[str, str, bool]] = {}
    for part in story.parts:
        for line in part.people:
            who, _dash, _what = line.partition(" - ")
            named = _A_NAME.match(who)
            if not named or named[1] in found or " and " in who:
                continue
            name = named[1]
            first = re.escape(first_name(name))
            about = [one for one in texts if re.search(rf"\b{first}\b", one)]
            own = first_name(name)
            word = "she" if own in _SHE else "he" if own in _HE else known_as(name)
            found[name] = (name, word, not any(_NOT_ALIVE.search(one) for one in about))
    return tuple(found.values())


_IS_A = {"she": " (a woman)", "he": " (a man)", "": ""}


def people_lines(number: int, part: Part, told: str = "") -> tuple[str, ...]:
    """Who is in this part, with what the GM should call them, and how they talk, as long as they haven't said that yet;
    and who is only spoken of here."""
    told = plain(told)
    known = {name: (word, alive) for name, word, alive in cast(number)}
    lines = []
    for line in part.people:
        who, dash, what = line.partition(" - ")
        named = _A_NAME.match(who)
        word = known.get(named[1], ("", False))[0] if named else ""
        lines.append(f"{who}{_IS_A[word]}{dash}{what}{in_their_words(number, who, told)}")
    here = " ".join(part.people)
    texts = " ".join(one for one in _texts(part) if one not in part.people)
    for name, (word, alive) in known.items():
        first = first_name(name)
        if alive and not re.search(rf"\b{re.escape(first)}\b", here) and re.search(rf"\b{re.escape(first)}\b", texts):  # fmt: skip
            lines.append(
                f"{name}{_IS_A[word]} - only spoken of in this part: alive, somewhere else, and nobody finds {({'she': 'her', 'he': 'him'}).get(word, 'them')} yet"
            )
    return tuple(lines)


_FOUND_DEAD = re.compile(
    r"\b(?:(?:is|are|was|lies|lay|lying|found|stone|already|quite) dead|dead (?:body|man|woman)|dead(?=[,.;]| (?:on|in|at|beside|by|before) )|lifeless|corpse|body (?:lies|of)|(?:has|have|had) (?:died|been (?:killed|murdered|slain))|is (?:killed|murdered|slain)|was (?:killed|murdered|slain|found dead)|"
    r"pale and (?:still|unmoving|lifeless|cold)|cold and still|unseeing|no (?:pulse|breath)|stopped breathing|passed away|last breath|didn['’]t (?:survive|make it)|beyond (?:help|saving))\b",
    re.I,
)  # fmt: skip
_ONLY_FEARED = re.compile(
    r"\b(?:if|might|may|could|must|fear\w*|afraid|as if|as though|not (?:dead|lifeless)|isn['’]t dead|alive|almost|nearly|half[- ]dead|whether|or dead|dead (?:set|serious|tired|quiet|center|silence|end|of night))\b",
    re.I,
)
_QUOTED = re.compile(r"[\"“][^\"“”]*[\"”]")


def found_dead(text: str, alive: Sequence[str]) -> str:
    """Who of the adventure's living people lies dead in this scene, or ''."""
    sentences = re.split(r"(?<=[.!?…”\"])\s+", _QUOTED.sub(" ", text).replace("\n", " "))
    for name in alive:
        first = re.compile(rf"\b{re.escape(first_name(name))}\b")
        for one in sentences:
            if first.search(one) and _FOUND_DEAD.search(one) and not _ONLY_FEARED.search(one):
                return name
    return ""


def alive_hint(name: str) -> str:
    return (
        f"\n\n{name} is alive, and the adventure still needs them. Write this scene again without a body: whoever or whatever was found there is somebody or something else, "
        f"and {name} is only spoken of, unless your notes say that they're here."
    )


def words_of(session: Session, campaign_id: int) -> tuple[tuple[str, str], ...]:
    """(name, "he" or "she") for the people of the adventure that a campaign plays."""
    from dndllm26.db.models import CampaignAdventure

    link = session.get(CampaignAdventure, campaign_id)
    number = -link.document_id if link is not None else 0
    return (
        tuple((name, word) for name, word, _alive in cast(number) if word)
        if number in BY_NUMBER
        else ()
    )
