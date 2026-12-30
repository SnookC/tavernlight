"""Money on the hero's word: "Half the price now, and you get first pick when the silk is here", or
"Lend me five hundred until Friday". It goes on the books with a name and a day beside it. Nobody
hands out more than a hero of that level is good for, and when the day comes, so do they."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import GameEvent, NpcMemory, Turn
from dndllm26.game.coins import _coin, in_figures
from dndllm26.game.inventory import COIN_VALUES
from dndllm26.game.types import CampaignContext

GIVEN, SETTLED = "iou_given", "iou_settled"
LEAST = 20  # gp: below this nobody writes it down
USUAL, LONGEST = 14, 60  # days
GOLD = COIN_VALUES["gp"]

_A_LOAN = re.compile(
    r"\b(?:(?:lend|loan) (?:me|us)|borrow|(?:a|for a|small|short) loan|(?:to|you|him|her|them) (?:for )?a loan|on credit|with interest|"
    r"(?:pay|give|bring) (?:you |it |him |her |them |that |every\w+ )*(?:all )?back (?:in|by|with|when|next|on|tomorrow|soon|later)|"
    r"(?:i|we)(?:'ll| will| can| promise to) (?:pay|give) (?:you |it |him |her |them |that )+(?:all )?back|repay (?:you|him|her|them|it) (?:in|by|with|when|next)|"
    r"(?:i|we)(?:'ll| will) owe you|an? iou)\b|\blend (?:him|her|them)?\b(?=[^.!?]*\bme\b)", re.I,
)  # fmt: skip
_NOW = re.compile(
    r"\b(?:now|up ?front|in advance|today|right away|beforehand|on account|before (?:it|they|the|my)|"
    r"a deposit|down payment|pre-?pa(?:y|id|yment))\b", re.I,
)  # fmt: skip
_LATER = re.compile(
    r"\b(?:when|once|as soon as|until|before) (?:it|they|the \w+|my \w+|i|we)\b|\bin (?:\w+ ){0,2}?(?:days?|weeks?|months?)\b|"
    r"\bfirst pick\b|\b(?:will|'ll) (?:be|have|get|bring|deliver)\b|\b(?:next|in a) (?:week|month)\b|\bdeposit\b|"
    r"\bpre-?order\b|\bcoming in\b|\bon its way\b|\btomorrow\b", re.I,
)  # fmt: skip
_MONEY = re.compile(
    r"\b(?:half|third|quarter|pay|pays|paid|price|money|gold|gp|coins?|deposit|payment|sum|\d[\d,]*)\b",
    re.I,
)
_LENT = re.compile(
    r"\b(?:as a loan|lends? you|loan of|i(?:'ll| will) lend|expects? it back)\b", re.I
)
_GOODS = re.compile(
    r"\b(silk|salt|rope|candles?|spices?|wine|wool|grain|ore|silver|timber|cloth|fish|beer|ale|books?|pies?|honey|furs?|"
    r"cheese|iron|glass|leather|canvas|potions?|weapons?|horses?|cattle|oil|dye|tea|cargo|load|shipment|harvest)\b", re.I,
)  # fmt: skip
_WHEN = re.compile(
    r"\b(?:in|within|for|after) (?:a |an |about |the next )?(?P<n>\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"twelve|fourteen|fifteen|twenty|thirty)? ?(?P<unit>days?|weeks?|months?)\b", re.I,
)  # fmt: skip
_COUNT = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
          "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fourteen": 14, "fifteen": 15, "twenty": 20,
          "thirty": 30}  # fmt: skip
_SOMEBODY = re.compile(
    r"\b(?:the|an?) (?P<who>(?:next |other |old |young |plump |tall |thin |rich |kind |stern |local )?(?:\w+ )?(?:merchant|buyer|"
    r"trader|moneylender|lender|banker|innkeeper|noble(?:man|woman)?|captain|shopkeeper|farmer|priest|dealer))\b", re.I,
)  # fmt: skip
_GIVES_BACK = re.compile(
    r"\b(?:pay\w*|give|hand|bring|return|settle|count)\b[^.!?]{0,60}\b(?:back|owe|owed|debt|loan|deposit|advance|what i borrowed|we're even|"
    r"you paid me|you lent)\b|\brepay\w*\b|\b(?:here(?:'s| is| are)) (?:the|your) (?:money|gold|\d)|\bmy debt\b", re.I,
)  # fmt: skip
# "Give me some gold, please": for nothing at all.
_BEGS = re.compile(
    r"\b(?:give|gives|hand|spare|donate|gift|slip|throw|grant)\b[^.!?]{0,30}\b(?:me|us)\b[^.!?]{0,40}\b(?:gold|gp|coins?|money|\d{2,})\b|"
    r"\bdonat(?:e|ion)\b[^.!?]{0,40}\b(?:to me|my)\b|\bas a (?:gift|present)\b", re.I,
)  # fmt: skip
_FOR_SOMETHING = re.compile(
    r"\b(?:back|sell|sold|buy|for (?:the|my|this|that|it|these|those)|reward|promised|owe|job|work|wages?|bet|wager|won|win|"
    r"share|half|or else|or i|kill|rob|ransom|price|deal|trade|exchange|return for|refund|change)\b", re.I,
)  # fmt: skip


def credit(level: int) -> int:
    """How much a hero is good for, on their word alone: a quarter of what they're trusted with."""
    from dndllm26.game.ventures import cap_for

    return max(LEAST, cap_for(max(1, level)) // 4)


def _events(session: Session, campaign_id: int, kind: str) -> list[dict[str, Any]]:
    rows = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind)
        .order_by(col(GameEvent.id))
    ).all()
    return [{**json.loads(row.payload_json), "id": row.id} for row in rows]


