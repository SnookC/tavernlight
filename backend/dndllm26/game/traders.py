"""Who is selling anything where the party stands, read from the place and the last few scenes.

The market opens only at a shop, a market, an inn or with a trader in the scene. The place's name
settles it when it can ("Barthen's Provisions"). Often the place is just the town, so the story is
read too: stepping into the smithy or talking to a peddler counts, hearing about a shop doesn't.
Everything is worked out from what's saved, so taking a move back closes the shop again.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from sqlmodel import Session, col, select

from dndllm26.game.one_look import remembered
from dndllm26.db.models import GameEvent, Turn, WorldState

# What each kind of trade is called, as a place and as a person.
PLACES: dict[str, str] = {
    "arms": r"blacksmith(?:'s)?|smithy|smithies|forge|(?:weapon|blade|sword)smith(?:'s)?|"
            r"armou?rer(?:'s)?|armou?ry|fletcher(?:'s)?|bowyer(?:'s)?|weapons? shop",
    "potions": r"apothecar(?:y|ies)|herbalist(?:'s)?|alchemist(?:'s)?|(?:potion|herb) shop",
    "magic": r"(?:magic(?:al)?|curio|curiosity|wizard's|arcane|mystic(?:al)?|enchanted) (?:item |goods )?"
             r"(?:shop|store|emporium|boutique|market|bazaar)|"
             r"enchanter(?:'s)?|curios|curiosities|oddities|(?<!no )wonders|marvels|arcana|relics",
    "inn": r"inn|tavern|taproom|alehouse|hostel|lodging house|coaching house|common room",
    "general": r"shops?|boutiques?|(?:general )?store|storefront|market(?:place)?|bazaar|trading (?:post|house)|"
               r"(?:spice|silk|cloth|wool|grain|salt|corn|trade|goods|merchants?['’]?|city|grand|royal) exchange|"
               r"trading hall|(?:cloth|merchants?['’]?) hall|"
               r"emporium|mercantile|provisions|provisioner(?:'s)?|outfitter(?:'s)?|coster|"
               r"(?:market |merchant's |trader's )?stalls?|chandler(?:y|'s)?|peddler's (?:cart|wagon)",
    "stables": r"stables?|livery|horse (?:market|fair)|horse (?:trader|dealer)'s",
}  # fmt: skip
PEOPLE: dict[str, str] = {
    "arms": r"(?:black|weapon|blade|sword)?smith|armou?rer|fletcher|bowyer",
    "potions": r"apothecary|herbalist|alchemist",
    "magic": r"enchanter|(?:dealer|trader|seller) (?:in|of) (?:curios|magic\w*|relics|enchant\w*)|"
             r"magic (?:dealer|trader|seller)",
    "inn": r"innkeeper|innkeep|barkeep|bartender|barmaid|tavern ?keeper|landlord|landlady|"
           r"behind the bar",
    "general": r"(?:shop ?keeper|store ?keeper|shopkeep|merchant|trader|peddler|pedlar|vendor|"
               r"hawker|stallholder|quartermaster|provisioner)s?",
    "stables": r"stable ?(?:master|keeper|hand|boy|girl)|ostler|hostler|horse (?:trader|dealer)",
}  # fmt: skip
NAMES = {
    "arms": "The smithy", "potions": "The apothecary", "magic": "A dealer in magic",
    "inn": "The inn", "stables": "The stables", "general": "A trader",
}  # fmt: skip
_ANY_PLACE = "|".join(PLACES.values())
_ANYONE = "|".join(PEOPLE.values())
_WARES = re.compile(
    r"\b(wares|goods|merchandise|stalls?|counter|shel(?:f|ves)|for sale|on sale|prices?|priced|"
    r"haggl\w+|barter\w*|bargain\w*|gold pieces?|silver pieces?|"
    r"(?:\d+|ten|twelve|fifteen|twenty|thirty|forty|fifty|hundred) (?:gp|sp|cp|gold|silver|copper)|"
    r"buy(?:ing)?|sell(?:ing|s)?|customers?|trinkets)\b", re.I,
)  # fmt: skip
_SHUT = re.compile(
    r"\b(closed|shuttered|shut|locked|boarded|abandoned|ruined|burned|burnt|derelict|deserted|"
    r"looted|empty|collapsed|haunted|past|captive|no (?:shops?|stores?|smith\w*|market|merchants?|"
    r"traders?|one)|could|might|perhaps|tomorrow|if you)\b", re.I,
)  # fmt: skip
_ARRIVE = re.compile(
    r"\b(?:(?:step|slip|duck|push|walk|go|come|crowd|file|head|wander|stroll|hurry|lead|leads|led|"
    r"usher|ushers|bring|brings|follow|make your way)\b[^.!?;]{0,40}?"
    r"\b(?:in|into|inside|through|among|between|up to|to)"
    r"|enter|reach|arrive at|browse|visit|find (?:yourself|yourselves) (?:in|at|before)|"
    r"stand(?:ing)? (?:in|inside|at|before|among)|stop (?:at|before|in)|are (?:in|inside|at)|inside)"
    rf"\b[^.!?;]{{0,45}}?\b(?P<shop>{_ANY_PLACE})\b", re.I,
)  # fmt: skip
_LEAVE = re.compile(
    r"\byou(?:r party)?\b[^.!?;]{0,30}\b(?:"
    rf"leav(?:e|ing) (?:the|this|that|his|her|\w+'s)[^.!?;]{{0,25}}\b(?:{_ANY_PLACE}|town|village|city)\b|"
    r"(?:step|head|walk|go|stumble|slip|hurry)(?:ping|ing)? (?:back )?(?:out|outside)\b|"
    r"set (?:off|out)\b|depart\b|"
    r"back (?:out )?(?:on|onto|into|in|to) the (?:streets?|road|square|lane|alley|rain|cold|night)\b)",
    re.I,
)  # fmt: skip
_GO_SHOPPING = re.compile(
    rf"\b(?:shopping|trade with|haggle|buy|purchase|sell)\b|"
    rf"\b(?:go|head|walk|visit|enter|find|look|stop|browse|step|return|seek|make)\b"
    rf"[^.!?]{{0,50}}\b(?:{_ANY_PLACE}|{_ANYONE})\b", re.I,
)  # fmt: skip
_MOVED_ON = re.compile(
    r"\b(?:leave|exit|depart|set (?:off|out)|move on|"
    r"(?:go|head|walk|travel|ride|return|run|sneak|climb|march|make (?:my|our) way)\b"
    r"[^.!?]{0,25}\b(?:to|towards?|into|for|back|out|outside|north|south|east|west|home))\b", re.I,
)  # fmt: skip
# "I go talk to the button lady", "I walk over to her stall": still at the market.
_TO_SOMEONE = re.compile(
    r"\b(?:go|walk|head|run|come|step|move|stroll)\b(?: (?:back|over|up|on|right|straight|across|and))*"
    r"(?: (?:talk|speak|chat|ask|haggle|trade|browse|shop|buy|sell|look|see|check)\b[^.!?,;]*|"
    rf" to (?:the |a |an |her |his |their |that |this |my )?(?:[\w'-]+ ){{0,3}}?(?:{_ANYONE}|"
    r"lady|woman|man|girl|boy|seller|owner|clerk|stalls?|counter|booth|table|cart|him|her|them)\b)", re.I,
)  # fmt: skip


def moves_on(action: str) -> bool:
    """The move takes the hero away from where they are, not just over to somebody there."""
    return bool(_MOVED_ON.search(_TO_SOMEONE.sub(" ", action)))


_QUOTED = re.compile(r"[\"“][^\"”]*[\"”]")
SCENES = 4  # how far back a shop still counts, while nobody has moved on


@dataclass(frozen=True)
class Shop:
    name: str  # "Barthen's Provisions", or "The smithy" when only the story says so
    kinds: frozenset[str]
    attended: bool  # somebody in the scene is selling: open whatever the hour


def _kinds(text: str, table: dict[str, str]) -> frozenset[str]:
    return frozenset(
        kind for kind, words in table.items() if re.search(rf"\b(?:{words})\b", text, re.I)
    )


def _of_place(place: str) -> frozenset[str]:
    return frozenset() if _SHUT.search(place) else _kinds(place, PLACES)


_WHOLESALE = re.compile(
    r"\b(?:market(?:place)?|bazaar|fair|trading (?:post|house|company|hall)|general store|emporium|exchange|cloth hall|"
    r"stalls?|booth|provisions|coster|warehouse|docks?|harbou?r|wharf|port|caravan\w*|traders?|merchants?)\b", re.I,
)  # fmt: skip


def trades_goods(place: str) -> bool:
    """A market or trading house by its name: somewhere with buyers for goods by the bale. A
    boutique sells a scarf, not a barrel of salt."""
    return bool(_WHOLESALE.search(place)) and not _SHUT.search(place)


def _name(kinds: frozenset[str]) -> str:
    return next(NAMES[kind] for kind in ("general", *NAMES) if kind in kinds)


def _you_do(text: str, at: int) -> bool:
    """Whether the "you" there does something: in "he thanks you and leaves" somebody else goes."""
    before = re.findall(r"[A-Za-z]+", text[max(0, at - 20) : at])
    word = before[-1].casefold() if before else ""
    return not (word.endswith("s") and word not in {"as", "unless", "thus", "besides", "always"})


def _scene(text: str, asked: str = "") -> Shop | None | bool:
    """What one scene says, after what the player asked for: the shop the party is in, False if
    they left one, None if neither."""
    told = _QUOTED.sub(" ", text)
    went_shopping = bool(_GO_SHOPPING.search(asked))
    wares = bool(_WARES.search(text) or _WARES.search(asked))
    at, kinds, attended = -1, frozenset(), False
    place = 0
    for sentence in re.split(r"(?<=[.!?;])\s+", told):
        if not _SHUT.search(sentence):
            if found := _ARRIVE.search(sentence):
                at, kinds = place + found.end(), kinds | _kinds(found["shop"], PLACES)
            elif went_shopping and (named := _kinds(sentence, PLACES)):
                at, kinds = place, kinds | named
            seller = _kinds(sentence, PEOPLE)
            if seller and (seller == {"inn"} or wares):
                at, kinds, attended = place, kinds | seller, True
        place += len(sentence) + 1
    left = max((found.end() for found in _LEAVE.finditer(told) if _you_do(told, found.start())),
               default=-1)  # fmt: skip
    if kinds and at > left:
        return Shop(_name(kinds), kinds, attended)
    return False if left >= 0 else None


def _scenes_here(session: Session, campaign_id: int) -> int:
    """How many of the last scenes were in the place the party is in now."""
    from dndllm26.game.places import place_key

    told = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated")
        .order_by(col(GameEvent.id).desc())
        .limit(SCENES + 1)
    ).all()
    places = [place_key(str(json.loads(one or "{}").get("location") or "")) for one in told]
    if not places:
        return SCENES  # nothing says otherwise
    return next((n for n, place in enumerate(places) if place != places[0]), len(places))


_BOUND_FOR = re.compile(
    rf"\b(?:to|into|at|in|through|around|across)\b[^.!?,;]{{0,40}}?\b(?P<shop>{_ANY_PLACE})\b", re.I
)


def _bound_for(action: str) -> frozenset[str]:
    """The kinds of trading place a move goes to: "to the notice board at the bazaar"."""
    return frozenset().union(*(_kinds(f["shop"], PLACES) for f in _BOUND_FOR.finditer(action)))


def _from_story(
    session: Session, campaign_id: int, *, wild: bool, place: str = ""
) -> Shop | None | bool:
    """The shop the last scenes put the party in: False when they've just left one."""
    turns = session.exec(
        select(Turn)
        .where(Turn.campaign_id == campaign_id, col(Turn.speaker).in_(["DM", "Player"]))
        .order_by(col(Turn.id).desc())
        .limit(2 * SCENES)
    ).all()
    here = _scenes_here(session, campaign_id)
    scenes = 0
    for index, turn in enumerate(turns):
        if turn.speaker == "DM":
            scenes += 1
            if scenes > max(1, here):  # that was somewhere else
                return None
        if turn.speaker == "Player":
            if moves_on(turn.content):
                # Over to the notice board at the bazaar, at the bazaar: they've gone nowhere. And
                # where they've come to somewhere else, its own name says whether anyone sells there.
                still = index > 1 or here == 1 or _bound_for(turn.content) & _of_place(place)
                return None if still else False
            continue
        before = turns[index + 1] if index + 1 < len(turns) else None
        asked = before.content if before is not None and before.speaker == "Player" else ""
        found = _scene(turn.content, asked)
        if found is False:
            return False if scenes == 1 else None  # since then the place has been told again
        if found and (found.attended or not wild):  # out in the wild it takes somebody with wares
            return found
    return None


