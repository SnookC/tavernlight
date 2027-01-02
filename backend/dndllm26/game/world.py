from __future__ import annotations

import logging
import re
from collections.abc import Iterable

from dndllm26.core.errors import ModelResponseError, ModelUnavailableError
from dndllm26.game.prompts import (
    shared_opening,
    build_come_true_messages,
    build_world_update_messages,
    safe_second_person_narration,
)
from dndllm26.game.schemas import ComeTrueOutput, WorldUpdateOutput
from dndllm26.game.coins import without_coins
from dndllm26.game.combat import normalise_npc_identity
from dndllm26.game.has_it_already import bring_it_out
from dndllm26.game.jobs import is_called
from dndllm26.game.sensible import sensible
from dndllm26.game.text import (
    clean_choice_list,
    clean_extracted_text,
    extract_choices,
    fallback_summary,
    fresh_choices,
)
from dndllm26.game.types import (
    CampaignContext,
    AdventureSnapshot,
    CharacterSnapshot,
    WorldSnapshot,
    WorldUpdate,
)
from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)


def _merge_memory(
    existing: tuple[str, ...], extracted: list[str], *, limit: int = 20
) -> tuple[str, ...]:
    merged: dict[str, str] = {}
    for raw in (*existing, *extracted):
        value = clean_extracted_text(raw, "", limit=160, default="")
        if value:
            merged.pop(value.casefold(), None)
            merged[value.casefold()] = value
    return tuple(list(merged.values())[-limit:])


def _remove_resolved(existing: tuple[str, ...], resolved: list[str]) -> tuple[str, ...]:
    removed = {item.strip().casefold() for item in resolved if item.strip()}
    return tuple(item for item in existing if item.casefold() not in removed)


def _scene_before(context: CampaignContext | None, dm_text: str) -> str:
    """The scene this one follows: whoever was in it is probably still there."""
    told = [one.content for one in context.turns if one.speaker == "DM"] if context else []
    return next((one for one in reversed(told) if one != dm_text), "")


def _matches_party(value: str, party_names: tuple[str, ...]) -> bool:
    identity = normalise_npc_identity(value)
    aliases = {
        alias.casefold()
        for name in party_names
        for alias in (name.strip(), name.split()[0].strip() if name.strip() else "")
        if len(alias) >= 3
    }
    return any(re.search(rf"\b{re.escape(alias)}\b", identity, re.I) for alias in aliases)


def _merge_npcs(
    existing: tuple[str, ...], extracted: list[str], party_names: tuple[str, ...] = ()
) -> tuple[str, ...]:
    merged: dict[str, str] = {}
    for raw in (*existing, *extracted):
        value = clean_extracted_text(raw, "", limit=160, default="")
        if value and not _matches_party(value, party_names):
            key = normalise_npc_identity(value).casefold()
            if key:
                merged.pop(key, None)
                merged[key] = value
    return tuple(list(merged.values())[-20:])


MAX_QUEST_TITLE_WORDS = 8


_OPTIONAL_TEXT = (  # the quest objective may fairly repeat its title, so it is left out
    "quest_started",
    "quest_completed",
    "quest_failed",
    "inspiration_awarded",
    "companion_joined",
    "companion_left",
    "adventure_part",
    "time_of_day",
)


def _without_filler(extracted: WorldUpdateOutput) -> WorldUpdateOutput:
    """Text copied into two or more unrelated optional fields is filler, not information."""
    seen: dict[str, int] = {}
    for field in _OPTIONAL_TEXT:
        value = " ".join(str(getattr(extracted, field)).split()).casefold().strip(" .!")
        if value:
            seen[value] = seen.get(value, 0) + 1
    filler = {value for value, count in seen.items() if count >= 2}
    if not filler:
        return extracted
    blanks = {
        field: ""
        for field in _OPTIONAL_TEXT
        if " ".join(str(getattr(extracted, field)).split()).casefold().strip(" .!") in filler
    }
    return extracted.model_copy(update=blanks)


def _real_reason(extracted: WorldUpdateOutput) -> str:
    """An Inspiration reason, unless the model just echoed the scene summary into it."""
    reason = " ".join(extracted.inspiration_awarded.split())[:160]
    echoes = {
        " ".join(value.split()).casefold().strip(" .")
        for value in (
            extracted.summary,
            extracted.location,
            extracted.objective,
            *extracted.choices,
        )
        if value
    }
    if not re.search(r"[a-z]{3}", reason, re.I):
        return ""  # "," is no reason
    if re.fullmatch(
        r"\W*(?:none|no(?:ne)? (?:yet|awarded|given|reason)|nothing|no|not applicable|n/?a|null|empty|false)\W*",
        reason,
        re.I,
    ):
        return ""  # "Bram gains Inspiration: None."
    return "" if reason.casefold().strip(" .") in echoes else reason


def _lines(values: list[str], limit: int = 6) -> tuple[str, ...]:
    return tuple(" ".join(value.split())[:200] for value in values[:limit] if value.strip())


