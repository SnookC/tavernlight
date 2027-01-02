"""Money matters said in the story: "I put 200 gold into Yasmira Dove's caravan", "I buy the inn",
"I'll take Greta Moss's job". What the Journal's panels can do is done, by their rules, before the
GM tells of it; otherwise the coins were gone and nobody had written down what for."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import AppError, ConflictError, ValidationError
from dndllm26.db.models import Turn
from dndllm26.game.paying import _sums

_PUTS_IN = re.compile(
    r"\b(?:put|putting|invest\w*|stake|staking|back|backing|give|hand|chip in|join in|go in)\b",
    re.I,
)
_BUYS = re.compile(r"\b(?:buy|buying|purchase|take over)\b", re.I)
_TAKES = re.compile(
    r"\b(?:take|accept|sign up for|i'm in|i am in|agree to|count me in|i'll do)\b", re.I
)
_WORK = re.compile(r"\b(?:job|work|offer|it|task|commission|contract)\b", re.I)
_YES = re.compile(
    r"\b(?:deal|i accept|i'll do it|i will do it|i'll take it|i'm in|count me in|you have a deal|i agree|"
    r"i'll be there|i'm your (?:man|woman|halfling|hero)|it's a deal|"
    r"(?:take|accept) (?:the|this|that|your|his|her) (?:job|work|offer|task|commission|contract))\b", re.I,
)  # fmt: skip
_PLAIN_YES = re.compile(
    r"^\W*(?:oh |well )?(?:yes|yeah|yep|aye|sure|okay|ok|gladly|of course|happily)\b", re.I
)
_UNSURE = re.compile(
    r"\b(?:if|might|maybe|could|would|should|think(?:ing)? about|don't|not|won't|never|later|tomorrow|ask|"
    r"(?:talk|speak|wonder|hear|discuss|chat|tell|joke|know)\w*(?: [\w' ]{1,40})? about|how|whether)\b", re.I,
)  # fmt: skip
_TITLES = {"old", "captain", "professor", "brother", "sister", "mother", "father", "dame", "lady", "lord",
           "master", "the", "a", "an", "of", "for", "and", "in", "with", "new", "third", "shares", "other"}  # fmt: skip


def _named(said: str, who: str, title: str) -> bool:
    """Whether somebody or their business is meant: by a name of theirs, or by most of its title."""
    words = set(re.findall(r"[a-z]{3,}", said.casefold().replace("'s", "")))
    from dndllm26.game.jobs import is_called

    names = {one for one in re.findall(r"[a-z]{3,}", who.casefold()) if one not in _TITLES}
    if names & words and is_called(who, said):
        return True
    if ":" in title:  # "Wanted: Red Annis"
        whom = set(re.findall(r"[a-z]{3,}", title.casefold().rpartition(":")[2]))
        if whom and whom <= words:
            return True
    about = {one for one in re.findall(r"[a-z]{4,}", title.casefold()) if one not in _TITLES}
    return bool(about) and len(about & words) * 2 >= len(about) + 1


# "I buy the stall, and I put 600 gold into the candles. Then I take the job.": three deals.
_NEXT_DEAL = re.compile(
    r"(?<=[.!?])\s+|,? (?:and|then|and then) (?=(?:then )?(?:i(?:'ll|'d| )|ask|talk|tell|wonder|hear|listen|"
    r"(?:the )?[\w']+(?: [\w']+)? (?:loads?|fills?|carries|takes|ships|sails)|(?:load|fill|put|send|ship)(?= ))\b)|; ?",
    re.I,
)


# "I put thirty thousand in The Flying Barrel, if I may sit in it once": good manners are no condition.
_BY_YOUR_LEAVE = re.compile(
    r",? (?:if (?:i (?:may|might|can)|you(?: don't mind|'ll let me|'d let me| allow| please| like)|that's (?:all right|ok(?:ay)?|fine)|"
    r"it's (?:all right|no trouble))\b[^.!?;,]*)", re.I,
)  # fmt: skip


def peace_at_the_door(session: Session, campaign_id: int, action: str) -> str:
    """The price of peace, counted out where the one who hates the hero lives. It has to be asked there, and not
    "as if in town" like every other deal. Returns the line for the GM, or "". No commit."""
    from dndllm26.game.nemesis import peace_in_words
    from dndllm26.game.no_thanks import holds_back, turns_down

    said = action.replace("’", "'")
    if holds_back(said) or turns_down(said):
        return ""
    line, gold = peace_in_words(session, campaign_id, said, _last_scene(session, campaign_id))
    if line and gold:
        _paid(session, campaign_id, gold)
    return line


def close_in_words(session: Session, campaign_id: int, action: str) -> str:
    """Do what the move says, when it's a thing the panels do. Returns what the GM should know of
    it, or "". No commit of its own."""
    # What is said is a sentence of its own: 'I leave him until tomorrow: "Tam, load my barges!"'
    said = re.sub(r"[:,]?\s+[\"“](?=\S)", ". ", action.replace("’", "'"))
    said = _BY_YOUR_LEAVE.sub("", re.sub(r"[\"“”]", " ", said))
    lines: list[str] = []
    spent: list[int] = []
    refused: list[tuple[int, str]] = []
    from dndllm26.game.no_thanks import holds_back, turns_down

    if holds_back(said):
        return ""
    if not turns_down(said):
        from dndllm26.game.ships.handshake import buy_in_words

        line, gold = buy_in_words(session, campaign_id, said)
        if line and not gold:
            return line
        if line:
            lines.append(line)
            spent.append(gold)
            session.flush()
        from dndllm26.game.ships.voyage import sell_in_words

        if line := peace_at_the_door(session, campaign_id, action):
            return line

        line, gold = "", 0
        if not lines:  # what came with her a moment ago isn't sold by the same handshake
            line, gold = sell_in_words(
                session, campaign_id, said, _last_scene(session, campaign_id)
            )
        if line:
            lines.append(line)
            _paid_in(session, campaign_id, gold)
            session.flush()
    for clause in _NEXT_DEAL.split(said):
        if not clause or clause.rstrip().endswith("?") or _UNSURE.search(clause):
            continue
        if turns_down(clause):
            continue
        try:
            line = (
                _venture(session, campaign_id, clause, spent, said, refused)
                or _business(session, campaign_id, clause, spent, said)
                # "I'll buy the harbour. Deal!": that hand has been shaken, and isn't held out again for work.
                or _job(session, campaign_id, "" if lines else clause, clause)
            )
        except AppError:
            continue  # too much, too late, too many: the GM talks it over
        if line:
            lines.append(line)
            session.flush()
    if not lines:
        try:
            lines = [one] if (one := _job(session, campaign_id, "", said)) else []
        except AppError:
            pass
    if spent:
        _paid(session, campaign_id, *spent)
    turned_away = _turned_away(session, campaign_id, refused)
    if not lines:
        return turned_away
    several = len(lines) > 1
    return (
        f"The move closes {'these deals' if several else 'a deal'}, and the game has written "
        f"{'them' if several else 'it'} down: {' '.join(lines)} Tell of {'each' if several else 'it'} in "
        "passing, with the same names and sums, and let whoever it was made with say one true and useful "
        "thing about it. It was done before this scene begins: the money's been counted and the paper's signed, so nobody asks to see it, "
        "haggles, or wants to think it over. Start no quest for it."
    ) + (f" {turned_away}" if turned_away else "")


def _turned_away(session: Session, campaign_id: int, refused: Sequence[tuple[int, str]]) -> str:
    """Money for a venture that can't be taken: the player is told why, the GM lets whoever it was for
    say so, and no coin moves in the scene that follows, one way or the other."""
    if not refused:
        return ""
    why = " ".join(dict.fromkeys(reason for _gold, reason in refused))
    session.add(Turn(campaign_id=campaign_id, speaker="System",
                     content=f"{why} No gold has changed hands."))  # fmt: skip
    _paid(session, campaign_id, *(gold for gold, _reason in refused))
    return (
        f"The hero offers money that can't be taken today: {why} Whoever it was meant for says so kindly, "
        "leaves the coins with the hero, and says when to come back. No coin changes hands, and nothing is "
        "agreed."
    )


def _venture(
    session: Session, campaign_id: int, said: str, spent: list[int], move: str = "",
    refused: list[tuple[int, str]] | None = None,
) -> str:  # fmt: skip
    from dndllm26.game.ventures import stake, ventures_view

    sums = _sums(said)
    if not sums:
        return ""
    view = ventures_view(session, campaign_id)
    if _LOADS.search(said) and (
        boats := _boats(said, view["cargo"]) or _boats(move, view["cargo"])
    ):
        gold = max(sums) // 100
        line = stake(session, campaign_id, boats["key"], gold, in_a_move=True)
        spent.append(gold)
        return line
    if not _PUTS_IN.search(said):
        return ""
    offers = view["offers"]
    chosen = [one for one in offers if _named(said, one["who"], one["title"])]
    if not chosen and re.search(r"\bin(?:to)? (?:it|that|this|your|his|her|their)\b", said, re.I):
        # "I find Yasmira Dove. Is the caravan still looking for money? I put 400 gold in it."
        chosen = [one for one in offers if _named(move, one["who"], one["title"])]
        chosen = chosen if len(chosen) == 1 else []
    for one in chosen:
        gold = max(sums) // 100
        try:
            line = stake(session, campaign_id, one["key"], gold, in_a_move=True)
        except (ConflictError, ValidationError) as no:
            if refused is None or "doesn't have" in str(no):
                raise  # an empty purse has a line of its own (paying.short_of_money)
            refused.append((gold, str(no)))
            return ""
        spent.append(gold)
        return line
    return ""


_LOADS = re.compile(
    r"\b(?:load\w*|fill\w*|ship|send|sail|put|buy|carry|cargo|invest\w*|spend|sell)\b|^\W*here(?:'s| is| are)\b",
    re.I,
)
_BOATS = {
    "cargo:barges": r"barges?", "cargo:ship": r"(?:my|our) (?:own )?ship|good intention",
    "cargo:fleet": r"(?:my|our) (?:own )?(?:fleet|ships)|amber fleet",
}  # fmt: skip


def _boats(said: str, cargo: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """ "I load my barges with salt for 1,500 gold": which of the hero's own boats is meant."""
    return next(
        (one for one in cargo if re.search(rf"\b(?:{_BOATS[one['key']]})\b", said, re.I)), None
    )


