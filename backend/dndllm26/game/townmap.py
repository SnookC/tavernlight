"""The town on one sheet. The story names a place now and then: the Second-Best Inn, Elara's Shop, a
mill by the weir. Here every one of them gets its own spot, and what a town has anyway gets a name, so
that the smithy is the same smithy next month, for the player and for the storyteller alike.

Nothing here decides anything. It's where things are, who is there, and what there is to do."""

from __future__ import annotations

import random
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import Campaign, CampaignAdventure, FallenHero, NpcMemory, Turn, WorldState
from dndllm26.game.evening.common import keep, latest
from dndllm26.game.places import place_key, same_place, travel_map

STATE = "town_named"
EXTRAS, OUTSIDE, MINE = 14, 10, 10


@dataclass(frozen=True)
class Kind:
    key: str
    word: str  # "the smithy", for a sentence
    finds: str  # what the story calls one
    names: tuple[str, ...]
    keeper: tuple[str, ...]  # what they are, for whoever keeps it
    what: str
    quarter: str  # heart, hill, lower, water or gate
    busy: tuple[str, ...]  # when there's most going on
    panel: str = ""  # where the Journal has more
    opens: str = ""  # and what the button says


ALL_DAY = ("morning", "afternoon")
# The market dialog has it too: nobody sells at night, unless the hero is talking to them already.
SHUT_AT_NIGHT = frozenset({"market", "arms", "potions", "magic", "hall", "library", "bank"})
PEOPLE = (
    "Agda Fennimore", "Bertil Ochs", "Clementine Rudge", "Dorrit Halfpenny", "Egon Tallow", "Floris Quince",
    "Gwendolen Shore", "Hubert Lamb", "Ingrid Sallow", "Jasper Oakapple", "Kirsten Dabb", "Lorenz Whitlow",
    "Mabel Stoat", "Nicodemus Farthing", "Ophelia Grubb", "Pepijn Vandermolen", "Quentin Mudge", "Rosamund Pike",
    "Sebald Crumb", "Thea Larkspur", "Ulrich Poole", "Verena Sixpence", "Willem Thrush", "Xenia Brandt",
    "Yorick Plum", "Zelda Hopgood", "Albrecht Finch", "Beatrix Mould", "Casper Dunnock", "Dagmar Trout",
    "Ezra Bellweather", "Frieda Snell", "Gustav Hedgerow", "Hanne Pepperell",
)  # fmt: skip
KINDS = (
    Kind("inn", "the inn", r"inn|tavern|taproom|alehouse|hostel|pub",
         ("The Drowsy Goose Inn", "The Second Helping Inn", "The Lamp and Ladder Tavern",
          "The Three Larks Inn", "The Patient Horse Tavern", "The Warm Corner Inn"),
         ("who knows what everybody owes", "who has heard it before, and wants to hear it again",
          "who waters nothing but the flowers"),
         "A bed, a hot supper, and everybody's news. In the evening there's a game on in the back.", "heart",
         ("evening", "night"), "evening", "The evening here"),
    Kind("market", "the market", r"market(?:place)?|bazaar|(?:market|trade|trading) (?:hall|square)|fair",
         ("The Old Market", "The Saturday Market", "The Long Market", "The Market under the Arches"),
         ("who runs the stalls with a whistle", "who weighs things twice, and smiles once"),
         "Bread, boots, rope and rumors. What you can carry, somebody here will sell you.", "heart",
         ("dawn", "morning")),
    Kind("arms", "the smithy", r"blacksmith(?:'s)?|smithy|forge|foundry|(?:weapon|blade|sword)smith(?:'s)?|armou?rer(?:'s)?|armou?ry",
         ("Ember and Daughter's Forge", "The Cold Anvil Smithy", "Hammer and Sons Smithy", "The Singing Forge"),
         ("who talks to the iron, and not to you", "who can tell by your boots how you fight"),
         "Blades, mail, and dents taken out while you wait.", "lower", ALL_DAY),
    Kind("potions", "the apothecary", r"apothecar(?:y|ies)|herbalist(?:'s)?|alchemist(?:'s)?|(?:potion|herb) shop|healer(?:'s)?",
         ("The Green Drawer Apothecary", "Nettle and Balm Apothecary", "The Steady Hand Apothecary",
          "The Silver Spoon Apothecary"),
         ("who tastes everything first", "who has buried fewer than most"),
         "Healing by the bottle, and herbs by the handful.", "heart", ALL_DAY),
    Kind("magic", "the curiosity shop",
         r"wonders|marvels|curios|curiosit(?:y|ies)|oddities|arcana|relics|enchanter(?:'s)?|magic(?:al)? (?:shop|store|emporium)",
         ("The Unlikely Window Curios", "Last Tuesday's Curios", "The Owl's Curios", "Please Don't Touch Curios"),
         ("who sold you that already, next week", "whose cat does the accounts"),
         "Things that hum. Not everything in the window is for sale, and one of them isn't a thing.", "hill",
         ("afternoon", "evening")),
    Kind("temple", "the temple", r"temple|chapel|shrine|cathedral|church|sanctuary",
         ("The Temple of the Patient Moon", "The Temple on the Steps", "The Lantern Chapel",
          "Saint Orrin's Church"),
         ("who listens with the whole face", "who was a soldier, and doesn't say where"),
         "Candles, quiet, and for a price in diamonds somebody back who had gone.", "hill", ("dawn", "evening")),
    Kind("hall", "the town hall", r"(?:town|city|village|guild|moot) ?hall|council|courthouse|mayor\b.*office",
         ("The Town Hall", "The Guildhall", "The Moot Hall"),
         ("who has a form for it", "who will see you now, or on Thursday"),
         "The notice board is on the left. Work, warnings, and a lost cat since spring.", "heart", ALL_DAY,
         "work", "The notice board"),
    Kind("watch", "the watch house", r"watch ?house|guard ?house|barracks|jail|gaol|garrison|guard post",
         ("The Old Watch House", "The Mill Street Watch House", "The Blue Lamp Watch House"),
         ("who has had a long day since Tuesday", "who knows you, and hasn't decided yet"),
         "Four cells, one kettle, and a board with faces on it.", "lower", ("night",), "work", "Who's wanted"),
    Kind("library", "the library", r"library|archives?|academy|university|scriptorium|college",
         ("The Quill House Library", "The Archive of Small Matters", "The Lower Library"),
         ("who can hear a page being folded", "who has read it, and won't tell you the end"),
         "Somebody wrote it down once. The trouble is finding where.", "hill", ALL_DAY, "map", "What's on the map"),
    Kind("bank", "the bank", r"bank|mint|money ?lender(?:'s)?|moneychanger(?:'s)?",
         ("The Careful Bank", "The Bank of Penny and Daughters", "The Old Bank"),
         ("who bites every coin, from habit", "who remembers your grandfather's loan"),
         "They look after your money, and now and then at you.", "heart", ALL_DAY, "fortune", "Your fortune"),
    Kind("theater", "the theater", r"theat(?:er|re)(?! of)|playhouse|opera|music hall",
         ("The Paper Moon Playhouse", "The Grand Old Theater", "The Trapdoor Theater"),
         ("who has died on that stage nine hundred times", "who'll remember your name when it's in lights"),
         "Tonight: a tragedy, if they remember it, and otherwise a comedy.", "heart", ("evening",)),
    Kind("pit", "the fighting pit", r"(?:fighting |boxing )?(?:pit|ring|arena)|boxing tent|gymnasium",
         ("The Barrel Pit", "The Sawdust Ring", "The Tannery Pit"),
         ("who holds the bets and the towel", "who has one good ear, and uses it"),
         "Two go in. There's money on it, and a bucket.", "lower", ("evening", "night"), "evening", "Who's fighting"),
    Kind("stables", "the stables", r"stables?|livery|horse (?:market|fair)|coach(?:ing)? house|caravan ?serai",
         ("Halter's Stables", "The Long Stables", "The East Gate Stables"),
         ("who smells of horse, and is glad of it", "who can find you a mule, but not a nice one"),
         "Where the road begins: carts, mules, and somebody who's just been there.", "gate", ("dawn", "morning"),
         "journeys", "Far places"),
    Kind("harbor", "the harbor", r"harbou?r|docks?|dockside|quays?|wharf|port|pier|waterfront|landing",
         ("The Old Quays", "The Herring Wharf", "The Long Pier"),
         ("who counts the masts at breakfast", "who has never learned to swim"),
         "Tar, gulls, and ships that go wherever it says on the crate.", "water", ("dawn", "morning"),
         "ship", "Ships"),
    Kind("yard", "the graveyard", r"grave ?yard|cemetery|burial ground",
         ("The Yew Tree Graveyard", "The Old Graveyard", "The Graveyard on the Hill"),
         ("who digs, and hums", "who knows who is where, and under what name"),
         "Yews, a bench, and everybody's grandmother.", "gate", ("evening", "night")),
)  # fmt: skip
KIND = {one.key: one for one in KINDS}
_FINDS = [(one, re.compile(rf"\b(?:{one.finds})\b", re.I)) for one in KINDS]
# A mint or a theater of one's own is a business with a name; a shop that isn't any of these is a door in
# a street.
_A_DOOR = re.compile(
    r"\b(?:shop|store|boutique|office|house|residence|workshop|studio|rooms?|place|parlou?r|bakery|brewery|"
    r"warehouse|salon|gallery|museum|exchange|baths?|bathhouse|school|hospital|orphanage|corner|stall|emporium|"
    r"street|lane|alley|square|plaza|garden|fountain|barrel|cellar|club|salt pans|printing house)\b", re.I,
)  # fmt: skip
_OUTSIDE = re.compile(
    r"\b(?:farm|farmhouse|mill|tower|lighthouse|monastery|abbey|cottage|lodge|belfry|granary|cliffs?|gallows|"
    r"vineyard|manor|estate|orchard|castle|keep|ruins?|outskirts|weir|bridge|quarry|mine|cave|wreck(?:ed ship)?|"
    r"camp|crossroads|ferry|hut|tombs?|crypt|windmill|watermill|meadow|pond|valley|vale|shaft|hives|apiary|"
    r"pastures?|fields|dam|hill|grove|salt ?works)\b", re.I,
)  # fmt: skip
# What lies at the quay when it isn't out.
_AFLOAT = re.compile(r"\b(?:fleet|barges?|boats?|ships?|lighters|shipyard|shipping)\b", re.I)
_SHIPS = frozenset(
    {"ship", "barges", "fleet"}
)  # by the business's key: "The Good Intention" doesn't say
_FAR = re.compile(
    r"^(?:on the trail|the road|road|trail|behind a door|campaign opening|unknown)\b|, (?:in|behind|under|beyond) (?:the|a) |"
    r"\b(?:flats|desert|marsh(?:es)?|swamp|mountains?|forest|woods?|sea|island|glacier|plains?|hoard|city of)\b", re.I,
)  # fmt: skip
_A_TOWN = re.compile(
    r"\b(?:town|city|village|port|hamlet|metropolis|capital|harbou?r|market|streets?|tavern|inn)\b",
    re.I,
)
_BY_THE_SEA = re.compile(
    r"\b(?:port|harbou?r|sea(?:side|port)?|coast(?:al)?|docks?|quays?|ships?|island|pirates?|sailors?)\b",
    re.I,
)
_RIVER = re.compile(r"\b(?:river|riverside|barges?|canals?|ferry)\b", re.I)
_CITY, _VILLAGE = (
    re.compile(r"\b(?:city|metropolis|capital)\b", re.I),
    re.compile(r"\b(?:village|hamlet)\b", re.I),
)
_CALLED = re.compile(
    r"\b(?:town|city|village|port|hamlet|streets|people|folk|walls|gates) of (?P<name>(?:[A-Z][\w'’-]+)(?: [A-Z][\w'’-]+)?)"
)