def _real_quest(extracted: WorldUpdateOutput) -> str:
    """A new quest title, unless the model just copied the scene's summary or location into it."""
    title = " ".join(extracted.quest_started.split())[:160]
    filler = {
        " ".join(value.split()).casefold().strip(" .")
        for value in (extracted.summary, extracted.location, extracted.objective)
        if value
    }
    if title.casefold().strip(" .") in filler or len(title.split()) > MAX_QUEST_TITLE_WORDS:
        return ""
    if len(re.findall(r"[^\W\d_]", title)) < 3:
        return ""  # ","
    return title.rstrip(" .!")


_ARRIVED = re.compile(
    r"\byou(?:'ve| have| and [^.!?,]{2,40})?(?: \w+ly)? (?:arrive|reach|step|enter|emerge|climb|descend|"
    r"make your way|head|walk|come|find yourself|follow|push|slip|duck|stand|wade|ride|sail|cross)\b", re.I,
)  # fmt: skip
_SMALL_WORDS = frozenset("the and near inside outside with from old new".split())


def _place_words(place: str) -> set[str]:
    return {word for word in re.findall(r"[a-z]{3,}", place.casefold()) if word not in _SMALL_WORDS}


def _moved(extracted: WorldUpdateOutput, before: str, dm_text: str) -> bool:
    """Whether the party is somewhere else now, also when the model names the new place and
    forgets to say that they went there."""
    if extracted.location_changed:
        return True
    place, old = _place_words(extracted.location), _place_words(before)
    told = set(re.findall(r"[a-z]{3,}", dm_text.casefold()))
    return bool(place and not place & old and place <= told and _ARRIVED.search(dm_text))


_NAME = r"(?P<place>(?:[A-Z][\w'’-]+ )*[A-Z][\w'’-]+)"
_GOES = r"\b[Ii] (?:\w+ ){0,3}?(?:go|head|walk|ride|return|travel|hurry|run|make my way|get|sail|come)\b"
_GOES_THERE = re.compile(rf"{_GOES}[^.!?;\"“]{{0,40}}?\b(?:to|into|for) (?:my |the |our )?{_NAME}")
_GOES_HOME = re.compile(rf"{_GOES} (?:\w+ )?home\b")
_AT_HOME = re.compile(rf"\b(?:at|in|to|reach|enter|inside) your (?:own )?{_NAME}")


def _went_there(action: str, told: str) -> str:
    """ "I go home to my Counting House and go to bed": told of a night there, the hero is there,
    also when nobody wrote it down."""
    there = [one["place"] for one in _GOES_THERE.finditer(action)]
    if there:
        return there[-1] if re.search(rf"\b{re.escape(there[-1])}\b", told) else ""
    if _GOES_HOME.search(action) and (home := _AT_HOME.search(told)):
        return home["place"]
    return ""


def _signs(*words: str) -> re.Pattern[str]:
    return re.compile(rf"\b(?:{'|'.join(words)})", re.I)


# What has to be in a scene before it's worth asking about; every answer costs waiting time.
_HURT = _signs(
    "hurt", "pain", "wound", "blood", "bleed", "burn", "scald", "sear", "poison", "venom", "sting",
    "stung", "bit(?:e|es|ten)", "claw", "cut", "gash", "slash", "stab", "pierc", "bruise", "crush",
    "slam", "smash", "crash", "fall", "fell", "tumbl", "plummet", "trap", "dart", "arrow", "blast",
    "explo", "shock", "freez", "frost", "numb", "chok", "drown", "gasp", "suffocat", "injur",
    "scrape", "str(?:ike|uck)", "hits?", "blow", "punch", "kick", "throw", "agony", "ache", "acid",
    "fire", "flame", "scorch", "thorn", "splinter", "collaps", "damage", "shard",
)  # fmt: skip
_TURNS = _signs(
    "blind", "charm", "deaf", "exhaust", "fright", "terr", "fear", "grappl", "grab", "held", "grip",
    "paraly", "poison", "sick", "nause", "prone", "knock", "sprawl", "trip", "restrain", "bound",
    "tied", "net", "web", "chain", "manacle", "shackle", "stun", "daz", "dizz", "entangl", "wound",
    "free", "shake", "pass(?:es)? off", "recover", "awake", "wak",
)  # fmt: skip
_SIGNS = (
    ("harm", _HURT),
    ("healing", _signs("heal", "potion", "salve", "mend", "bandag", "sooth", "restor", "recover",
                       "warmth", "draught", "elixir", "balm", "herb", "cure", "close")),
    ("conditions_gained", _TURNS),
    ("conditions_lost", _TURNS),
    ("companion_joined", _signs("join", "with you", "beside you", "at your side", "accompan",
                                "together", "come along", "follow you", "company", "escort")),
    ("faction_standing", _signs("guild", "watch", "guard", "order", "clan", "cult", "temple",
                                "church", "house", "tribe", "crew", "gang", "syndicate", "council",
                                "village", "town", "army", "legion", "circle", "brotherhood",
                                "company", "people")),
    ("time_of_day", _signs("dawn", "morning", "noon", "midday", "afternoon", "dusk", "evening",
                           "sun", "night", "midnight", "hour", "later", "moon", "stars", "twilight",
                           "sleep", "rest", "wait", "day", "travel", "journey", "dark")),
)  # fmt: skip


