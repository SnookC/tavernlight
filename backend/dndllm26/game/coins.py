"""Counting the coins a scene hands over.

The storyteller may say "you feel the weight of gold coins within" and never how many, and a small
model then makes a number up, or says a million because the player did. When the story gives no
number, or one no such hero would find, the game rolls it, by the 2024 treasure tables.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.inventory import COIN_VALUES, parse_entry

# From this level: what one foe carries, what a chest holds (a fifth of a hoard), and the most a
# whole hoard of that tier can be, all in gold pieces.
_TIERS: tuple[tuple[int, tuple[str, int], tuple[str, int], int], ...] = (
    (17, ("2d8", 1000), ("6d10", 2000), 600_000),
    (11, ("2d10", 100), ("8d8", 200), 64_000),
    (5, ("2d8", 10), ("8d10", 20), 8_000),
    (1, ("3d6", 1), ("2d4", 20), 800),
)
_CHEST = re.compile(
    r"\b(?:chests?|(?:wooden|iron|locked|buried|metal|old) box(?:es)?|hoards?|strongbox(?:es)?|coffers?|vaults?|treasures?|trunks?|casks?|"
    r"(?:sacks?|piles?|heaps?|bags) of (?:gold|silver|coins?))\b", re.I,
)  # fmt: skip
_ONES = {
    word: n for n, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen".split())
}  # fmt: skip
_TENS = {
    word: 10 * n for n, word in enumerate(
        "twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)
}  # fmt: skip
_HANDFUL = {
    "": ("2d6", "sp"),
    "silver": ("2d6", "sp"),
    "copper": ("3d6", "cp"),
    "gold": ("2d4", "gp"),
}
_BIG = {"dozen": 12, "hundred": 100, "thousand": 1000, "million": 1_000_000}
_UNCOUNTED = re.compile(
    r"\b(?:gold|silver|copper|platinum|electrum)\b.*\b(?:coins?|pieces?)\b|"
    r"\b(?:coins|money)$|\bof (?:gold|silver|coins?)$|^(?:some |the |a little )?(?:gold|silver)$", re.I,
)  # fmt: skip


_BARE = re.compile(
    r"^(?:(?:a|an|the|some|few|several|handful|couple|bag|pouch|purse|of|small|little|more|heavy|loose|"
    r"collection|pile|ancient|old|antique|strange|foreign|tarnished|glittering|shiny|dwarven|elven) )*"
    r"(?:coins?|money)$", re.I,
)  # fmt: skip
_FEW = re.compile(
    r"\b(?:a few|some|several|a couple of|a handful of|(?:his|her|their) last) (?:the |of the )?(?:(?!gold|silver|copper)\w+ )?"
    r"(?P<metal>gold |silver |copper )?(?:coins?|pieces|coppers|silvers)\b", re.I,
)  # fmt: skip


def numbers_in(text: str) -> set[int]:
    """Every number a text gives, in figures or in words."""
    found = {int(figure.replace(",", "")) for figure in re.findall(r"\d[\d,]*", text)}
    running: int | None = None
    for word in [*re.findall(r"[a-z]+", text.casefold()), "."]:
        value = _ONES.get(word, _TENS.get(word))
        if value is not None:
            joins = running and (running >= 100 or (running % 10 == 0 and value < 10))
            running = running + value if running and joins else value
        elif word in _BIG:
            running = (running or 1) * _BIG[word]
        elif running is not None and word != "and":
            found.add(running)
            running = None
    return found - {0}


_IN_WORDS = re.compile(
    r"\b(?:(?:a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
    r"sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|"
    r"thousand|dozen)[ -](?:and )?)+(?=(?:\w+ )?(?:gold|silver|copper|platinum)"
    r"(?: (?:pieces?|coins?|in|to|into|for|from|as|on|and|now|right|over|back|up)\b|\W*$|[.,;:!?\"”]))", re.I,
)  # fmt: skip


def in_figures(text: str) -> str:
    """ "Five thousand gold pieces" as "5000 gold pieces"; numbers of anything else stay as they are."""

    def figure(words: re.Match[str]) -> str:
        found = numbers_in(
            re.sub(r"\ban? (?=hundred|thousand|dozen)", "one ", words[0], flags=re.I)
        )
        return f"{max(found)} " if found and len(found) == 1 else words[0]

    return _IN_WORDS.sub(figure, text)


def _tier(level: int) -> tuple[tuple[str, int], tuple[str, int], int]:
    return next(row[1:] for row in _TIERS if level >= row[0])  # type: ignore[return-value]


def purse_for(level: int, dice: RandomSource | None = None, *, chest: bool) -> int:
    """Gold for a hero of this level: what's in a pocket, or in a chest."""
    pocket, box, _most = _tier(max(1, level))
    formula, worth = box if chest else pocket
    return roll_formula(formula, random_source=dice).total * worth