_GOES = re.compile(
    r"\b(?:go|going|head|walk|visit|enter|step|stop|look|call|return|run|hurry|knock|drop)\b", re.I
)


# --- What it's called --------------------------------------------------------------------------------


def name_of(session: Session, campaign_id: int, setting: str) -> str:
    """The player's word first, then the story's own. Nobody makes one up."""
    if given := str(latest(session, campaign_id, STATE).get("name", "")):
        return given
    if found := _CALLED.search(setting):
        return found["name"]
    scenes = (
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM", col(Turn.content).contains(" of "))
    )  # fmt: skip
    # How the tale opens counts for two: "the trading city of Eldoria", and never again by its name.
    opening = session.exec(scenes.order_by(col(Turn.id)).limit(3)).all()
    lately = session.exec(scenes.order_by(col(Turn.id).desc()).limit(80)).all()
    votes = Counter(found["name"] for one in [*opening, *lately] for found in _CALLED.finditer(one))
    for one in opening:
        votes.update(found["name"] for found in _CALLED.finditer(one))
    name, count = votes.most_common(1)[0] if votes else ("", 0)
    return name if count > 1 else ""


def call_it(session: Session, campaign_id: int, name: str) -> str:
    cleaned = " ".join(name.split())[:40]
    if cleaned and not re.search(r"[^\W\d_]", cleaned):
        raise ValidationError("A town needs a name that can be said.")
    keep(session, campaign_id, STATE, {"name": cleaned})
    session.commit()
    return (
        f"This town is called {cleaned} from now on." if cleaned else "The town has no name again."
    )