_FOUGHT_OUT = ("harm", "healing", "conditions_gained", "conditions_lost", "spells_cast")


def _cant_matter(
    current: WorldSnapshot,
    party: tuple[CharacterSnapshot, ...],
    adventure: AdventureSnapshot | None,
    told: str,
) -> tuple[str, ...]:
    """What isn't worth asking the model this time: nobody to cast, no quest to finish."""
    out: list[str] = ["items_gained", "items_lost"]  # hero_got and hero_gave say it
    if not party:
        return tuple(out)
    out += [field for field, signs in _SIGNS if not signs.search(told)]
    if adventure is None or not adventure.section_titles:
        out += ["adventure_part", "on_plot"]
    if not current.active_quests:
        out += ["quest_completed", "quest_failed"]
    if not current.facts:
        out.append("resolved_facts")
    if len(party) == 1:
        out.append("companion_left")
    if not any(one.spells or one.magic for one in party):
        out.append("spells_cast")
    if not any(one.conditions for one in party):
        out.append("conditions_lost")
    return tuple(dict.fromkeys(out))


_HERO_PAYS = re.compile(
    r"\b(?:i|and|then) (?:\w+ )?(?:pay|give|hand|buy|offer|bet|donate|tip|bribe|lend|put|invest|stake|"
    r"count (?:it |them |the \w+ )?out)\b",
    re.I,
)
_HERO_IS_PAID = re.compile(
    r"\b(?:hands?|gives?|pays?|counts?|slides?|pushes|tosses|passes|presses|drops?|sets?|places?|puts?|adds?)\b"
    r"[^.!?]{0,60}\b(?:gold|silver|copper|coins?|gp|sp|purse|pouch)\b", re.I,
)  # fmt: skip


def _what_moved(
    extracted: WorldUpdateOutput, action: str = "", told: str = ""
) -> tuple[list[str], list[str]]:
    """What the hero gained and lost. Something that went both ways stayed where it was; but the
    same sum both ways is a payment written down twice, and the move says whose it was."""
    from dndllm26.game.coins import _coin

    gained = [*extracted.items_gained, *extracted.hero_got]
    lost = [*extracted.items_lost, *extracted.hero_gave]
    both = {item.casefold() for item in gained} & {item.casefold() for item in lost}
    sums = {item for item in both if (coin := _coin(item)) and coin[1]}
    scene = re.sub(r"[\"“][^\"”]*[\"”]", " ", told)
    # "I give Lucan the drawing", and he counts out 2,400: that isn't the hero paying.
    in_coin = re.search(
        r"\d|\b(?:gold|silver|copper|coins?|money|price|pay|buy|bet|tip)\b", action, re.I
    )
    if sums and in_coin and _HERO_PAYS.search(action):
        gained = [item for item in gained if item.casefold() not in sums]
        both -= sums
    elif (
        sums and _HERO_IS_PAID.search(scene) and not re.search(r"\byou (?:pay|hand|give)\b", scene)
    ):
        lost = [item for item in lost if item.casefold() not in sums]
        both -= sums
    return (
        [item for item in dict.fromkeys(gained) if item.casefold() not in both],
        [item for item in dict.fromkeys(lost) if item.casefold() not in both],
    )


def nothing_changed(current: WorldSnapshot) -> WorldUpdate:
    """The world as it is: for the middle of a fight, when nobody needs asking."""
    return WorldUpdate(
        location=current.current_location,
        objective=current.active_objective,
        summary=current.scene_summary,
        choices=tuple(current.choices),
        facts=tuple(current.facts),
        npcs=tuple(current.npcs),
    )


_A_DEED = re.compile(
    r"^(?:investigate|find|look|search|explore|track|follow|visit|return|deliver|bring|rescue|recover|get|learn|"
    r"discover|uncover|talk|speak|confront|help|protect|stop|solve|break|clear|open|read|repay|collect|buy|sell|"
    r"secure|negotiate|broker|escort|win|persuade|convince|warn|gather|catch|see|go|attend|join|take|bring|make|"
    r"defeat|drive|end|free|guard|hunt|kill|meet|ask|settle|prove|earn|show|steal|sneak|reach|cross|cure|build) ",
    re.I,
)  # fmt: skip


_AT_NIGHT = re.compile(r"\b(?:midnight|tonight|after dark|nightfall|at night)\b", re.I)


def _already_there(title: str, current: WorldSnapshot) -> bool:
    """ "Meet at the old mill", for a hero who stands in the old mill."""
    from dndllm26.game.places import same_place

    place = re.search(r"\b(?:at|to|visit|reach) (?P<place>[^.,;]{3,40})$", title.strip(" ."), re.I)
    return bool(place) and same_place(place["place"], current.current_location)