def on_the_books(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """Everybody who has the hero's word and not yet their money."""
    done = {one["iou"] for one in _events(session, campaign_id, SETTLED)}
    return [one for one in _events(session, campaign_id, GIVEN) if one["id"] not in done]


def owed_on_word(session: Session, campaign_id: int) -> int:
    return sum(int(one["back"]) for one in on_the_books(session, campaign_id))


def room_for_more(session: Session, campaign_id: int, level: int) -> int:
    return max(0, credit(level) - owed_on_word(session, campaign_id))


def _flat(said: str) -> str:
    """Straight quotes, and no full stop after "Mr."."""
    return re.sub(r"\b(Mrs?|Ms|Dr|St)\.", r"\1", said.replace("’", "'"))


def asks_ahead(said: str) -> str:
    """ "loan" or "goods" when the player wants money now for something later; else empty."""
    said = _flat(said)
    if _A_LOAN.search(said) and _MONEY.search(in_figures(said)):
        return "loan"
    if _GIVES_BACK.search(said):
        return ""
    for one in _sentences(said):
        if _NOW.search(one) and _MONEY.search(in_figures(one)) and _LATER.search(said):
            return "goods"
    return ""


def begs(said: str) -> bool:
    said = in_figures(_flat(said))
    return any(_BEGS.search(one) and not _FOR_SOMETHING.search(said) for one in _sentences(said))


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?;])[\"”]?\s+", text)


def _due(text: str) -> int:
    found = _WHEN.search(text)
    if not found:
        return 1 if re.search(r"\btomorrow\b", text, re.I) else USUAL
    n = (found["n"] or "1").casefold()
    count = int(n) if n.isdigit() else _COUNT[n]
    unit = found["unit"].casefold().rstrip("s")
    return max(1, min(LONGEST, count * {"day": 1, "week": 7, "month": 30}[unit]))


def _who(session: Session, campaign_id: int, said: str, told: str) -> str:
    """Whose money it is: somebody the hero knows by name, or "the plump merchant"."""
    names = session.exec(select(NpcMemory.name).where(NpcMemory.campaign_id == campaign_id)).all()
    for text in (said, told):
        for name in names:
            parts = [part for part in re.findall(r"[A-Z][\w'’-]{3,}", name)]
            if any(re.search(rf"\b{re.escape(part)}\b", text) for part in parts):
                return str(name)
    quiet = re.sub(r"[\"“][^\"“”]*[\"”]", " ", told)
    if found := _SOMEBODY.search(quiet) or _SOMEBODY.search(said):
        return f"the {re.sub(r'^(?:next|other) ', '', found['who'].casefold())}"
    return "the lender"


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _say(session: Session, campaign_id: int, line: str) -> str:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    return line


