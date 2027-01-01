"""Letters from the rich. Whoever is passed on the list of fortunes has something to say about it: a
partnership, a loan, a threat with good manners. Each letter waits until the hero answers it."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Character, GameEvent, Turn
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.holdings import BY_KEY as HOLDING
from dndllm26.game.holdings import _events, _hero, pay, take_over

ANSWERED, LOAN, REPAID, TENTH = "letter_answered", "loan_taken", "loan_repaid", "tenth_sold"
UNDERCUT_DC = 15
# What's in Dobbin's box: up to this on the d20.
BOX = ((8, "a very old boot with a silver buckle", "5 sp"), (14, "", "potion of healing (2)"),
       (18, "", "gold bar"), (20, "", "stone of good luck"))  # fmt: skip


@dataclass(frozen=True)
class Errand:
    title: str
    pitch: str
    spot: str
    done: str
    twist: str
    pay: int
    foes: str = ""


@dataclass(frozen=True)
class Answer:
    key: str
    label: str
    what: str  # what it does, in plain words
    told: str  # and what the story says of it
    cost: int = 0
    gain: tuple[str, ...] = ()
    holding: str = ""
    friend: bool = False
    inspires: bool = False
    errand: Errand | None = None
    special: str = ""


@dataclass(frozen=True)
class Letter:
    name: str  # as on the list of the rich
    says: str
    answers: tuple[Answer, ...]


LETTERS = (
    Letter("Dobbin Marsh",
           "You've gone past me, and I'm that pleased! Come and see the cart before somebody "
           "sensible does. There's a box I've never opened. I like to wonder.", (
        Answer("box", "Buy the box he never opened", "Costs 25 gp. A d20 says what's in it.",
               "Dobbin looks away while you open it.", cost=25, friend=True, special="box"),
        Answer("tip", "Ask what he'd buy today", "Free. He tells you what will be dear next week.",
               "Dobbin lays a finger beside his nose.", friend=True, special="tip"),
    )),
    Letter("Mother Tansy",
           "You're too thin to be rich. Come and eat something. And don't buy the pie, dear. Buy "
           "the corner it's sold on.", (
        Answer("corner", "Buy her other corner",
               "Costs 250 gp for a business worth 500 gp. It brings in about 25 gp a week.",
               "She spits in her palm and shakes on it.", cost=250, holding="corner", friend=True),
        Answer("pie", "Eat the pie and take the advice",
               "Free. You leave with Heroic Inspiration and gravy on your collar.",
               "It's very good advice. It's a better pie.", friend=True, inspires=True),
    )),
    Letter("Captain Ilse Varn",
           "PARTNERS. You, me, a third boat. I've told everyone already, so it would be awkward if "
           "you said no.", (
        Answer("ferry", "Shake on it",
               "Costs 1,000 gp for a business worth 1,400 gp. It brings in about 70 gp a week.",
               "The whole quay hears that you've agreed.", cost=1_000, holding="ferry", friend=True),
        Answer("no", "Say no, and buy her a drink",
               "Costs 5 gp. She respects that, loudly, and gives you what's in her pocket.",
               "She laughs until the gulls leave.", cost=5, gain=("pearl of power",), friend=True),
    )),
    Letter("Corvin Ashlock",
           "How pleasant that you do so well. I have lowered my price for salt, by the way. All my "
           "prices. I can keep it up for a year. Can you?", (
        Answer("undercut", "Undercut him back",
               "A Persuasion check, DC 15, to bring his customers over. Win 1,500 gp or lose 1,000.",
               "For one week salt costs less than sand.", cost=1_000, special="undercut"),
        Answer("dinner", "Take him to dinner",
               "Costs 200 gp. He is easier to like with his mouth full, and he talks about prices.",
               "He has the oysters, and then he has yours.", cost=200, friend=True, special="tip"),
        Answer("cellar", "Find out what he's hiding", "A job: look into his warehouse, for 1,500 gp.",
               "Somebody who used to work for him would like a word.",
               errand=Errand("What Ashlock Keeps in the Salt",
                             "He counts his barrels himself, every night, and he counts one twice.",
                             "Ashlock's salt warehouse", "the barrel he counts twice has been opened",
                             "His partner is in it, alive, preserved by a spell and very angry.", 1_500)),
    )),
    Letter("the Pell sisters",
           "Dear friend. We notice that you owe us nothing. It must be lonely. We would be so happy "
           "to put that right.", (
        Answer("loan", "Borrow 10,000 gp",
               "You get 10,000 gp now. In 60 days they take back 12,000 gp from your purse.",
               "The younger one counts it out. The elder one watches your hands.", special="loan"),
        Answer("debts", "Buy the small debts of the poor, and burn them",
               "Costs 1,000 gp. You get Heroic Inspiration, and a town that takes its hat off.",
               "It makes a small, bright fire. People come out of their houses to look at it.",
               cost=1_000, inspires=True),
        Answer("no", "Write back: I owe nobody anything", "Free. They'll remember it.",
               "They have your letter framed.", special="cross"),
    )),
    Letter("Lord Emeric Thane",
           "I am told you have money. How brave of you to go about in those boots. I would not call "
           "at the better houses this season, if I were you.", (
        Answer("house", "Buy the house next to his",
               "Costs 20,000 gp for a business worth 26,000 gp. It brings in about 1,300 gp a week.",
               "You wave to him from the balcony. He closes his curtains.", cost=20_000,
               holding="house", special="cross"),
        Answer("title", "Buy a title of your own",
               "Costs 5,000 gp. You are a baron or baroness from now on, and people know it.",
               "It's a small barony, mostly mud, with a very fine seal.", cost=5_000,
               gain=("patent of nobility for Lesser Mudwick",)),
        Answer("boots", "Send him the boots", "Costs nothing but the boots. You get Heroic Inspiration.",
               "By noon the whole town is telling it.", inspires=True, special="cross"),
    )),
    Letter("Orsolya Quill",
           "Everything has a price. I'd like to know yours. If you won't tell me, I shall ask your "
           "friends.", (
        Answer("tenth", "Sell her a tenth of everything",
               "You get 25,000 gp now. From then on she has a tenth of your businesses' takings.",
               "She signs without reading it. She wrote it.", friend=True, special="tenth"),
        Answer("friend", "Find out which friend she asked",
               "A job: somebody near you is in her pay. She'd sooner you never knew. It pays 10,000 gp.",
               "There is a purse on your table that isn't yours.",
               errand=Errand("The Price of a Friend",
                             "Somebody close to you has been paid to talk, and is ashamed of it.",
                             "the Mint, after hours", "the one who was bought has told you everything",
                             "They took the money to pay for a doctor, and told her only lies.", 10_000)),
    )),
    Letter("Hadrak Goldvein",
           "WORDS WEIGH NOTHING. BRING GOLD. BRING A SCALE. I HAVE A BIGGER SCALE.", (
        Answer("scale", "Put 50,000 gp on his scale",
               "You need to have it with you, and you get it back. He gives something of weight.",
               "He looks at the needle for a long time. Then he takes off his belt.",
               gain=("belt of dwarvenkind",), friend=True, special="scale"),
        Answer("shaft", "Buy a shaft in his mountain",
               "Costs 100,000 gp for a business worth 130,000 gp. It brings in about 6,500 gp a week.",
               "He weighs your gold twice, and you once.", cost=100_000, holding="shaft", friend=True),
    )),
    Letter("the Banker of Nine Doors",
           "An account has been opened in your name. There is one coin in it. There is also a "
           "question: what would you not sell?", (
        Answer("answer", "Answer it honestly",
               "Free. An account behind the fourth door, worth 40,000 gp. It pays about 2,000 gp a week.",
               "The answer comes by return of post: Quite right.", holding="door"),
        Answer("beggar", "Give the coin to the first beggar you meet",
               "Free. You get Heroic Inspiration, and something falls out of the beggar's sleeve.",
               "The beggar has very clean hands.", gain=("ioun stone of insight",), inspires=True),
    )),
    Letter("Auremax",
           "Little warm thing. I felt it in my sleep, a second hoard. I have streets in mine. Come "
           "and compare.", (
        Answer("gift", "Send a gift worthy of a dragon",
               "Costs 100,000 gp. The dragon sends one back.",
               "A shadow crosses the town, slowly, so that everybody can see it being polite.",
               cost=100_000, gain=("ring of regeneration", "gold bar (20)"), friend=True),
        Answer("compare", "Go and compare",
               "A job, and a deadly one: the dragon's hoard, for 400,000 gp.",
               "The invitation is burned into a church door.",
               errand=Errand("The Hoard with Streets",
                             "Come alone, or bring friends. I haven't had lunch in ten years.",
                             "a city of gold under a mountain",
                             "Auremax is dead, or has been beaten at a game of the dragon's own choosing",
                             "The dragon is bored, not greedy, and would rather lose well than win again.",
                             400_000, "one adult dragon")),
    )),
    Letter("King Osmund the Gilded",
           "A letter three hundred years old, addressed to whoever would one day be richer than he "
           "was: It didn't help. What will you do that I didn't?", (
        Answer("give", "Give a tenth of it away",
               "Costs 250,000 gp. Hospitals, bridges, a school with your name over the door.",
               "Three hundred years from now they still tell this one first.", cost=250_000,
               inspires=True),
        Answer("statue", "Have a statue made, larger than his",
               "Costs 100,000 gp. It can be seen from the sea.",
               "The pigeons are delighted.", cost=100_000),
        Answer("tomb", "Go and tell him in person", "A job: his tomb, which nobody has ever robbed twice.",
               "The road to it is paved, and nobody uses it.",
               errand=Errand("An Audience with King Osmund",
                             "He receives on the longest night, and he's never been late.",
                             "the Gilded Tomb", "the dead king has heard who is richer than he was",
                             "He wants to be told what it was all for, and will settle for a kind lie.",
                             500_000)),
    )),
)  # fmt: skip
BY_NAME = {letter.name: letter for letter in LETTERS}
LENT, BACK, DAYS = 10_000, 12_000, 60
FOR_A_TENTH = 25_000


def waiting(session: Session, campaign_id: int) -> list[Letter]:
    """Letters nobody has answered, the first one first."""
    from dndllm26.game.fortunes import PASSED

    done = {one["name"] for one in _events(session, campaign_id, ANSWERED)}
    names = dict.fromkeys(one["name"] for one in _events(session, campaign_id, PASSED))
    return [BY_NAME[name] for name in names if name in BY_NAME and name not in done]


def letter_view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    from dndllm26.game.market import purse_copper

    letters = waiting(session, campaign_id)
    hero = _hero(session, campaign_id)
    if not letters or hero is None:
        return None
    letter = letters[0]
    purse = purse_copper(hero) // 100
    return {
        "name": letter.name,
        "says": letter.says,
        "more": len(letters) - 1,
        "answers": [
            {"key": one.key, "label": one.label, "what": one.what, "can": purse >= _needs(one)}
            for one in letter.answers
        ],
    }


def _needs(answer: Answer) -> int:
    return 50_000 if answer.special == "scale" else answer.cost


def answer_letter(
    session: Session, campaign_id: int, name: str, key: str, dice: RandomSource | None = None
) -> str:
    """The hero writes back. Returns the line for the story."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.fortunes import climb
    from dndllm26.game.influence import grateful
    from dndllm26.game.jobs import MOST as MOST_JOBS
    from dndllm26.game.jobs import give, open_jobs
    from dndllm26.game.market import purse_copper
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    hero = _hero(session, campaign_id)
    letter = next((one for one in waiting(session, campaign_id) if one.name == name), None)
    if hero is None or letter is None:
        raise NotFoundError("There's no letter from them.")
    answer = next((one for one in letter.answers if one.key == key), None)
    if answer is None:
        raise NotFoundError("That isn't one of the answers.")
    if purse_copper(hero) < 100 * _needs(answer):
        raise ConflictError(f"{hero.name} doesn't have {_needs(answer):,} gp.")
    if answer.errand and len(open_jobs(session, campaign_id)) >= MOST_JOBS:
        raise ConflictError(f"{MOST_JOBS} jobs at a time is plenty. Finish one first.")
    who = letter.name[:1].upper() + letter.name[1:]
    pay(hero, answer.cost)
    told = [f"{who}: {answer.label[:1].lower() + answer.label[1:]}. {answer.told}"]
    told += _special(session, campaign_id, hero, answer.special, dice)
    _gets(hero, answer.gain)
    if answer.gain:
        told.append(f"{hero.name} gets: {', '.join(answer.gain)}.")
    if answer.holding:
        take_over(session, campaign_id, answer.holding)
        told.append(f"{HOLDING[answer.holding].title} belongs to {hero.name} now.")
    if answer.inspires:
        told += _inspire(hero)
    if answer.friend:
        grateful(session, campaign_id, who, f"answered their letter: {answer.label}")
    session.add(hero)
    add_event(session, campaign_id, ANSWERED, {"name": letter.name, "answer": answer.key})
    line = " ".join(told)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    if errand := answer.errand:
        give(session, campaign_id, {
            "key": f"letter:{letter.name}", "title": errand.title, "who": who, "role": _who_it_is(letter.name),
            "pitch": errand.pitch, "pay": errand.pay, "risk": "Deadly" if errand.foes
            else "May come to a fight", "spot": errand.spot, "twist": errand.twist,
            "done": errand.done, "foes": errand.foes,
        }, milestone=1)  # fmt: skip
    climb(session, campaign_id)
    session.commit()
    return line