def _next_step(title: str, aim: str = "") -> str:
    """ "Investigate the boulder" is a next move as it stands, and so is seeing the magistrate. A "Spice
    Contract" isn't one, but what it's for is: "Secure a contract with the merchant"."""
    if _A_DEED.match(title):
        return f"{title}."
    if meeting := re.match(r"(?i:meet(?:ing)?)(?: with)? (?P<who>.+)$", title):
        return f"Go and see {meeting['who']}."
    aim = re.split(r"[.;]| and | so that | in order ", aim.strip())[0].strip(" ,")
    if _A_DEED.match(aim) and 10 < len(aim) <= 90:
        return f"{aim[0].upper()}{aim[1:]}."
    return f"Ask who can help with “{title}”."


_ALL_HELL = re.compile(
    r"\b(?:chaos|panic\w*|scream\w*|under attack|attack(?:s|ed|ing)|undead|skelet\w*|dead soldiers?|bleed\w*|blood|flee(?:s|ing)?|on fire|ablaze|ambush\w*|"
    r"collaps\w*|trapped|drown\w*|stampede|riot\w*)\b", re.I,
)  # fmt: skip


def _errands(current: WorldSnapshot, *, hurt: bool = False) -> list[str]:
    """What the hero has taken on, as next moves: better than "follow a hunch"."""
    from dndllm26.game.delves.told import next_moves
    from dndllm26.game.places import at_the_spot

    if current.delve_room is not None:
        return next_moves(current.delve_room, hurt=hurt)
    moves = ["Get somewhere safe and rest."] if hurt else []
    last = []
    if current.find_here:
        moves.append("Take everything that lies here.")
    for job in current.jobs:
        found = re.match(r"(?P<title>.+?): (?P<who>[^,:]+),.*? Where: (?P<spot>[^.]+)\.", job)
        if found and at_the_spot(found["spot"], current.current_location):
            _what, _mark, whom = found["title"].rpartition(": ")
            spot = re.sub(r"^an? ", "the ", found["spot"])
            moves.append(f"Look for {whom}." if _mark else f"Search {spot} from end to end.")
        elif found:
            moves.append(f"Go to {found['spot']}.")
            last.append(f"Talk the job over with {found['who']}.")
    worked_for = " ".join(current.jobs)
    aims = {
        title: aim.strip()
        for title, _colon, aim in (one.partition(":") for one in current.quest_aims)
    }
    for quest in current.active_quests:
        title = quest.partition(":")[0].strip(" .")
        if title in current.quiet_quests:
            continue  # nobody has spoken of it in a long while
        if title and title not in worked_for and title != "Answer the opening call":
            if _already_there(title, current):
                continue
            if _AT_NIGHT.search(f"{title} {aims.get(title, '')}") and re.search(
                r"\b(?:dawn|morning|afternoon|evening)\b", current.clock
            ):
                moves.append("Find somewhere to wait until nightfall.")
                continue
            who = _who_could_know(title, current)
            if who and who.split()[0] in title:
                who = ""  # "Ask Anselm Grey about “Meet Anselm Grey”"
            moves.append(
                _next_step(title, aims.get(title, ""))
                if not who
                else f"Ask {who} about “{title}”."
                if who.split()[0] in current.scene_summary
                else f"Look for {who} and ask about “{title}”."
            )
    moves += list(current.in_hand[:1])
    moves += [
        f"Ask {one.who} for the {one.pay} you were promised."
        for one in current.words_given
        if one.earned and is_called(one.who, current.scene_summary)
    ][:1]
    # Whoever isn't here can't be asked: that used to be answered by somebody else, who knew nothing of it.
    moves += [
        f"{'Ask' if who in current.scene_summary else 'Go and see'} {who} about “{title}”."
        # “Go and see Marta about the ferry”, while the dead climb out of the market square: not now.
        for who, title, _line in (
            [] if current.on_a_story and current.stalled < 3 else current.work_on_offer[:2]
        )
    ]
    moves += [f"See what is wrong at {place}." for place in current.troubled[:1]]
    if _ALL_HELL.search(current.scene_summary):
        return moves + last  # nobody asks what wool costs while the dead climb out of the ground
    if re.search(r"\b(?:evening|night)\b", current.clock) and current.work_on_offer:
        last.insert(0, "Find a bed for the night.")
    if current.trade_talk.startswith("Trade goods here"):  # not on a ghost ship
        last.append("Ask what is cheap and what is dear today.")
    return moves + last


def _offered_here(current: WorldSnapshot, told: str) -> list[str]:
    """ "Are you ready to take on this challenge?": then yes is the first idea."""
    # The whole name: Fenwick the printer isn't Toby Fenwick with the sick cow.
    return [f"Take {who}'s job." for who, *_rest in current.work_on_offer if who in told][:1]