# --- What's in it ------------------------------------------------------------------------------------


def _sorted_out(places: Sequence[dict[str, Any]], people: set[str]) -> tuple[dict[str, str], list[str], list[str]]:  # fmt: skip
    """(the first of every kind, the other doors, what lies outside the walls), by the story's names."""
    first: dict[str, str] = {}
    doors: list[tuple[int, int, str]] = []
    outside: list[tuple[int, int, str]] = []
    for at, one in enumerate(places):
        name = str(one["name"])
        if _FAR.search(name) or name.casefold() in people:
            continue
        if any(
            same_place(name, known) for known in [*first.values(), *(door for *_n, door in doors)]
        ):
            continue
        kind = next((kind for kind, finds in _FINDS if finds.search(name)), None)
        if kind and kind.key in first and re.fullmatch(kind.finds, place_key(name), re.I):
            continue  # "the docks", once the harbor is there: the same gulls
        if kind is not None and kind.key not in first:
            first[kind.key] = name
        elif kind is not None or _A_DOOR.search(name):
            doors.append((-int(one["visits"]), at, name))
        elif _OUTSIDE.search(name):
            outside.append((-int(one["visits"]), at, name))
        elif re.search(r"['’]s?(?: |$)", name):  # Cartwright's End
            doors.append((-int(one["visits"]), at, name))
    # The ones they go to most, and always in the order in which they were found.
    some = sorted(sorted(doors)[:EXTRAS], key=lambda one: one[1])
    beyond = sorted(sorted(outside)[:OUTSIDE], key=lambda one: one[1])
    return first, [name for *_n, name in some], [name for *_n, name in beyond]


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