@remembered
def shop_here(session: Session, campaign_id: int) -> Shop | None:
    """The shop, market, inn or trader the party is with right now, if any."""
    from dndllm26.game.progression import in_the_wild

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    place = state.current_location if state else ""
    wild = in_the_wild(session, campaign_id)
    told = _from_story(session, campaign_id, wild=wild, place=place)
    kinds = frozenset() if wild else _of_place(place)
    if told is False:
        return None
    if kinds:
        more = told.kinds if told else frozenset()
        return Shop(place, kinds | more, bool(told and told.attended))
    return told or None


# --- What each kind of shop has -------------------------------------------------------------------

_ARMS = {
    "arrows", "crossbow bolts", "firearm bullets", "sling bullets", "quiver", "crowbar", "chain", "iron spikes",
    "caltrops", "ball bearings", "grappling hook", "lock", "manacles", "smith's tools",
}  # fmt: skip
_REMEDIES = {
    "healer's kit", "poisoner's kit", "vial of acid", "alchemist's fire", "holy water", "basic poison",
    "herbalism kit", "alchemist's supplies", "vial", "perfume",
}  # fmt: skip
_AT_AN_INN = {"rations", "torch", "waterskin", "candle"}


def sells(shop: Shop, item: str, shelf: str) -> bool:
    """Whether this shop has goods like these. A market or general store has everything."""
    if shelf == "Services":
        return "inn" in shop.kinds
    if shelf == "Poisons":  # against the law, and under the counter (venoms.py)
        return "shady" in shop.kinds
    if "general" in shop.kinds:
        return True
    return (
        ("arms" in shop.kinds and (shelf in {"Weapons", "Armour"} or item in _ARMS))
        or ("stables" in shop.kinds and shelf == "Stables")
        or ("potions" in shop.kinds and (shelf == "Potions" or item in _REMEDIES))
        or ("magic" in shop.kinds and (shelf in {"Magic", "Potions"} or item == "diamond"))
        or ("inn" in shop.kinds and item in _AT_AN_INN)
    )


def buys(shop: Shop) -> bool:
    """An inn or a stable has no use for a hero's old armour; anyone else pays half."""
    return bool(shop.kinds - {"inn", "stables"})