def _worth(items: Sequence[str]) -> int:
    """The coins among some things, in gold."""
    coins = [coin for item in items if (coin := _coin(item)) and coin[1]]
    return sum(int(coin[1] or 0) * COIN_VALUES[coin[0]] for coin in coins) // GOLD


def on_credit(
    session: Session, campaign_id: int, level: int, gained: Sequence[str], lost: Sequence[str],
    said: str, told: str,
) -> list[str]:  # fmt: skip
    """The story counts out money for nothing yet: a loan, or a price paid before there are goods.
    Then somebody is owed. And whoever gives for nothing gives no more than for news. Returns what
    the hero gets. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time
    from dndllm26.game.jobs import open_jobs

    gold = _worth(gained)
    if gold < LEAST or any(_coin(item) is None for item in lost):
        return list(gained)
    others = [item for item in gained if _coin(item) is None]
    kind = asks_ahead(said) or ("loan" if _LENT.search(told) else "")
    if not kind:
        return _for_nothing(session, campaign_id, level, gained, others, gold, said)
    who = _who(session, campaign_id, said, told)
    if any(
        who.casefold() in {str(job["who"]).casefold()} for job in open_jobs(session, campaign_id)
    ):
        return list(gained)  # a job with half the pay up front has its own rules
    if any(one["who"] == who for one in on_the_books(session, campaign_id)):
        _say(session, campaign_id, f"{_cap(who)} wants to see the first money back before there's more. No coin changes hands.")  # fmt: skip
        return others
    given = min(gold, room_for_more(session, campaign_id, level))
    if given < LEAST:
        _say(session, campaign_id,
             f"You owe {owed_on_word(session, campaign_id):,} gp on your word already, and people talk. "
             "Nobody puts more in your hands until that's settled.")  # fmt: skip
        return others
    day = current_time(session, campaign_id)[0]
    due = day + _due(f"{said} {told}")
    back = given * 11 // 10 if kind == "loan" else given
    goods = _GOODS.search(said) or _GOODS.search(told)
    what = goods[1].casefold() if kind == "goods" and goods else ""
    add_event(session, campaign_id, GIVEN,
              {"who": who, "gold": given, "back": back, "what": what, "kind": kind, "due": due})  # fmt: skip
    line = (
        ""
        if given == gold
        else f"{given:,} gp is as much as anybody puts in your hands on your word. "
    )
    line += f"On the books: you owe {who} {back:,} gp" + (
        f", a tenth of it interest, by day {due}." if kind == "loan"
        else f" or the {what or 'goods'}, by day {due}."
    )  # fmt: skip
    _say(session, campaign_id, line)
    return [*others, f"{given} gp"]


def _for_nothing(
    session: Session, campaign_id: int, level: int, gained: Sequence[str], others: list[str],
    gold: int, said: str,
) -> list[str]:  # fmt: skip
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.talk_money import PAID_FOR_TALK, _day, left_today

    if not begs(said):
        return list(gained)
    most = left_today(session, campaign_id, level)
    if gold <= most:
        add_event(session, campaign_id, PAID_FOR_TALK, {"day": _day(session, campaign_id), "gp": gold})  # fmt: skip
        return list(gained)
    if most < 1:
        _say(session, campaign_id, "Nobody gives anything more away today.")
        return others
    add_event(session, campaign_id, PAID_FOR_TALK, {"day": _day(session, campaign_id), "gp": most})
    _say(session, campaign_id, f"You count the coins: {most:,} gp. That's as much as anybody gives away.")  # fmt: skip
    return [*others, f"{most} gp"]


def _settle(session: Session, campaign_id: int, one: Mapping[str, Any], gold: int, *,
            day: int = 0, late: bool = False) -> int:  # fmt: skip
    """So much of it is paid. What's left is written down anew. Returns what's left. No commit."""
    from dndllm26.game.campaigns import add_event

    left = max(0, int(one["back"]) - gold)
    add_event(
        session, campaign_id, SETTLED, {"iou": one["id"], "gold": min(gold, int(one["back"]))}
    )
    if left:
        left = left * 11 // 10 if late else left
        kept = {key: value for key, value in one.items() if key != "id"}
        due = day + 7 if late else int(one["due"])
        add_event(session, campaign_id, GIVEN, {**kept, "back": left, "due": due, "late": late or bool(one.get("late"))})  # fmt: skip
    return left


def paid_in_a_move(
    session: Session, campaign_id: int, lost: Sequence[str], said: str, told: str
) -> list[str]:
    """ "Here's your five thousand back, Mr. Saffron", or his silk. No commit."""
    open_ = on_the_books(session, campaign_id)
    if not open_ or not lost:
        return []
    news = []
    gold = _worth(lost)
    things = " ".join(item for item in lost if _coin(item) is None).casefold()
    text = f"{said} {told}"
    for one in open_:
        names = [
            part
            for part in re.findall(r"[\w'’-]+", one["who"].removeprefix("the "))
            if len(part) > 3
        ]
        if not any(re.search(rf"\b{re.escape(part)}\b", text, re.I) for part in names):
            continue
        if one["what"] and re.search(rf"\b{re.escape(one['what'].rstrip('s'))}", things):
            _settle(session, campaign_id, one, int(one["back"]))
            news.append(f"{_cap(one['who'])} has the {one['what']}. You're even.")
        elif gold and _GIVES_BACK.search(_flat(said)):
            part = min(gold, int(one["back"]))
            left = _settle(session, campaign_id, one, part)
            gold -= part
            news.append(
                f"You still owe {one['who']} {left:,} gp."
                if left
                else f"You're even with {one['who']}."
            )
    for line in news:
        _say(session, campaign_id, line)
    return news


def goods_come_in(session: Session, campaign_id: int, title: str, gold: int) -> tuple[int, str]:
    """The silk is here and sold: whoever paid for some of it up front takes theirs first. Returns
    the gold that's left for the hero, and the line about it. No commit."""
    takes = []
    for one in on_the_books(session, campaign_id):
        what = str(one["what"]).rstrip("s")
        if not what or not gold or not re.search(rf"\b{re.escape(what)}", title, re.I):
            continue
        part = min(gold, int(one["back"]))
        left = _settle(session, campaign_id, one, part)
        gold -= part
        takes.append(f"{one['who']} takes {part:,} gp worth of it, paid for long ago"
                     + (f", and is owed {left:,} gp still" if left else ""))  # fmt: skip
    return gold, f" {_cap('; '.join(takes))}." if takes else ""