def _business(
    session: Session, campaign_id: int, said: str, spent: list[int], move: str = ""
) -> str:
    from dndllm26.game.holdings import buy, holdings_view

    if not _BUYS.search(said):
        return ""
    offers = holdings_view(session, campaign_id)["for_sale"]
    meant = [one for one in offers if _named(said, one["who"], one["title"])]
    if not meant and re.search(r"\b(?:it|them|her|this|that|these)\b", said, re.I):
        # 'I go to Tam Weir. "I'll buy them for 3,200!"'
        meant = [one for one in offers if _named(move, one["who"], one["title"])]
        meant = meant if len(meant) == 1 else []
    if not meant:
        return ""
    one, sums = meant[0], _sums(said)
    if sums and one["price"] * 100 not in sums:
        return ""  # another price than was asked: that takes talking
    line = buy(session, campaign_id, one["key"], in_a_move=True)
    spent.append(one["price"])
    return line


def _which_job(offers: Sequence[Mapping[str, Any]], move: str) -> str:
    """The job somebody says they'll take: by whose it is or what it's about, in that sentence or
    else anywhere in the move. "" when it could be more than one."""
    for sentence in re.split(r"(?<=[.!?])\s+", re.sub(r"[\"“”]", " ", move.replace("’", "'"))):
        if sentence.rstrip().endswith("?") or _UNSURE.search(sentence):
            continue
        if not (_TAKES.search(sentence) and _WORK.search(sentence)):
            continue
        for words in (sentence, move):
            found = [one for one in offers if _named(words, one["who"], one["title"])]
            if len(found) == 1:
                return str(found[0]["key"])
    return ""