def _with_the(name: str) -> str:
    """In a sentence: "the harbor", "the Second-Best Inn", and "Elara's Shop" as it is."""
    if re.match(r"(?:the|a|an) ", name, re.I):
        return name[:1].lower() + name[1:]
    if re.search(r"['’]s? ", name) or not any(
        found.search(name) for found in (*(finds for _kind, finds in _FINDS), _A_DOOR, _OUTSIDE)
    ):
        return name
    plain = all(word[:1].islower() for word in name.split()[1:])
    return f"the {name.lower() if plain else name}"


def _keepers(campaign_id: int) -> dict[str, tuple[str, str]]:
    """Who stands behind which counter: nobody from the notice board, so it never has to change."""
    dice = random.Random(f"town:{campaign_id}:keepers")
    people = dice.sample(PEOPLE, len(KINDS))
    return {
        kind.key: (name, dice.choice(kind.keeper)) for kind, name in zip(KINDS, people, strict=True)
    }


def _size(setting: str, known: int) -> str:
    if _VILLAGE.search(setting) and not _CITY.search(setting):
        return "village"
    return "city" if _CITY.search(setting) or known > 14 else "town"


def _plan(session: Session, campaign_id: int) -> dict[str, Any] | None:
    """Everything that stays as it is from one visit to the next. None where there's no town to draw."""
    from dndllm26.game.holdings import owned
    from dndllm26.game.jobs import names_about

    campaign = session.get(Campaign, campaign_id)
    if campaign is None:
        return None
    setting = f"{campaign.title}. {campaign.setting}"
    been: list[dict[str, Any]] = travel_map(session, campaign_id)["places"]  # type: ignore[assignment]
    people = {name.casefold() for name in names_about(session, campaign_id)} | {
        name.casefold()
        for name in session.exec(
            select(NpcMemory.name).where(NpcMemory.campaign_id == campaign_id)
        ).all()
    }
    first, doors, outside = _sorted_out(been, people)
    if not first and not doors and not _A_TOWN.search(setting):
        return None
    mine = owned(session, campaign_id)[:MINE]
    for place, _bad in mine:
        # Whoever owns a theater owns the theater: there isn't a made-up one beside it.
        kind = next((one for one, finds in _FINDS if finds.search(place.title)), None)
        if kind and kind.key not in {*first, "harbor"} and not _FAR.search(place.title):
            first[kind.key] = place.title
    # A book's adventure has its own town, with its own smith: only what the story has shown is drawn.
    booked = session.get(CampaignAdventure, campaign_id) is not None
    size = _size(setting, len(first) + len(doors))
    told = f"{setting} {' '.join(first.values())} {' '.join(outside)}"
    water = "sea" if "harbor" in first or _BY_THE_SEA.search(told) else "river" if (
        _RIVER.search(told) or random.Random(f"town:{campaign_id}:river").random() < 0.6
    ) else ""  # fmt: skip
    dice = random.Random(f"town:{campaign_id}:names")
    small = {"inn", "market", "arms", "temple", "hall", "yard", "stables"}
    marks = {}
    for kind in KINDS:
        made_up = dice.choice(kind.names)
        if kind.key in first:
            marks[kind.key] = first[kind.key]
        elif (
            not booked
            and (size != "village" or kind.key in small)
            and (kind.key != "harbor" or water == "sea")
        ):
            marks[kind.key] = made_up
    return {
        "size": size, "water": water, "setting": setting, "marks": marks, "known": set(first),
        "doors": doors, "outside": outside, "mine": mine,
        "keepers": _keepers(campaign_id),
    }  # fmt: skip