def come_for_it(session: Session, campaign_id: int, day: int) -> list[str]:
    """A new day: whoever is owed today comes and takes it. What's missing grows by a tenth. No commit."""
    from dndllm26.game.holdings import _hero, pay
    from dndllm26.game.market import purse_copper

    hero = _hero(session, campaign_id)
    news = []
    for one in on_the_books(session, campaign_id) if hero else []:
        if int(one["due"]) > day:
            continue
        taken = min(int(one["back"]), purse_copper(hero) // 100)
        pay(hero, taken)
        session.add(hero)
        left = _settle(session, campaign_id, one, taken, day=day, late=True)
        wants = f"for the {one['what']} you promised. There is none, so it's the money" if one["what"] else "for the money"  # fmt: skip
        line = f"{_cap(one['who'])} comes {wants}: {taken:,} gp."
        if left:
            line += f" You still owe {left:,} gp, with interest, by day {day + 7}, and it's no secret any more."
            if not one.get("late"):
                _cooler(session, campaign_id, one["who"])
        else:
            line += " You're even."
        news.append(_say(session, campaign_id, line))
    return news


_COLDER = {"loyal": "friendly", "friendly": "neutral", "neutral": "wary", "wary": "hostile"}


def _cooler(session: Session, campaign_id: int, who: str) -> None:
    person = session.exec(
        select(NpcMemory).where(NpcMemory.campaign_id == campaign_id, NpcMemory.name == who)
    ).first()
    if person is not None and person.attitude in _COLDER:
        person.attitude = _COLDER[person.attitude]
        session.add(person)


def debts_view(session: Session, campaign_id: int, purse: int) -> list[dict[str, Any]]:
    """For the Journal: who is owed, how much and by when, the moneylenders included."""
    from dndllm26.game.proposals import _debts

    lenders = [
        {"id": one["id"], "who": "the Pell sisters", "back": int(one["back"]), "what": "",
         "due": one["due"], "late": bool(one.get("late"))}
        for one in _debts(session, campaign_id)
    ]  # fmt: skip
    ours = [
        {"id": one["id"], "who": one["who"], "back": int(one["back"]), "what": one["what"],
         "due": one["due"], "late": bool(one.get("late"))}
        for one in on_the_books(session, campaign_id)
    ]  # fmt: skip
    return [{**one, "can": purse >= one["back"]} for one in sorted([*lenders, *ours], key=lambda one: one["due"])]  # fmt: skip


def pay_back(session: Session, campaign_id: int, iou: int) -> str:
    """Pay somebody before they come for it."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.holdings import _ready, pay
    from dndllm26.game.proposals import REPAID, _debts

    hero = _ready(session, campaign_id)
    for one in on_the_books(session, campaign_id):
        if one["id"] == iou:
            pay(hero, int(one["back"]))
            _settle(session, campaign_id, one, int(one["back"]))
            line = f"{hero.name} pays {one['who']} {int(one['back']):,} gp. You're even."
            break
    else:
        debt = next((one for one in _debts(session, campaign_id) if one["id"] == iou), None)
        if debt is None:
            raise NotFoundError("Nobody is owed that.")
        pay(hero, int(debt["back"]))
        add_event(session, campaign_id, REPAID, {"loan": iou, "gold": int(debt["back"])})
        line = (
            f"{hero.name} pays the Pell sisters {int(debt['back']):,} gp. They look sad about it."
        )
    session.add(hero)
    _say(session, campaign_id, line)
    session.commit()
    return line


# Whoever is owed for too long sells the debt to somebody who does this for a living.
COLLECTORS = (
    (
        "Wenna Stitch",
        "who is polite, carries a folding chair, and sits down outside your door until it's settled",
    ),
    ("Brother Tally", "a monk who forgives everything except arithmetic"),
    ("Big Odrin", "who hates this work, says so, apologises, and does it"),
    ("the Marl twins", "who finish each other's threats and argue about the grammar"),
    ("Old Perpetua", "who has never raised her voice, and has never had to come twice"),
)


def for_the_gm(session: Session, campaign_id: int) -> str:
    """Who is owed, for the storyteller."""
    lines = []
    for one in on_the_books(session, campaign_id)[:3]:
        if one.get("late"):
            name, how = COLLECTORS[len(str(one["who"])) % len(COLLECTORS)]
            lines.append(
                f"The hero is late with {int(one['back']):,} gp for {one['who']}, who has sent {name}, {how}. They turn "
                "up in town where it's least convenient, and want a payment, or a promise with a day in it."
            )
            continue
        lines.append(
            f"The hero owes {one['who']} {int(one['back']):,} gp"
            + (f", paid up front for {one['what']}" if one["what"] else "") + f", by day {one['due']}."
        )  # fmt: skip
    return " ".join(lines)


def credit_line(action: str, context: CampaignContext) -> str:
    """For the GM, before anybody opens a purse on a promise."""
    if begs(action):
        return f"Nobody gives away more than {context.world.talk_worth} gp for nothing, however well it's asked."  # fmt: skip
    if not asks_ahead(action):
        return ""
    room = context.world.credit
    if room < LEAST:
        return (
            "The hero owes people money already, and it's known: nobody lends them any more or pays them "
            "up front until that is settled. Whoever is asked says so, and says no."
        )
    return (
        f"On the hero's word alone nobody here parts with more than {room:,} gp. Whoever does names the exact sum, "
        "says by what day they want the goods or the money, and has it written down. A stranger may well say no."
    )


__all__ = [
    "ConflictError",
    "come_for_it",
    "credit_line",
    "debts_view",
    "goods_come_in",
    "on_credit",
    "pay_back",
]