_PROMISES = re.compile(
    r"\b(?:i'll|i will|we'll|we will|let me|i(?:'m| am) going to|i can|we can|leave (?:it|that|this) to (?:me|us)) "
    r"(?:go (?:and )?|try to |gladly |happily )?(?:get|fetch|find|bring|save|rescue|stop|catch|kill|hunt|chase|clear|look (?:for|into)|"
    r"see to|take care of|deal with|handle|help|guard|watch|carry|deliver|fix|mend|win|sort out|track|search|return)\b", re.I,
)  # fmt: skip
_SETS_OUT = re.compile(
    r"\b(?:go|going|head|heading|set out|set off|walk|ride|climb|follow|travel|hurry|run|make (?:my|our) way)\b",
    re.I,
)
_A_NAME = re.compile(r"(?<![.!?] )(?<!^)\b[A-Z][a-z]+(?: [A-Z][a-z]+)+\b")


_TAKES_IT = re.compile(r"\b(?:take|grab|accept|pick up|shoulder|pocket|lift)\b", re.I)
_LEAD_ON = re.compile(
    r"\b(?:lead (?:the way|on)|show me (?:the way|where it is)|let['’]?s (?:get|go) (?:to work|started|going|to it|do it))\b",
    re.I,
)
_ANY_PITCH = set("this that with have from they them there what when your into will would could been more only ever just like come came gold coin coins pays paid "
                 "money somebody nobody anybody everybody people before after under over very much since days night week house town hero door".split())  # fmt: skip