_POUCH_OF = re.compile(
    r"(?:an? |the |one )?(?:\w+ )?(?:pouch|purse|bag|sack|chest|box|stack|pile|heap|handful|payment|reward|sum|total) "
    r"(?:of|with|containing|holding) (?P<sum>\d[\d,]* (?:gold|silver|copper|platinum|electrum|gp|sp|cp|pp|ep)\b"
    r"(?: (?:pieces?|coins?))?)$", re.I,
)  # fmt: skip


_PAYMENT = re.compile(
    r"^(?:\w+ )?(?:payment|pay|advance|deposit|down payment|reward|fee|share|half)\b.*\((?P<sum>\d[\d,]* [\w ]+)\)$",
    re.I,
)


def _coin(item: str) -> tuple[str, int | None] | None:
    """The coin and how many of it, None for how many when nobody said; None if it isn't money."""
    if _BARE.match(item.strip()):
        return ("gp", None)
    if holds := _POUCH_OF.match(item.strip()):  # "pouch of 500 gold pieces" says how many
        item = holds["sum"]
    elif paid := _PAYMENT.match(item.strip()):  # "payment for silk (5000 gp)"
        item = paid["sum"]
    parsed = parse_entry(re.sub(r"(?<=\d),(?=\d{3})", "", item))
    if parsed is not None:
        if parsed[0] in COIN_VALUES:
            return parsed
        return ("gp", None) if _BARE.match(parsed[0]) else None  # "ancient coins: 15"
    return ("gp", None) if _UNCOUNTED.search(item.strip()) else None


_SHARES = (
    (re.compile(r"\b(?:a|one) third\b|\b(?:three|3) ways\b|\bthirds\b", re.I), 3),
    (
        re.compile(
            r"\bhalf (?:for|to|each|of it|is)\b|\bhalves\b|\b(?:two|2) ways\b|\bfifty[- ]fifty\b",
            re.I,
        ),
        2,
    ),
    (re.compile(r"\b(?:a|one) quarter\b|\b(?:four|4) ways\b", re.I), 4),
    (re.compile(r"\b(?:a|one) fifth\b|\b(?:five|5) ways\b", re.I), 5),
)


def _shares(said: str) -> int:
    """Among how many the hero shares a find: "a third each"."""
    return next((count for words, count in _SHARES if words.search(said)), 1)


_TELLS_OF_MONEY = re.compile(
    r"\b(?:gold(?:en)?|silver|coppers?|platinum|electrum|coins?|coinage|money|cash|purses?|pouch(?:es)?|wallet|payments?|"
    r"pay|pays|paid|rewards?|wages?|fees?|treasures?|hoard|gp|sp|cp|pp|winnings|takings|earnings|profits?|"
    r"fortune|riches|loot|valuables|wealth|bounty|tips?|ransom|bribe|share|stash|spoils|savings|sum|debt|till)\b", re.I,
)  # fmt: skip


_LAYS_HANDS_ON = re.compile(
    r"\b(?:search|take|taking|loot|open|grab|gather|pocket|collect|rummag|look|examin|check|inspect|pick|steal|lift|dig|count|reach|empty|rob|claim|sell|work|earn|"
    r"win|play|bet|gambl|pay|money|coins?|gold|silver|treasure|reward|purse|pouch|chest|find|explore|investigat|perform|sing|beg|ask for|help|deliver|bring|hand|give|"
    r"return|finish|done|collect|strike|attack|fight|third|half|halves|split|share|divid|put|keep|stow|tuck)\w*\b", re.I,
)  # fmt: skip
_COMES_TO_YOU = re.compile(
    r"\byou (?:[\w’'-]+ ){0,3}?(?:take|pocket|find|found|gather|collect|scoop|pick|discover|count|claim|uncover|open|pull|receive|earn|win|have|now have|catch)\b|"
    r"\b(?:hands?|handing|gives?|giving|tosses|tossing|press(?:es|ing)?|slides?|sliding|drops?|dropping|pass(?:es|ing)?|push(?:es|ing)?|offers?|offering|pays?|paying|throws?|"
    r"flicks?|leaves?|counts?|counting)\b[^.!?]{0,80}\b(?:you|your)\b",
    re.I,
)