def _hurt(hero: CharacterSnapshot | None) -> bool:
    return hero is not None and 0 < hero.current_hp * 2 < hero.max_hp


def _who_could_know(title: str, current: WorldSnapshot) -> str:
    """Somebody the hero has met who turns up in the next clue, and isn't behind it all."""
    for riddle in current.mysteries:
        if riddle.title != title:
            continue
        left = [clue for number, clue in enumerate(riddle.clues) if number not in riddle.found]
        for person in current.npcs if left else ():
            name = person.partition(",")[0].strip()
            words = [word for word in name.split() if len(word) > 3 and word[0].isupper()]
            if name != riddle.who and any(word in left[0] for word in words):
                return name
    return ""


_JOB = re.compile(
    r"(?P<title>[^:]+): (?P<who>[^,]+),.*? pays (?:the hero )?(?P<pay>[\d,]+) gp when (?P<done>.+?)\. Where:"
)


def _paid_for(gained: Iterable[str], current: WorldSnapshot, told: str) -> str:
    """Whoever wanted a job done counts out just what they promised: then they think it's done."""
    from dndllm26.game.coins import _coin

    sums = {coin[1] for item in gained if (coin := _coin(item)) and coin[0] == "gp"}
    for line in current.jobs:
        job = _JOB.match(line)
        if job and int(job["pay"].replace(",", "")) in sums and job["who"].split()[0] in told:
            return job["title"]
    return ""


_MEETING = re.compile(
    r"^(?i:meet(?:ing)?|see|visit|speak|talk)(?: with| to| up with)? (?:[Tt]he |an? )?(?P<who>(?:[A-Z][\w'’-]+ ?){1,3})$"
)


def _met(current: WorldSnapshot, action: str, told: str) -> str:
    """ "Meeting Lucan Bright" is over when the hero has gone to see him and he is there."""
    scene = re.sub(r"[\"“][^\"”]*[\"”]", " ", told)
    for quest in current.active_quests:
        title = quest.partition(":")[0].strip()
        meeting = _MEETING.match(title)
        if meeting is None:
            continue
        first = re.escape(meeting["who"].split()[0])
        if re.search(rf"\b{first}\b", action, re.I) and re.search(
            rf"\b(?i:{first})(?: [A-Z][\w-]+)?(?:['’]s (?:eyes?|face|expression|voice|brow|gaze|lips|smile))?"
            r" (?:\w+ly )?\w+s?\b", scene,
        ):  # fmt: skip
            return title
    return ""


_GLAD = re.compile(
    r"\bthank(?:s| you| god| the gods)?\b|\brelie(?:f|ved)\b|\bgrate(?:ful|fully)\b|\bgratitude\b|\bwell done\b|"
    r"\byou did it\b|\bit(?:'s| is) over\b|\bat last\b|\bcouldn't have\b", re.I,
)  # fmt: skip
_SETTLES_IT = re.compile(
    r"\b(?:tell|report|show|bring|explain|give|hand|pull|clear|clean|kill|catch|free|mend|fix|repair|stop|"
    r"finish|settle|return|deliver|over|done|back|safe|gone|dead)\w*\b", re.I,
)  # fmt: skip


_IT_IS_SETTLED = re.compile(
    r"\b(?:matter|issue|trouble|dispute|case|problem|affair|job|task|mystery|business)\b[^.!?\"“”]{0,30}"
    r"\b(?:resolved|settled|over|closed|solved|dealt with|done|complete[d]?|behind you)\b|"
    r"\b(?:justice|order) (?:is|has been) (?:done|restored)\b", re.I,
)  # fmt: skip


def _job_is_settled(current: WorldSnapshot, told: str) -> str:
    """The job at this very place, when the scene says that the matter is resolved, also with nobody there
    to say thank you."""
    from dndllm26.game.places import at_the_spot

    if not _IT_IS_SETTLED.search(told):
        return ""
    for line in current.jobs:
        job = _JOB.match(line)
        where = re.search(r"\. Where: (?P<spot>[^.]+)\.", line)
        if job and where and (
            at_the_spot(where["spot"], current.current_location) or where["spot"] in told
        ):  # fmt: skip
            return job["title"]
    return ""


def _client_is_glad(current: WorldSnapshot, action: str, told: str) -> str:
    """The job whose client is there and relieved, when the move may have settled it."""
    if not _SETTLES_IT.search(action) or not _GLAD.search(told.replace("’", "'")):
        return ""
    for line in current.jobs:
        job = _JOB.match(line)
        if job and job["who"].split()[0] in told:
            return job["title"]
    return ""