def _goes_for_it(offer: Mapping[str, Any], move: str) -> bool:
    """ "Sure, kid, I'll get your kite", or off to where the kite is: a yes, without the word. Only to
    somebody who has just put the work to the hero."""
    about = {
        one
        for one in re.findall(r"[a-z]{4,}", str(offer["title"]).casefold())
        if one not in _TITLES
    }
    pitch = {
        one
        for one in re.findall(r"[a-z]{4,}", str(offer.get("pitch", "")).casefold())
        if one not in _TITLES | _ANY_PITCH
    }
    places = [*_A_NAME.findall(str(offer.get("pitch", ""))), str(offer.get("spot", ""))]
    for sentence in re.split(r"(?<=[.!?])\s+", re.sub(r"[\"“”]", " ", move.replace("’", "'"))):
        if _UNSURE.search(sentence) or sentence.rstrip().endswith("?") or _sums(sentence):
            continue
        words = set(re.findall(r"[a-z]{4,}", sentence.casefold()))
        if _PROMISES.search(sentence) and (about | pitch) & words:
            return True
        if _TAKES_IT.search(sentence) and pitch & words or _LEAD_ON.search(sentence):
            return True  # the basket is in the hero's hands
        if _SETS_OUT.search(sentence) and any(
            place and re.sub(r"^(?:the|an?) ", "", place).casefold() in sentence.casefold()
            for place in places
        ):
            return True
    return False