def _in_town(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.delves.run import inside
    from dndllm26.game.journeys.travel import afoot
    from dndllm26.game.progression import in_the_wild

    return not (
        afoot(session, campaign_id) or inside(session, campaign_id) or in_the_wild(session, campaign_id)
    )  # fmt: skip


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    """For the Journal: the sheet, with everything on it."""
    from dndllm26.game.bastions.house import summary
    from dndllm26.game.clock import current_time
    from dndllm26.game.evening.feasts import view as feasts
    from dndllm26.game.jobs import jobs_view
    from dndllm26.game.nemesis import everybody
    from dndllm26.game.worlds import visit as doors_out

    plan = _plan(session, campaign_id)
    if plan is None:
        return None
    _day, hour = current_time(session, campaign_id)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    here = state.current_location if state else ""
    in_town = _in_town(session, campaign_id)
    back = "I go to" if in_town else "I go back to town, to"
    found: list[dict[str, Any]] = []

    def add(name: str, kind: str, quarter: str, **facts: Any) -> dict[str, Any]:
        one = {
            "key": place_key(name), "name": _up(name), "kind": kind, "quarter": quarter, "what": "", "keeper": "",
            "busy": False, "shut": hour == "night" and kind in SHUT_AT_NIGHT, "here": bool(here) and in_town and same_place(name, here), "new": False, "mine": False,
            "trouble": "", "notes": [], "panel": "", "opens": "", "say": f"{back} {_with_the(name)}.", **facts,
        }  # fmt: skip
        found.append(one)
        return one

    for kind in KINDS:
        if name := plan["marks"].get(kind.key):
            known = kind.key in plan["known"]
            who, they = plan["keepers"].get(kind.key, ("", ""))
            add(name, kind.key, kind.quarter, what=kind.what, busy=hour in kind.busy, new=not known,
                keeper="" if name not in kind.names else f"{who}, {they}", panel=kind.panel, opens=kind.opens)  # fmt: skip
    for name in plan["doors"]:
        kind = next((one for one, finds in _FINDS if finds.search(name)), None)
        add(name, kind.key if kind else "door", kind.quarter if kind else "")
    for name in plan["outside"]:
        add(name, "outside", "outside")
    _pin_what_is_mine(session, campaign_id, plan, found, add)
    home = summary(session, campaign_id)
    if home and home.get("name"):
        spot = next((one for one in found if same_place(one["name"], str(home["name"]))), None) or add(
            str(home["name"]), "home", "hill"
        )  # fmt: skip
        spot.update(
            name=str(home["name"]),
            kind="home",
            panel="bastion",
            opens="Your bastion",
            what="Home. Somebody has left a light on.",
        )
    by_kind = {one["kind"]: one for one in reversed(found)}
    work = jobs_view(session, campaign_id) if in_town else {"offers": []}
    if (hall := by_kind.get("hall")) and work["offers"]:
        hall["notes"].append(f"{len(work['offers'])} on the board today.")
    feast = feasts(session, campaign_id)
    if (square := by_kind.get("market")) and feast.get("today"):
        square["notes"].append(f"Today: {feast['today']['name']}.")
    if yard := by_kind.get("yard"):
        dead = session.exec(
            select(FallenHero.name).where(FallenHero.campaign_id == campaign_id)
        ).all()
        if dead:
            yard["notes"].append(f"Here {'lies' if len(dead) == 1 else 'lie'} {_list(dead[-4:])}.")
    grudge = (everybody(session, campaign_id) or [None])[-1]
    if grudge is not None and grudge.hideout and not grudge.ended:
        lair = next((one for one in found if same_place(one["name"], grudge.hideout)), None) or add(
            grudge.hideout, "lair", "outside" if _OUTSIDE.search(grudge.hideout) else "lower"
        )  # fmt: skip
        lair.update(kind="lair", panel="nemesis", opens=f"About {grudge.first}",
                    what=f"{grudge.name} is here, and says you're welcome to come.")  # fmt: skip
    for world in doors_out.open_doors(session, campaign_id, doors_out.read(session, campaign_id)):
        add("A door that wasn't there before", "gone", "heart", key=f"door:{world.key}", what=world.door,
            panel="worlds", opens="The door", say="")  # fmt: skip
        break  # a whole ring of them, for whoever has an amulet: one will do on a map
    if all(one["kind"] == "gone" for one in found):
        return None  # a ghost ship off some coast, in a book that has named no town yet
    return {
        "name": name_of(session, campaign_id, plan["setting"]), "size": plan["size"], "water": plan["water"],
        "seed": campaign_id, "hour": hour, "in_town": in_town, "places": found,
    }  # fmt: skip


def _list(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _pin_what_is_mine(session: Session, campaign_id: int, plan: dict[str, Any], found: list[dict[str, Any]], add: Any) -> None:  # fmt: skip
    for place, bad in plan["mine"]:
        if _FAR.search(place.title):
            continue
        spot = next((one for one in found if same_place(one["name"], place.title)), None)
        if spot is None:
            kind = next((one for one, finds in _FINDS if finds.search(place.title)), None)
            if (
                kind is None
                and plan["water"]
                and (place.key in _SHIPS or _AFLOAT.search(place.title))
            ):
                kind = KIND["harbor"]
            outside = bool(_OUTSIDE.search(place.title)) and kind is None
            spot = add(
                place.title, kind.key if kind else "door",
                "outside" if outside else kind.quarter if kind else "",
            )  # fmt: skip
        spot.update(
            mine=True,
            trouble=place.trouble if bad else "",
            panel="business",
            opens="Your businesses",
        )
        spot["notes"].append(f"{place.weekly:,} gp in an ordinary week.")


# --- For the storyteller --------------------------------------------------------------------------------


def for_the_gm(session: Session, campaign_id: int) -> str:
    """One line, the same from one move to the next: a model that has read it needn't read it again."""
    plan = _plan(session, campaign_id)
    if plan is None or not plan["marks"]:
        return ""
    name = name_of(session, campaign_id, plan["setting"])
    marks = "; ".join(
        f"{KIND[key].word} is {called}" for key, called in plan["marks"].items()
        if not re.fullmatch(KIND[key].finds, place_key(called), re.I)
    )  # fmt: skip
    return (
        f"{f'The town is {name}. ' if name else ''}In town, and always by these names: {marks}. "
        "Whoever wants such a place goes to that one; make up no second one."
    )


def keepers(session: Session, campaign_id: int) -> tuple[tuple[str, str], ...]:
    """(how the place is asked for, who stands there), where the story hasn't got its own people yet."""
    plan = _plan(session, campaign_id)
    if plan is None:
        return ()
    found = []
    for key, called in plan["marks"].items():
        kind = KIND[key]
        if called in kind.names:
            who, they = plan["keepers"][key]
            found.append((
                rf"\b(?:{re.escape(place_key(called))}|{kind.finds})\b",
                f"At {called} they find {who}, {they}. {kind.what}",
            ))  # fmt: skip
    return tuple(found)


def who_is_there(people: Sequence[tuple[str, str]], action: str) -> str:
    """ "I go to the smithy": who looks up, and what it's like there."""
    if not _GOES.search(action):
        return ""
    return next((line for asked, line in people if re.search(asked, action, re.I)), "")