async def _really_done(
    models: ModelService, title: str, current: WorldSnapshot, told: str, *, claimed: bool = True
) -> tuple[bool, str]:
    """A job ends with money, so the claim that it's done gets a second look. Returns whether it is,
    and otherwise what's left to do."""
    from dndllm26.game.text import is_similar_choice

    job = next(
        (
            found
            for line in current.jobs
            if (found := _JOB.match(line))
            and (
                found["title"].casefold() == title.casefold()
                or is_similar_choice(found["title"], title)
            )
        ),
        None,
    )
    if job is not None:
        name, condition = job["title"], job["done"]
        if name.startswith("Trouble at "):
            condition = f"the {name[0].lower()}{name[1:]} is over, or {job['who']} says that it is"
    else:
        riddle = next(
            (one for one in current.mysteries
             if one.title.casefold() == title.casefold() or is_similar_choice(one.title, title)), None,
        )  # fmt: skip
        if riddle is None:
            return True, ""
        name = riddle.title
        condition = (
            f"{riddle.done}, or it is settled another way and {riddle.who} won't go on with it"
        )
    if claimed and name in current.claimed_done:
        return True, ""
    return await _come_true(models, condition, current, told)


_REWARD = r"(?:reward|payment|fee|wages?|pay|purse|pouch|gold|coins?)"
_HANDS_IT_OVER = re.compile(
    rf"\b(?:here(?:'s| is| are)|hands?|gives?|counts?(?: out)?|pulls? out|takes? out|presses|slides?|passes|pushes|pours?|tosses|pays?)\b"
    rf"[^.!?]{{0,60}}\b{_REWARD}\b", re.I,
)  # fmt: skip
_EARNED = re.compile(
    r"\b(?:rewards?|as (?:i |we )?(?:promised|agreed)|(?:you(?:'ve| have)? |well[- ])earned|what i (?:owe|promised)|your (?:pay|payment|fee|wages))\b",
    re.I,
)
_ON_A_CONDITION = re.compile(
    r"\b(?:once|when|until|unless|if|half now|in advance|up ?front)\b", re.I
)


def _client_pays(current: WorldSnapshot, action: str, told: str) -> str:
    """The hero has been where the job was, comes back with word of it, and whoever wanted it done counts out
    the reward: then it's done, whatever a second look would say. Returns the job's title."""
    told = told.replace("’", "'")
    if not _SETTLES_IT.search(action):
        return ""
    paying = [one for one in re.split(r"(?<=[.!?])[\"”]?\s+", told) if _HANDS_IT_OVER.search(one)]
    if not any(not _ON_A_CONDITION.search(one) for one in paying) or not _EARNED.search(told):
        return ""
    for line in current.jobs:
        job = _JOB.match(line)
        if job and job["title"] in current.been_there and job["who"].split()[0] in told:
            return job["title"]
    return ""


_FINISHED = re.compile(
    r"\byou (?:\w+ly )?(?:have |are )?(?:finish(?:ed)?|completed?|done with|wrap(?:ped)? up)\b|"
    r"\b(?:everything|the (?:\w+ )?(?:room|place|house|floor|inn|yard|work|job|chore|task)s?) is (?:now )?"
    r"(?:clean|done|finished|in order|back in place|spotless)\b|"
    r"\b(?:confess\w*|admits?|comes? clean|restor(?:es?|ed|ing)|resolved?|settled|solved|cleared up|"
    r"the (?:whole )?truth|mystery is|sets? things right|put right)\b", re.I,
)  # fmt: skip


_A_TREASURE = re.compile(
    r"\b(?:treasures?|hoards?|chests?|riches|loot|valuables|buried gold)\b", re.I
)
_LAID_BARE = re.compile(
    r"\b(?:reveal\w*|contain\w*|holds?|inside|find|finds|lies?|lying|full of|filled with|glitter\w*|gleam\w*|glint\w*)\b"
    r"[^.!?]{0,90}\b(?:gold|coins?|jewels?|gems?|treasures?|silver)\b", re.I,
)  # fmt: skip


_LOOKS_INTO = re.compile(
    r"^(?:investigate|explore|search|examine|inspect|look into|check(?: out)?) (?:the |a |an |his |her |their )?(?P<what>.+)$",
    re.I,
)
_FINDS_OUT = re.compile(
    r"\byou (?:\w+ly )?(?:discover|uncover|realize|piece together|find (?:that|out|the source|the cause))\b|"
    r"\breveal(?:s|ed|ing)\b", re.I,
)  # fmt: skip


def _looked_into(quest: str, told: str) -> bool:
    """ "Investigate the wreck", and here the hero is, with the hull open in front of them."""
    looks = _LOOKS_INTO.match(quest.partition(":")[0].strip(" ."))
    words = re.findall(r"[a-z]{4,}", looks["what"].casefold()) if looks else []
    return bool(words) and all(
        re.search(rf"\b{word.rstrip('s')}", told.casefold()) for word in words
    )