def _who_it_is(name: str) -> str:
    """ "dead three hundred years", for a king who still pays."""
    from dndllm26.game.fortunes import LADDER

    told = next((one.who for one in LADDER if one.name == name), "")
    return told.partition(",")[0] or "one of the rich"


def _gets(hero: Character, items: tuple[str, ...]) -> None:
    from dndllm26.game.inventory import apply_inventory_changes

    if items:
        hero.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(hero.inventory_json or "[]"), list(items), []),
            ensure_ascii=False,
        )


def _inspire(hero: Character) -> list[str]:
    from dndllm26.game.inspiration import _set, has_inspiration

    if has_inspiration(hero):
        return []
    _set(hero, True)
    return [f"{hero.name} has Heroic Inspiration."]


def _special(
    session: Session, campaign_id: int, hero: Character, what: str, dice: RandomSource | None
) -> list[str]:
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time
    from dndllm26.game.skills import skill_bonus

    day = current_time(session, campaign_id)[0]
    if what == "box":
        roll = roll_formula("1d20", random_source=dice).total
        _top, junk, item = next(row for row in BOX if roll <= row[0])
        _gets(hero, (item,))
        inside = f"{junk}. The buckle is worth {item}" if junk else item
        return [f"In the box (d20: {roll}): {inside}."]
    if what == "tip":
        return [tip(session, campaign_id)]
    if what == "undercut":
        total = roll_formula("1d20", random_source=dice).total + skill_bonus(hero, "Persuasion")
        if total < UNDERCUT_DC:
            return [
                f"Persuasion {total}, {UNDERCUT_DC} needed: he can keep it up longer. 1,000 gp gone."
            ]
        pay(hero, -2_500)
        return [
            f"Persuasion {total}, {UNDERCUT_DC} needed: his customers are yours. 1,500 gp earned."
        ]
    if what == "loan":
        pay(hero, -LENT)
        add_event(session, campaign_id, LOAN, {"back": BACK, "due": day + DAYS})
        return [f"{BACK:,} gp are due on day {day + DAYS}."]
    if what == "tenth":
        pay(hero, -FOR_A_TENTH)
        add_event(session, campaign_id, TENTH, {"day": day})
    return []