def _job(session: Session, campaign_id: int, said: str, move: str) -> str:
    from dndllm26.game.jobs import earlier, is_called, jobs_view, open_offers, take_job

    offers = jobs_view(session, campaign_id)["offers"]
    late = earlier(session, campaign_id)
    # The same baker can have two jobs, on two boards: the title settles it.
    by_title = [one for one in (*offers, *late) if one["title"].casefold() in move.casefold()]
    if key := (_which_job(by_title, move) or _which_job(offers, move) or _which_job(late, move)):
        return str(take_job(session, campaign_id, key, in_a_move=True)["note"])
    plain = bool(_PLAIN_YES.search(said))
    yes = bool(_YES.search(said))
    # "Deal, I'll do it": to whoever made the offer in the last scene. A bare "yes" answers a question.
    told = _last_scene(session, campaign_id)
    wanted = [one for one in offers if is_called(one["who"], told)]
    if len(wanted) != 1:
        return ""
    spots = {one["key"]: one.get("spot", "") for one in open_offers(session, campaign_id)}
    if not _goes_for_it({**wanted[0], "spot": spots.get(wanted[0]["key"], "")}, move) and not (
        yes or (plain and "?" in told[-240:])
    ):
        return ""
    return str(take_job(session, campaign_id, wanted[0]["key"], in_a_move=True)["note"])


def _last_scene(session: Session, campaign_id: int) -> str:
    return (
        session.exec(
            select(Turn.content)
            .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
            .order_by(col(Turn.id).desc())
        ).first()
        or ""
    )


def _open_to_money(session: Session, campaign_id: int) -> list[Mapping[str, Any]]:
    from dndllm26.game.ventures import ventures_view

    view = ventures_view(session, campaign_id)
    return [*view["cargo"], *view["offers"]]


def into_ventures(
    session: Session, campaign_id: int, said: str, told: str, lost: list[str]
) -> list[str]:
    """Coins the story took for somebody's venture, in words the game didn't catch, are a stake in it
    and not simply gone. Returns what is still lost. No commit."""
    from dndllm26.game.coins import _coin
    from dndllm26.game.ventures import stake

    from dndllm26.game.no_thanks import holds_back

    if holds_back(said):
        return [item for item in lost if _coin(item) is None]
    open_ = _open_to_money(session, campaign_id)
    by_name = any(one["title"].casefold().removeprefix("the ") in said.casefold() for one in open_)
    if not by_name and not re.search(
        r"\b(?:venture|plan|share|invest\w*|stake|scheme|voyage|caravan|cargo|profits?|"
        r"partners?|back(?:ing)? you)\b", said, re.I):  # fmt: skip
        return lost
    kept = []
    for item in lost:
        coin = _coin(item)
        gold = (coin[1] or 0) if coin and coin[0] == "gp" else 0
        one = next(
            (each for each in _open_to_money(session, campaign_id)
             if _named(f"{said} {told}", each["who"], each["title"])), None,
        ) if gold >= 10 else None  # fmt: skip
        if one is None:
            kept.append(item)
            continue
        try:
            stake(session, campaign_id, one["key"], gold, in_a_move=True)
        except AppError:
            kept.append(item)
    return kept


def _paid(session: Session, campaign_id: int, *gold: int) -> None:
    """So the scene that tells of the coins doesn't take them a second time, one by one or in all."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.offers import SETTLED

    sums = [one * 100 for one in dict.fromkeys((*gold, sum(gold)))]
    add_event(session, campaign_id, SETTLED, {
        "goods": [], "sums": [], "spent": sums, "told": False, "in_words": False,
    })  # fmt: skip


def _paid_in(session: Session, campaign_id: int, gold: int) -> None:
    """The same for coins that came in."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.offers import SETTLED

    add_event(session, campaign_id, SETTLED, {"goods": [], "sums": [gold * 100], "told": False, "in_words": True})  # fmt: skip


def money_out_line(action: str, ventures: Sequence[tuple[str, str, int, int]]) -> str:
    """For the GM, when the hero asks how their money is doing: what is out, and until when. Nobody
    knows how a venture ends before it does, so no profit is told of."""
    meant = [one for one in ventures if _named(action.replace("’", "'"), one[0], one[1])]
    if not meant:
        return ""
    out = "; ".join(
        f"{title}, with {who}: {gold:,} gp put in, nothing paid out yet, and back around day {due}"
        for who, title, gold, due in meant
    )
    return (
        f"The hero's money in this: {out}. Tell how the work is going, but no profit, no loss and no sum "
        "besides: nobody knows yet, and no coin comes back today."
    )