def _chore_done(current: WorldSnapshot, action: str, dm_text: str) -> str:
    """ "Clean Up", when the scene says that the sweeping is finished: a small quest that nobody
    pays for and nobody is behind. Returns its line, or ''."""
    scene = re.sub(r"[\"“][^\"”]*[\"”]", " ", dm_text)
    finished, laid_bare = _FINISHED.search(scene), _LAID_BARE.search(scene)
    found_out = _FINDS_OUT.search(scene)
    if not (finished or laid_bare or found_out):
        return ""
    paid = " ".join(current.jobs)
    riddles = {one.title for one in current.mysteries if one.clues}
    told = _place_words(
        f"{action} {dm_text}" + (f" {current.current_location}" if laid_bare else "")
    )
    for quest in reversed(current.quest_aims or current.active_quests):
        title, _colon, objective = quest.partition(":")
        if title in riddles or title in paid or title == "Answer the opening call":
            continue
        if _looked_into(quest, f"{action} {scene} {current.current_location}"):
            return quest
        if not finished and not (laid_bare and _A_TREASURE.search(objective or title)):
            continue  # an open chest ends a treasure hunt, and nothing else
        if len(_place_words(objective or title) & told) >= 2:
            return quest
    return ""


async def _come_true(
    models: ModelService, condition: str, current: WorldSnapshot, told: str
) -> tuple[bool, str]:
    system, user = build_come_true_messages(condition, current.scene_summary, told)
    try:
        answer = await models.chat_structured(
            system,
            user,
            ComeTrueOutput,
            model=models.utility_model,
            temperature=0.0,
            num_predict=80,
        )
    except (ModelUnavailableError, ModelResponseError):
        return True, ""
    left = " ".join(answer.still_to_do.split())[:120]
    if answer.true_now and re.fullmatch(r"\W*nowhere\W*", answer.shown_by, re.I):
        return False, left  # said to be so, with nothing to show for it
    return answer.true_now, left