def tip(session: Session, campaign_id: int) -> str:
    """What will be dear next week at the market the party knows best, and it's true."""
    from dndllm26.game.trade_goods import dear_next_week

    where, goods = dear_next_week(session, campaign_id)
    if not goods:
        return "“Nothing will be dear next week,” is the word. “Sit on your purse.”"
    return (
        f"“Next week {where} will pay well for {' and '.join(goods)}. You didn't hear it from me.”"
    )


def owed(session: Session, campaign_id: int) -> int:
    """What the moneylenders are owed, and everybody else who has the hero's word."""
    from dndllm26.game.owing import owed_on_word

    debts = _debts(session, campaign_id)
    return sum(int(one["back"]) for one in debts) + owed_on_word(session, campaign_id)


def _debts(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    paid = {one["loan"] for one in _events(session, campaign_id, REPAID)}
    return [one for one in _events(session, campaign_id, LOAN) if one["id"] not in paid]


def collect_debts(session: Session, campaign_id: int, day: int) -> list[str]:
    """A new day: what is due is taken from the purse. What's missing grows by a tenth. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.market import purse_copper

    hero = _hero(session, campaign_id)
    news = []
    for debt in _debts(session, campaign_id) if hero else []:
        if debt["due"] > day:
            continue
        taken = min(int(debt["back"]), purse_copper(hero) // 100)
        left = int(debt["back"]) - taken
        pay(hero, taken)
        session.add(hero)
        add_event(session, campaign_id, REPAID, {"loan": debt["id"], "gold": taken})
        line = f"The Pell sisters come for their money and take {taken:,} gp."
        if left:
            more = left * 11 // 10
            add_event(session, campaign_id, LOAN, {"back": more, "due": day + 7, "late": True})
            line += (
                f" You still owe them {more:,} gp, with interest. They'll be back on day {day + 7}."
            )
        else:
            line += " You're even. They look sad about it."
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
        news.append(line)
    return news


def for_the_gm(session: Session, campaign_id: int) -> str:
    """Who holds a grudge, who is owed, and who has lately written."""
    crossed = [
        one["name"] for one in _events(session, campaign_id, ANSWERED)
        if any(a.key == one["answer"] and a.special == "cross" for a in BY_NAME[one["name"]].answers)
    ]  # fmt: skip
    lines = [f"{name[:1].upper()}{name[1:]} bears the hero a grudge." for name in crossed[-2:]]
    if any(one.get("late") for one in _debts(session, campaign_id)):
        lines.append("The hero is late paying the Pell sisters, and their collectors are about.")
    if _is_noble(session, campaign_id):
        lines.append("The hero holds a bought title, Lesser Mudwick, and people use it.")
    return " ".join(lines)


def _is_noble(session: Session, campaign_id: int) -> bool:
    return any(
        json.loads(payload) == {"name": "Lord Emeric Thane", "answer": "title"}
        for payload in session.exec(
            select(GameEvent.payload_json).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == ANSWERED
            )
        ).all()
    )