_ONE_COIN = re.compile(
    r"^(?:(?:an?|one|the|single|lone|small|old|worn|ancient|tarnished|shiny|strange|bent|foreign) )*(?P<metal>gold|silver|copper|platinum) (?:coin|piece)$",
    re.I,
)
_SEVERAL = re.compile(
    r"\b(?:coins|(?:gold|silver|copper|platinum) pieces|pile of (?:gold|silver|copper)|purse (?:of|full))\b",
    re.I,
)


def count_coins(
    gained: Sequence[str],
    text: str,
    level: int,
    dice: RandomSource | None = None,
    *,
    said: str = "",
    recount: bool = True,
) -> tuple[list[str], str]:
    """The finds with their coins counted, and what the player should be told was counted.

    `text` is the story's own words; `said` holds the player's, good for the price of a deal but
    not for a fortune. Without `recount`, money nobody put a number on is an old find retold."""
    stated = numbers_in(text)
    agreed = numbers_in(said)
    most = _tier(max(1, level))[2] * COIN_VALUES["gp"]
    kept: list[str] = []
    counted = ""
    for item in gained:
        coin = _coin(item)
        if coin is None:
            kept.append(item)
            continue
        name, amount = coin
        if amount is None and (single := _ONE_COIN.match(item)) and not _SEVERAL.search(text):
            kept.append(
                f"1 {single['metal'][0].casefold()}p"
            )  # “and a small silver coin”, and the purse was nine gold heavier
            continue
        if amount is None and (told := paid_in_words([], text, said)):
            item = told[0]  # "gold pieces" on the list, and the scene says how many
            name, amount = _coin(item) or coin
        worth = (amount or 0) * COIN_VALUES[name]
        if (amount in stated and worth <= most) or (amount in agreed and worth <= most // 8):
            plain = parse_entry(re.sub(r"(?<=\d),(?=\d{3})", "", item))
            kept.append(item if plain and plain[0] in COIN_VALUES else f"{amount} {name}")
        elif said and not (_LAYS_HANDS_ON.search(said) or _COMES_TO_YOU.search(text)):
            continue  # a chest that stands open in somebody's parlor, while the hero talks to her
        elif not (_TELLS_OF_MONEY.search(text) or _CHEST.search(text)):
            continue  # "handing you a small note": no money in that, whatever the list says
        elif recount and not counted:  # copper and silver split off it are part of the same find
            chest = bool(_CHEST.search(text))
            few = None if chest else _FEW.search(text)
            if few:
                dice_and_coin = _HANDFUL.get((few["metal"] or "").strip().casefold(), _HANDFUL[""])
                counted = (
                    f"{roll_formula(dice_and_coin[0], random_source=dice).total} {dice_and_coin[1]}"
                )
            else:
                counted = f"{purse_for(level, dice, chest=chest)} gp"
            total = int(counted.split()[0])
            if amount and worth * 10 <= total * COIN_VALUES[counted.split()[1]]:
                kept.append(item)  # "10 sp" on the list is no treasure, whatever lies beside it
                counted = ""
                continue
            shares = _shares(said)
            if shares > 1 and total >= shares:
                mine = f"{total // shares} {counted.split()[1]}"
                kept.append(mine)
                counted = f"{counted}, and {mine} of it is yours"
            else:
                kept.append(counted)
    return kept, counted


_GIVES = re.compile(
    r"\b(?:i|and|then) (?:also |then |gladly |carefully )?(?:give|hand|pass|deliver|return)\b(?: over| back)?"
    r"(?P<rest>[^.!?;]{3,90})", re.I,
)  # fmt: skip
# "I place the ledger back in its hiding spot": then it isn't in the pack any more. A sword goes back into its sheath.
_PUTS_BACK = re.compile(
    r"\b(?:i|and|then) (?:\w+ly )?(?:put|place|lay|set|slip|leave|slide)\b (?P<rest>(?:the|his|her|their|this|that) [^.!?;,]{3,40}?) "
    r"(?:back\b(?! (?:on|into|in|to|inside) (?:my|the|its) (?:\w+ )?(?:sheath|scabbard|pack|backpack|bag|belt|pocket|quiver|pouch|case|coat|cloak|satchel)\b)(?! on\b)|where (?:i|we) found)",
    re.I,
)
_TURNED_DOWN = re.compile(
    r"\brefus|\bwon't take\b|\bwill not take\b|\bdeclin|\bkeep (?:it|them)\b|\bback to you\b|"
    r"\b(?:push|wave|hand|give|slide|press)(?:es|s)? (?:it|them|the \w+) (?:back|away|off)\b", re.I,
)  # fmt: skip


def gave_in_words(action: str, told: str, pack: Sequence[str]) -> list[str]:
    """What the hero hands over in so many words, "I give her the note", unless it's turned down.
    Of several of a kind it can't tell how many, so it says nothing. Never money."""
    if "?" in action and not _GIVES.search(action.split("?")[-1]):
        return []
    if _TURNED_DOWN.search(told):
        return []
    aside = re.sub(r"[\"“][^\"”]*[\"”]", " ", action)
    if aside.count('"') < 2 and not aside.strip():
        aside = action.strip().strip('"“”')  # the whole move in quotation marks
    given = " ".join(found["rest"].casefold() for found in _GIVES.finditer(aside))
    given += " " + " ".join(found["rest"].casefold() for found in _PUTS_BACK.finditer(aside))
    if not given.strip() or re.search(r"\b(?:if|copy|half|some|show)\b", given):
        return []
    # "The ledger" is the unmarked ledger, as long as there's only one.
    last = [(parsed := parse_entry(one)) and parsed[0].split()[-1] for one in pack]
    out = []
    for item in pack:
        parsed = parse_entry(item)
        if _coin(item) is not None or parsed is None or parsed[1] != 1:
            continue
        noun = parsed[0].split()[-1]
        called = re.escape(parsed[0]) + (
            f"|{re.escape(noun)}" if len(noun) > 2 and last.count(noun) == 1 else ""
        )
        if re.search(
            rf"(?<!for )\b(?:the|my|this|that|his|her|their|a|an) (?:\w+ )?(?:{called})\b",
            given,
        ):
            out.append(item)
    return out


def _quiet(text: str) -> str:
    """The scene without what people say in it."""
    return re.sub(r"[\"“][^\"”]*[\"”]", " ", text)


_SMALL_THING = (
    r"map|note|letter|key|book|notebook|journal|diary|scroll|ring|necklace|amulet|gem|jewel|ruby|emerald|"
    r"sapphire|pearl|pouch|knife|dagger|sword|lantern|candle|rope|vial|flask|bottle|cup|goblet|mask|cloak|coat|"
    r"hat|boots|gloves?|badge|seal|dice|cards?|flute|medallion|locket|brooch|bracelet|crown|idol|figurine|"
    r"statuette|tablet|page|paper|parchment|ledger|feather|skull|tooth|claw|shard|crystal|stone|orb|herbs?|"
    r"mushrooms?|flowers?|scarf|handkerchief|bell|whistle|compass|spyglass|hammer|chain|button|doll|mirror|"
    r"comb|pipe|quill|painting|music box|horn|wand|staff|shield|helmet|coins"
)
_TAKES = re.compile(
    rf"\bi (?:\w+ly |then |also )?(?:take|pocket|pick up|pack|grab|put|keep|slip|stow|tuck|gather up) "
    rf"(?:up )?(?:the|that|this|his|her|their) (?P<what>(?:[a-z-]+ ){{0,2}}(?:{_SMALL_THING}))\b"
    rf"(?P<more>(?:,? and |, )(?:the|that|this|his|her|their) (?:[a-z-]+ ){{0,2}}(?:{_SMALL_THING})\b)*"
    r"(?! (?:to|back|on|down|off|away|from|out(?! of (?:the|its|his|her|their|it)))\b)", re.I,
)  # fmt: skip
_AND_THE = re.compile(
    rf"(?:the|that|this|his|her|their) (?:[a-z-]+ ){{0,2}}(?P<thing>{_SMALL_THING})\b", re.I
)


def took_in_words(
    action: str, before: str, pack: Sequence[str], gained: Sequence[str]
) -> list[str]:
    """ "I put the map in my pack": a small thing the last scenes had in them, and that nobody has
    counted yet, goes in the pack."""
    aside = re.sub(r"[\"“][^\"”]*[\"”]", " ", action)
    have = " ".join([*pack, *gained]).casefold()
    out: list[str] = []
    things = [
        one["thing"].casefold()
        for found in _TAKES.finditer(aside) for one in _AND_THE.finditer(found.group(0))
    ]  # fmt: skip
    for thing in dict.fromkeys(things):
        if re.search(rf"\b{thing}\b", have) or not re.search(rf"\b{thing}\b", before, re.I):
            continue
        # The story knows which map: "a tattered, ancient map".
        known = re.findall(rf"\b([a-z-]+) {thing}\b", before)
        plain = {
            "the",
            "a",
            "an",
            "this",
            "that",
            "his",
            "her",
            "your",
            "of",
            "and",
            "my",
            "its",
            "with",
        }
        which = next((word for word in known if word not in plain), "")
        out.append(f"{which} {thing}".strip())
    return out


_WILL_PAY = re.compile(
    r"(?:['’]ll|\b(?:will|would|can|could|shall)) (?:\w+ )?(?:pay|give|offer)\b|\boffer(?:s|ing)? you\b|"
    r"\bpays? (?:you )?(?:when|once|after|if)\b|\bworth\b[^.!?]* to me\b", re.I,
)  # fmt: skip
_PAID_OVER = re.compile(
    r"\b(?:count(?:s|ing)?|hand(?:s|ing)?|press(?:es|ing)?|slid(?:es|ing)|drop(?:s|ping)?|giv(?:es|ing)|"
    r"toss(?:es|ing)?|pass(?:es|ing)?|push(?:es|ing)?|pays|plac(?:es|ing)|tak(?:es|e|ing)|pockets?)\b"
    r"[^.!?]{0,45}\b(?:gold|silver|coppers?|coins?|money|pouch|purse|payment|pay|gp|sp|cp)\b", re.I,
)  # fmt: skip


def only_promised(text: str) -> set[int]:
    """Sums somebody says they'll pay the hero, and hasn't yet: "I'll pay you 5 gold for the day"."""
    promised: set[int] = set()
    others: set[int] = set()
    for sentence in re.split(r"(?<=[.!?,])[\"”]?\s+", text):
        into = promised if _WILL_PAY.search(sentence) else others
        into |= numbers_in(sentence)
    told = re.sub(r"[\"“][^\"”]*[\"”]", " ", text)
    return set() if _PAID_OVER.search(told) else promised - others


def without_promises(items: Sequence[str], text: str) -> list[str]:
    """The finds (or losses) without money that has only been talked about."""
    promised = only_promised(text)
    return [item for item in items if not ((coin := _coin(item)) and coin[1] in promised)]


def without_echo(gained: Sequence[str], lost: Sequence[str], text: str = "") -> list[str]:
    """ "He bites one of the coins": in a scene where the hero pays, coins nobody counted are the
    hero's own, seen from the other side."""
    if not any(_coin(item) for item in lost) or _CHEST.search(text):
        return list(gained)
    return [item for item in gained if (coin := _coin(item)) is None or coin[1] is not None]


_YOU_HAND = re.compile(
    r"\byou (?:\w+ )?(?:hand|give|pass|slide|sell|trade|surrender|part with|let (?:him|her|them) have)\b",
    re.I,
)  # fmt: skip


def still_haggling(gained: Sequence[str], text: str, *, on_the_table: bool = False) -> bool:
    """Somebody has named what they'd pay for the hero's goods, and nobody has said yes: the goods
    stay where they are. `on_the_table`: the scene has an offer in so many words."""
    told = re.sub(r"[\"“][^\"”]*[\"”]", " ", text)
    if _YOU_HAND.search(told) or (on_the_table and _PAID_OVER.search(told)):
        return False
    return on_the_table or len(without_promises(gained, text)) < len(gained)


_ALL_OF_IT = re.compile(
    r"\b(?:all (?:of )?(?:my|the|it|your|her|his)|"
    # "Fenwick has told me everything" empties no purse.
    r"(?:give|gives|hand|hands|pay|take|takes|spend|bet|put|leave|lose|count out)\b[^.!?]{0,30}\beverything|"
    r"everything (?:i|you) (?:have|own|carry|'ve got)|every (?:last )?(?:coin|copper)|"
    r"(?:my|your|the) (?:whole |entire )?purse|whatever (?:i|you) have)\b", re.I,
)  # fmt: skip
_TAKEN = re.compile(
    r"\b(?:rob(?:s|bed)?|steals?|stole|stolen|snatch\w*|strips?|empties|emptied|lifts?|makes? off with|"
    r"confiscat\w*|pickpocket\w*)\b", re.I,
)  # fmt: skip
_A_SHARE = re.compile(r"\b(?:half|share|split|cut|part|some|a few)\b", re.I)


_I_PAY = re.compile(
    r"\b(?:i|we|and|then)(?:'ll| will| would)? (?:\w+ly |also |gladly |just |then )?(?:pay|hand|give|count|slide|toss|spend|"
    r"buy|purchase|offer|bribe|donate|bet|tip|lend|throw|drop|put|leave|take|accept|agree)\b|\bdeal\b|"
    r"\bhere(?:'s| is| are)\b", re.I,
)  # fmt: skip
_MONEY_WORD = (
    r"(?:gold|silver|coppers?|platinum|coins?|money|purse|pouch|payment|price|fee|toll|gp|sp|cp|pp)"
)
_GOES = (
    r"(?:pay|paid|hand|give|gave|count|slid|toss|spen[dt]|cost|buy|bought|purchas|brib|donat(?!ion)|los[et]|steal|"
    r"stole|snatch|rob|gone|missing|take|took|pocket|accept|collect|grab|empt|lighter|drop|throw|threw|"
    r"part with|exchange|weigh|relieve|cut)\w*"
)
_MONEY_GOES = re.compile(
    rf"\b{_GOES}\b[^.!?]{{0,60}}\b{_MONEY_WORD}\b|\b{_MONEY_WORD}\b[^.!?]{{0,60}}\b{_GOES}\b", re.I
)


_YOU_PAY = re.compile(
    r"\byou (?:\w+ly |then |also )?(?:hand|pay|count|give|slide|toss|drop|pass|part with|spend|place|put|press|offer|lose)\b",
    re.I,
)


def money_left(said: str, text: str) -> bool:
    """Whether the move or the scene has the hero's money going anywhere. "You hired me, for 140
    gold!" names a sum and pays nothing."""
    asked, told = _quiet(said), _quiet(text)
    if said.rstrip(" \"”’'").endswith("?") and not _I_PAY.search(asked):
        # "5,000 is a lot for candles. What do I get for it?": a question doesn't open the purse.
        return bool(_YOU_PAY.search(told) or _TAKEN.search(text))
    return bool(_I_PAY.search(asked) or _MONEY_GOES.search(told))


_TO_THE_HERO = re.compile(
    r"\b(?:hands?|gives?|pays?|slides?|counts?|pass(?:es)?|press(?:es)?|drops?|toss(?:es)?|pours?|pushes|"
    r"handing|giving|paying|sliding|counting|passing|pressing|dropping)\b[^.!?]*"
    r"\b(?:to you|you\b(?! (?:hand|give|pay|count|slide|pass|toss|drop))|your (?:\w+ )?(?:hands?|palms?|purse|pouch|fingers|side))", re.I,
)  # fmt: skip
_A_BILL = re.compile(
    r"\b(?:bill|invoice|price|fee|toll|fine|costs?|ask(?:s|ing)|demand\w*|expect\w*|wait\w*|change)\b",
    re.I,
)
_BY_THE_HERO = re.compile(
    r"\byou(?:'ve| have)? (?:\w+ly |also |then |now |just )?(?:hand|give|gave|pay|paid|count|slide|slid|pass|toss|"
    r"drop|press|place|put|spend|spent|lose|offer|pour|push|part|provid|brought|bring|invest|stak|lend|lent|"
    r"laid|lay|set)\w*\b|\b(?:from|out of) your (?:\w+ )?(?:purse|pouch|pack|hands?)\b", re.I,
)  # fmt: skip


_PAYS_OUT = re.compile(
    r"\b(?:i|we)(?:'ll| will|'m| am)? (?:\w+ly |also |then |just )?(?:put|pay|give|hand|invest|stake|count|lend|donate|"
    r"spend|bet|lay|drop|leave|tip|part with)(?:t?ing)?\b(?P<rest>[^.!?]{0,90})", re.I,
)  # fmt: skip
_PERHAPS = re.compile(
    r"\b(?:if|might|maybe|could|would|should|not|never|won't|can't|don't|only when|back)\b", re.I
)


def laid_down(said: str) -> set[int]:
    """The sums a move puts on the table in so many words, out loud or not: "Here, I put 3,000 gold in
    your blue glass." Nothing for a question, or for what they only might pay."""
    found: set[int] = set()
    for sentence in re.split(r"(?<=[.!?])[\"”]?\s+", said.replace("’", "'")):
        if sentence.rstrip(' "”').endswith("?") or _PERHAPS.search(sentence):
            continue
        for part in _PAYS_OUT.finditer(sentence):
            for sum_ in _A_SUM.finditer(part["rest"]):
                found.add(int(sum_["sum"].replace(",", "")))
    return found


def right_way_round(
    gained: Sequence[str], lost: Sequence[str], text: str, said: str
) -> tuple[list[str], list[str]]:
    """ "He counts out 2,400 gold pieces and hands them to you" is money the hero gets, whatever the
    list of what was lost says of it. And "I put 3,000 gold in your blue glass" is money they pay,
    even where the scene has her count it out."""
    text, said = text.replace("’", "'"), said.replace("’", "'")
    gained, lost, kept = list(gained), list(lost), []
    paying = laid_down(said)
    for item in [one for one in gained if (coin := _coin(one)) and coin[1] in paying]:
        gained.remove(item)
        if item not in lost and (_BY_THE_HERO.search(text) or _MONEY_GOES.search(_quiet(text))):
            lost.append(item)
    moved = _MONEY_GOES.search(_quiet(said))
    told = [
        part for part in re.split(r"(?<=[.!?])\s+", _quiet(text))
        if _TO_THE_HERO.search(part) and not _BY_THE_HERO.search(part) and not _A_BILL.search(part)
    ]  # fmt: skip
    for item in lost:
        coin = _coin(item)
        if (
            coin is None
            or not coin[1]
            or moved
            or coin[1] in paying
            or not any(coin[1] in numbers_in(part) for part in told)
        ):
            kept.append(item)
        elif not any(_coin(one) == coin for one in gained):
            gained.append(item)
    return gained, kept


_HANDS_YOU = re.compile(
    r"\b(?:hands|gives|pays|counts|returns|presses|tosses|slides|passes|pushes|drops|handing|giving|returning|paying|counting|pressing|"
    r"tossing|sliding|passing|pushing|dropping)\b(?P<rest>[^.!?;]*)", re.I,
)  # fmt: skip
_A_SUM = re.compile(
    r"\b(?P<sum>\d[\d,]*) (?:\w+ )?(?P<coin>gold|silver|copper|platinum|gp|sp|cp|pp)\b", re.I
)
_TO_YOU = re.compile(
    r"^(?: \w+)?(?: over)? (?:to |out to )?you\b|\b(?:to you|for you|in(?:to)? your (?:\w+ )?(?:hands?|palms?|purse))\b",
    re.I,
)
_ONLY_IF = re.compile(
    r"\b(?:if|when|once|would|will|could|until|unless|offers?|promis\w*|back|change|bill|invoice|debt|note for|"
    r"worth|as though|as if|imagine|instead|nothing|never|not|no|isn't|doesn't)\b", re.I,
)  # fmt: skip


_GIVE_ME = re.compile(
    r"\b(?:give|pay|hand|return|bring|count)\b[^.!?]{0,20}\b(?:me|us|back|over)\b|\b(?:i want|i'll take|you owe me)\b",
    re.I,
)


def paid_in_words(gained: Sequence[str], text: str, said: str = "") -> list[str]:
    """ "She hands you a pouch of 500 gold pieces as a reward", and nobody wrote it down. Nothing, when
    the finds have coins on them already. "Give me back my 1,200 gold", and he counts out 1,200: that
    needs no "to you"."""
    if any(_coin(item) for item in gained):
        return []
    asked = numbers_in(said) if _GIVE_ME.search(said.replace("’", "'")) else set()
    for sentence in re.split(r"(?<=[.!?])\s+", _quiet(in_figures(text))):
        if _BY_THE_HERO.search(sentence) or _ONLY_IF.search(sentence):
            continue
        for handed in _HANDS_YOU.finditer(sentence):
            sum_ = _A_SUM.search(handed["rest"])
            if sum_ and (
                _TO_YOU.search(handed["rest"])
                or int(sum_["sum"].replace(",", "")) in asked - {1, 2}
            ):
                coin = sum_["coin"].casefold()
                coin = (
                    coin
                    if coin in COIN_VALUES
                    else {"g": "gp", "s": "sp", "c": "cp", "p": "pp"}[coin[0]]
                )
                return [f"{int(sum_['sum'].replace(',', ''))} {coin}"]
    return []


def only_shown(gained: Sequence[str], lost: Sequence[str], text: str, said: str) -> list[str]:
    """What a seller lays on the counter with a price on it, when the hero hasn't paid: "For 8,000 gold
    I can offer you the Amulet of Protection," and she slides it across. It isn't in the pack yet."""
    from dndllm26.game.offers import sold_to_the_hero

    if any(_coin(item) for item in lost) or laid_down(said):
        return []
    sentences = re.split(r"(?<=[.!?])[\"”]?\s+", re.sub(r"[*_]", "", text))
    shown = []
    for item in gained:
        if _coin(item) is not None:
            continue
        words = {word for word in re.findall(r"[a-z]{4,}", item.casefold())} - {"with", "from"}
        for at, sentence in enumerate(sentences):
            near = " ".join(sentences[max(0, at - 1) : at + 1]).casefold()
            if words and sold_to_the_hero(sentence) and all(word in near for word in words):
                shown.append(item)
                break
    return shown


_HIRES = re.compile(
    r"\b(?:i|and|then|we)(?:'ll| will)? (?:\w+ly |also |then )?hire (?P<whom>[^.!?;\"“”]{3,70}?) for (?:a |the )?"
    r"(?P<sum>[\w,]+(?: hundred)?) (?P<coin>gold|silver|copper|gp|sp|cp)\b", re.I,
)  # fmt: skip


def hired_in_words(said: str, told: str, lost: Sequence[str], purse: int) -> str:
    """ "I hire six strong men for 30 gold", and there they are, pulling: that's 30 gold paid."""
    plain = " ".join(
        re.findall(r"[^.!?]+(?:[.!]|$)", _quiet(said).replace("’", "'"))
    )  # no questions
    found = _HIRES.search(plain)
    if not found or any(_coin(item) for item in lost) or _TURNED_DOWN.search(told):
        return ""
    whom = re.split(r"\b(?:from|with|at|in|to)\b", found["whom"].casefold())[0]
    who = {word.rstrip("s") for word in re.findall(r"[a-z]{3,}", whom)}
    there = {word.rstrip("s") for word in re.findall(r"[a-z]{3,}", told.casefold())}
    amount = max(numbers_in(found["sum"]), default=0)
    coin = {"g": "gp", "s": "sp", "c": "cp"}[found["coin"][0].casefold()]
    if not (who - {"the", "and", "with", "from", "some", "for"}) & there:
        return ""
    return f"{amount} {coin}" if 0 < amount * COIN_VALUES[coin] <= purse else ""


def settle_payments(lost: Sequence[str], text: str, said: str, purse: int) -> tuple[list[str], str]:
    """What the hero paid, when nobody said how much. A model that only reads "you hand him the
    coins" empties the whole purse (`purse`, in copper); then a share is half of it, and otherwise
    nothing goes until somebody names a sum. A price above the purse costs nothing. Returns the
    losses and what the player is told."""
    stated = numbers_in(f"{text} {said}")
    told = f"{said} {text}"
    kept: list[str] = []
    paid = ""
    for item in lost:
        coin = _coin(item)
        few = _FEW.search(said)
        if (
            coin
            and few
            and coin[1] not in stated
            and coin[1] * COIN_VALUES[coin[0]] > 20 * COIN_VALUES["gp"]
        ):
            continue  # "a handful of the coins" isn't the five hundred that somebody wrote down
        if coin is None or coin[1] is None:
            kept.append(item)
        elif coin[1] * COIN_VALUES[coin[0]] > purse and not (
            _TAKEN.search(text) or (_ALL_OF_IT.search(told) and coin[1] not in stated)
        ):
            continue  # that was a price, or a promise: nobody pays what they haven't got
        elif coin[1] in stated:
            kept.append(item)
        elif coin[1] * COIN_VALUES[coin[0]] * 10 < purse * 9:
            kept.append(item)  # part of the purse: somebody had a price in mind
        elif _TAKEN.search(text) or (_ALL_OF_IT.search(told) and not _A_SHARE.search(said)):
            kept.append(item)
        elif _A_SHARE.search(told) and coin[1] >= 2:
            half = f"{coin[1] // 2} {coin[0]}"
            kept.append(half)
            paid = f"{paid}, {half}" if paid else half
    return kept, paid


def without_coins(gained: Sequence[str], text: str) -> list[str]:
    """What's left of the finds after a tall tale: no money, and only things the story shows."""
    words = set(re.findall(r"[a-z]{3,}", text.casefold()))
    return [
        item
        for item in gained
        if _coin(item) is None and words & set(re.findall(r"[a-z]{3,}", item.casefold()))
    ]


_GETS = re.compile(
    r"\b(?:(?:i|and|then) (?:\w+ ){0,2}?(?:find|found|discover|get|got|win|won|receive|earn|inherit|dig up|"
    r"stumble (?:up)?on)|there(?:'s| is| are)|(?:gives?|hands?|pays?) me)\b(?P<rest>[^.!?]{0,90})", re.I,
)  # fmt: skip
_MONEY = re.compile(r"\b(?:gold|gp|platinum|silver|coins?|gems?|diamonds?|rub(?:y|ies))\b", re.I)
_OWN = re.compile(r"\b(?:out of|from) my\b|\bif\b", re.I)
A_FORTUNE = 50


def says_they_get(action: str) -> bool:
    """The move has the hero come by something in so many words: "I find a magic sword"."""
    return "?" not in action and _GETS.search(action) is not None


def is_tall_tale(action: str, story: str) -> bool:
    """The player says they come by a fortune that nobody in the story has mentioned."""
    told = re.sub(r"[\"“][^\"”]*[\"”]", " ", action)
    if "?" in told:
        return False
    known = numbers_in(story)
    return any(
        _MONEY.search(found["rest"])
        and not _OWN.search(found["rest"])
        and any(n >= A_FORTUNE and n not in known for n in numbers_in(found["rest"]))
        for found in _GETS.finditer(told)
    )