async def analyse_world_update(
    models: ModelService,
    dm_text: str,
    current: WorldSnapshot,
    *,
    action: str = "",
    authoritative_events: tuple[str, ...] = (),
    bootstrap: bool = False,
    protagonist: str = "",
    party_names: tuple[str, ...] = (),
    adventure: AdventureSnapshot | None = None,
    party: tuple[CharacterSnapshot, ...] = (),
    claim: bool = False,
    failed: bool = False,
    context: CampaignContext | None = None,
) -> WorldUpdate:
    """`context`: what the storyteller was told, for a model that has it in mind already."""
    parsed_choices = extract_choices(dm_text)
    fallback_choices = (
        parsed_choices
        or list(current.choices)
        or [
            "Ask a follow-up question.",
            "Inspect the immediate area.",
            "Move carefully onward.",
        ]
    )
    fallback = WorldUpdateOutput(
        location=current.current_location or "Unknown location",
        objective=current.active_objective or "Choose the next move.",
        summary=fallback_summary(dm_text) or current.scene_summary or "The scene is unfolding.",
        choices=fallback_choices,
        facts=list(current.facts),
        npcs=list(current.npcs),
    )
    leave_out = _cant_matter(current, party, adventure, f"{dm_text} {action}")
    if authoritative_events:  # a fight has already done its harm, spells and healing
        leave_out = (*leave_out, *_FOUGHT_OUT)
    if failed:
        leave_out = (*leave_out, "inspiration_awarded")
    if current.factions and "faction_standing" in leave_out:
        leave_out = tuple(field for field in leave_out if field != "faction_standing")
    hero = next((one for one in party if one.role == "protagonist"), None)
    system, user = build_world_update_messages(
        dm_text,
        current,
        action=action,
        authoritative_events=authoritative_events,
        protagonist=protagonist,
        party_names=party_names,
        adventure=adventure,
        leave_out=leave_out,
        carries=hero.inventory if hero else (),
        opening=shared_opening(context)
        if context is not None and getattr(models, "shares_reading", False)
        else None,
    )
    try:
        extracted = await models.chat_structured(
            system,
            user,
            WorldUpdateOutput,
            model=models.utility_model,
            temperature=0.0,
            num_predict=1200,  # a busy turn is ~660 tokens of JSON; never cut it off
            leave_out=leave_out,
        )
    except (ModelUnavailableError, ModelResponseError) as exc:
        logger.warning("Utility world-state analysis fell back to deterministic parsing: %s", exc)
        extracted = fallback

    offered = [choice for choice in extracted.choices if not _matches_party(choice, party_names)]
    choices = clean_choice_list(
        sensible(
            clean_choice_list(offered, limit=6),
            scene=dm_text,
            before="" if extracted.location_changed else _scene_before(context, dm_text),
            hero=hero,
            world=current,
        )
    ) or clean_choice_list(
        [choice for choice in fallback.choices if not _matches_party(choice, party_names)]
    )
    recent = [
        *current.choices,
        *current.recent_choices,
        *current.recent_actions,
        *([action] if action else []),
    ]
    done = [*current.recent_actions, *([action] if action else [])]
    choices = fresh_choices(
        choices,
        recent,
        scene="" if current.delve_room else dm_text,
        done=done,
        errands=[
            *_offered_here(current, dm_text),
            *bring_it_out(dm_text, hero.inventory if hero else ()),
            *_errands(current, hurt=_hurt(hero)),
        ],
        nobody=current.delve_room is not None,
        # Nobody has gone anywhere: the galley they didn't search is still there.
        earlier=[]
        if extracted.location_changed or current.delve_room
        else sensible(current.choices, scene=dm_text, hero=hero, world=current),
    )
    if not choices:
        choices = ["Assess the immediate situation.", "Proceed cautiously."]
    choices = [choice[:1].upper() + choice[1:] for choice in choices]
    summary = clean_extracted_text(
        extracted.summary,
        fallback.summary,
        limit=260,
        default="The scene is unfolding.",
    )
    if protagonist:
        summary = safe_second_person_narration(summary, protagonist)
    extracted = _without_filler(extracted)
    if authoritative_events:
        extracted = extracted.model_copy(update={field: [] for field in _FOUGHT_OUT})
    gained, lost = _what_moved(extracted, action, dm_text)
    started = _real_quest(extracted)
    completed = " ".join(extracted.quest_completed.split())[:160]
    if started and completed.casefold().strip(" .!") == started.casefold():
        started = completed = ""  # opening and closing the same quest at once is an echo
    not_yet = ""
    completed = completed or _paid_for(gained, current, dm_text)
    if paid_off := _client_pays(current, action, dm_text):
        completed = paid_off
        from dndllm26.game.coins import _coin

        # The game pays what was agreed. A sum that the scene made up isn't on top of that.
        gained = [item for item in gained if _coin(item) is None]
    elif completed:
        done, left = await _really_done(models, completed, current, f"{action}\n{dm_text}")
        if not done:
            not_yet, completed = completed, ""
            if left and left.casefold().strip(" .") != "nothing":
                extracted = extracted.model_copy(
                    update={"objective": left[:1].upper() + left[1:], "objective_changed": True}
                )
    elif met := _met(current, action, dm_text):
        completed = met
    elif glad := _job_is_settled(current, dm_text) or _client_is_glad(current, action, dm_text):
        # "Thank you, Cora. The salt will be white again": then the job may well be done.
        done, _left = await _really_done(
            models, glad, current, f"{action}\n{dm_text}", claimed=False
        )
        completed = glad if done else ""
    elif (
        riddle := next(
            (
                one
                for one in current.mysteries
                if len(one.clues) - len(one.found) <= 1 and one.who.split()[0] in dm_text
            ),
            None,
        )
    ) and riddle.title not in current.claimed_done:
        # The hero is face to face with whoever is behind it: is it settled?
        done, _left = await _really_done(models, riddle.title, current, f"{action}\n{dm_text}")
        completed = riddle.title if done else ""
    elif chore := _chore_done(current, action, dm_text):
        title, _colon, objective = chore.partition(":")
        done, _left = await _come_true(
            models,
            f"this has been done: {objective.strip() or title}",
            current,
            f"{action}\n{dm_text}",
        )
        completed = title if done else ""
    return WorldUpdate(
        quest_not_yet=not_yet,
        location=clean_extracted_text(
            extracted.location
            if bootstrap or _moved(extracted, current.current_location, dm_text)
            else _went_there(action, dm_text) or current.current_location,
            current.current_location,
            limit=120,
            default="Unknown location",
        ),
        objective=clean_extracted_text(
            extracted.objective
            if bootstrap or extracted.objective_changed
            else current.active_objective,
            current.active_objective,
            limit=180,
            default="Choose the next move.",
        ),
        summary=summary,
        choices=tuple(choices[:4]),
        facts=_merge_memory(
            _remove_resolved(current.facts, extracted.resolved_facts), extracted.facts
        ),
        npcs=_merge_npcs(current.npcs, extracted.npcs, party_names),
        items_gained=tuple(without_coins(gained, dm_text) if claim else gained),
        said="" if claim else action,
        items_lost=tuple(lost),
        adventure_part=" ".join(extracted.adventure_part.split())[:200],
        on_plot=extracted.on_plot,
        quest_started=started,
        quest_objective=" ".join(extracted.quest_objective.split())[:500],
        quest_completed=completed,
        quest_failed=" ".join(extracted.quest_failed.split())[:160],
        inspiration_awarded=_real_reason(extracted),
        time_of_day=extracted.time_of_day.strip()[:20],
        companion_joined=" ".join(extracted.companion_joined.split())[:160],
        companion_left=" ".join(extracted.companion_left.split())[:100],
        harm=_lines(extracted.harm),
        healing=_lines(extracted.healing),
        conditions_gained=_lines(extracted.conditions_gained),
        conditions_lost=_lines(extracted.conditions_lost),
        spells_cast=tuple(" ".join(line.split())[:120] for line in extracted.spells_cast[:6]),
        npc_attitudes=tuple(" ".join(line.split())[:240] for line in extracted.npc_attitudes[:6]),
        faction_standing=tuple(
            " ".join(line.split())[:240] for line in extracted.faction_standing[:4]
        ),
    )
