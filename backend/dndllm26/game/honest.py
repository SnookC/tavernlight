"""How hard is it, honestly? Asked for a number between 5 and 25, a referee of this size says 15, whether the hero looks for a master's secret
panel or at a note on a desk: 54 of 59 checks in a night, and more than half of them failed. And it had them roll for walking down a path."""

from __future__ import annotations

import re

_QUOTED = re.compile(r"[\"“][^\"”]*[\"”]")
_HIDDEN = re.compile(
    r"\b(?:hid(?:e|es|den|ing)|secret\w*|conceal\w*|invisib\w*|disguis\w*|cipher|code[ds]?|encrypt\w*|cryptic|trap\w*|illusion\w*|ancient|forg(?:ed|ery)|false bottom|"
    r"strange (?:language|letters|script|symbols)|runes?|magical?|enchant\w*|faded|burn(?:ed|t)|smudged|pitch[- ]dark|darkness|fog|storm\w*|blizzard)\b",
    re.I,
)
_VERY_HARD = re.compile(
    r"\b(?:masterful\w*|master['’]s|cunningly|expertly|perfectly (?:hidden|concealed|disguised))\b",
    re.I,
)
_LOOKS = r"(?:examin(?:e|ing)|inspect(?:ing)?|study(?:ing)?|check(?:ing)?|search(?:ing)?|look(?:ing)? (?:closely |carefully )?(?:at|over|through|into)|go(?:ing)? through|leaf(?:ing)? through|feel(?:ing)? along)"
_THING = (
    r"(?:notes?|notebook|papers?|letters?|ledgers?|log ?book|books?|diary|journal|diagrams?|maps?|desk|drawers?|table|bed|shel(?:f|ves)|bags?|sacks?|satchel|pack|pockets|coat|cloak|body|"
    r"corpse|package|parcel|box(?:es)?|crates?|barrels?|casks?|chest|cart|wagon|gear|tools?|boat|doors?|gate|windows?|walls?|floor|footprints|tracks|hole|wounds?|stains?|marks?|"
    r"statue|painting|portrait|carvings?|inscription|sign|signpost|stone|vial|bottle|cup|lantern|clock|machine|newcomers?|stranger|crowd)"
)
_ONE_THING = re.compile(
    rf"\b{_LOOKS}\b (?:(?:the|this|that|these|those|his|her|their|its|my|a|an|each|every|\w+['’]s) )?(?:stack of |pile of |contents of (?:the|his|her) )?(?:[\w'’-]+ ){{0,2}}?{_THING}\b",
    re.I,
)
_LOOKS_AROUND = re.compile(
    r"\b(?:listen\w*|look(?:ing)? around|scan\w*|keep(?:ing)? (?:watch|my eyes|an eye)|watch\w*|check\w* (?:the )?[\w ]{0,20}for signs)\b",
    re.I,
)
_TO_FIND = frozenset(
    "investigation perception survival nature history arcana religion medicine".split()
)


def honest_dc(skill: str, action: str, scene: str, dc: int) -> int:
    """15 is what a referee says who hasn't thought about it. A closer look at one thing that lies there in plain view is easy."""
    if dc != 15 or skill.casefold() not in _TO_FIND:
        return dc
    said = _QUOTED.sub(" ", action.replace("’", "'"))
    both = f"{said} {scene}"
    if _VERY_HARD.search(both):
        return 20
    if _HIDDEN.search(both):
        return dc
    if _ONE_THING.search(said):
        return 10
    if skill.casefold() == "perception" and _LOOKS_AROUND.search(said):
        return 10
    return dc


_GOES = re.compile(
    r"\b(?:press (?:on|ahead)|go (?:on|down|up|in|inside|deeper|further|through|to|back|along)|carry on|continue|walk|head|stroll|wander|enter|approach|descend|ascend|step (?:in|into|through|inside|out|over|closer|forward)|"
    r"move (?:on|forward|along|closer|deeper)|make (?:my|our) way|follow (?:the|this|that) (?:[\w-]+ )?(?:path|road|trail|street|lane|stairs?|steps|corridor|passage|tunnel|river|stream|track)|"
    r"climb (?:up |down )?(?:the )?(?:[\w-]+ )?(?:stairs?|steps|ladder))\b",
    re.I,
)
_LOOKS_OUT = re.compile(
    r"\b(?:search\w*|look\w* (?:for|under|behind|around|closely)|listen\w*|scan\w*|watch\w*|check\w*|track\w*|spot\w*|sign|signs|clues?|examin\w*|inspect\w*|stud(?:y|ying)|investigat\w*|"
    r"eyes (?:open|peeled|sharp|scanning)|alert|quiet\w*|silent\w*|sneak\w*|stealth\w*|unseen|unnoticed|creep\w*|shadows?|hid(?:e|ing|den)|tiptoe\w*|find|trap\w*|ambush\w*|run|sprint|chase|hurry|rush)\b",
    re.I,
)
_IN_THE_WAY = re.compile(
    r"\b(?:jump\w*|leap\w*|swim\w*|cliffs?|gaps?|chasm|abyss|ropes?|ice|icy|slipper\w*|slick|crumbl\w*|collaps\w*|ledge|rubble|flood\w*|rapids|current|steep|webs?|rotten|rotting|broken|unstable|"
    r"unsteady|creak\w*|narrow|squeez\w*|blocked|barred|locked|lava|flames?|fire|quicksand|bog|swamp|mire|maze|lost|blizzard|storm|sway\w*)\b",
    re.I,
)


def just_goes(skill: str, action: str, scene: str) -> bool:
    """“Press on down the path and see where it leads”: the hero can walk."""
    if skill.casefold() not in {"perception", "investigation", "athletics", "acrobatics", "survival", ""}:  # fmt: skip
        return False
    said = _QUOTED.sub(" ", action.replace("’", "'"))
    return (
        bool(_GOES.search(said))
        and not _LOOKS_OUT.search(said)
        and not _IN_THE_WAY.search(said)
        and not (
            skill.casefold() in {"athletics", "acrobatics", "survival"}
            and _IN_THE_WAY.search(scene)
        )
    )


_GIVES_IT = re.compile(
    r"^\W*(?:i |we )?(?:\w+ly )?(?:deliver|hand|give|bring|return|present|pass|show|hold out)\b(?! (?:up|in|chase|battle|them a piece of my mind))",
    re.I,
)
_NOT_SO_SIMPLE = re.compile(
    r"\b(?:lies?|lying|pretend\w*|bluff\w*|claim\w*|trick\w*|feign\w*|disguis\w*|false\w*|fake\w*|forged|empty|convinc\w*|persuad\w*|in (?:exchange|return)|instead|for free|trade|bribe|unless|secretly|as if)\b",
    re.I,
)


def hands_it_over(skill: str, action: str) -> bool:
    """“Deliver the letter to its intended recipient”, and the referee wanted a good lie for it."""
    return (
        skill.casefold() in {"deception", "persuasion", "performance", "sleight of hand"}
        and bool(_GIVES_IT.search(action))
        and not _NOT_SO_SIMPLE.search(action.replace("’", "'"))
    )


_SPEAKS = re.compile(
    r"\b(?:explain|tell|say|offer|assure|promise|beg|plead|argue|convince|persuade|reason with|warn|ask|suggest|insist|apologi[sz]e)\b",
    re.I,
)
_WITH_THE_HANDS = re.compile(
    r"\b(?:pick|steal|lift|palm|slip|unlock|disarm|pocket|swap|switch|cut|climb|jump|leap|balance|force|break|push|pull|tak(?:e|ing)|grab|untie|open|throw|catch|dodge|swing|swim|hide|sneak|pour|tie)\b",
    re.I,
)


def is_talk(skill: str, action: str) -> bool:
    """“I explain that I know where the strongbox is”, and the referee wanted nimble fingers."""
    said = _QUOTED.sub(" ", action.replace("’", "'"))
    return (
        skill.casefold() in {"sleight of hand", "acrobatics", "athletics"}
        and bool(_SPEAKS.search(said))
        and not _WITH_THE_HANDS.search(said)
    )


_ASKS_AROUND = re.compile(
    r"^\W*(?:i |we )?ask (?:who|what|where|when|why|how|whether|if|about|around|for directions|(?:some|any)(?:one|body)(?: nearby)? (?:what|who|where|about)|[^.!?]{2,45}? for (?:clues|information|news|directions|advice|(?:his|her|their) (?:side|story|view|opinion|version)))\b",
    re.I,
)
_FOR_MORE_THAN_WORDS = re.compile(
    r"\b(?:discount|cheaper|for free|money|gold|coins?|loan|lend|borrow|let me (?:in|through|pass)|secret\w*|persuad\w*|convinc\w*|threat\w*|password|key)\b", re.I
)  # fmt: skip


_ASKS_THE_WAY = re.compile(
    r"\bask(?:ing|s)? (?:him |her |them |[A-Z][\w'’]+ )?(?:if|whether) (?:she|he|they|any(?:one|body)|some(?:one|body)) (?:\w+ )?(?:knows?|ha(?:s|ve) (?:seen|heard|noticed)|remembers?|can (?:tell|point)|could (?:tell|point))\b",
    re.I,
)


def asks_around(skill: str, action: str) -> bool:
    """“Ask who can help with the goose war”, which the game had proposed itself: 13 against 15, and nobody would say."""
    return (
        skill.casefold() in {"persuasion", "investigation", "insight", "perception", ""}
        and bool(_ASKS_AROUND.search(action) or _ASKS_THE_WAY.search(_QUOTED.sub(" ", action)))
        and not _FOR_MORE_THAN_WORDS.search(action)
    )


_A_THING = r"(?:lock|padlock|door|gate|chest|box|strongbox|wall|rope|chain|bridge|stone|boulder|window|trapdoor|hatch|lid)"
_ASKS_A_THING = re.compile(
    rf"\b(?:ask|tell|order|beg|command|persuad|convinc)(?:e|es|ing|s)? (?:the|this|that) (?:[\w-]+ ){{0,2}}?{_A_THING}\b(?!['’]s (?:owner|keeper))",
    re.I,
)
_IT_SPEAKS = re.compile(
    rf"\b{_A_THING}\b[^.!?]{{0,40}}\b(?:says?|speaks?|asks?|whispers?|answers?|laughs?|sighs?|mutters?|yawns?|voice|face|mouth|eyes?|talking|enchanted|magical)\b|\b(?:talking|speaking|enchanted|magical) (?:\w+ )?{_A_THING}\b",
    re.I,
)


def asks_a_thing(action: str, scene: str) -> bool:
    """“Please unlock yourself, friend?” said the monk to the padlock, and it did."""
    return (
        bool(_ASKS_A_THING.search(action))
        and not _IT_SPEAKS.search(f"{scene} {action}")
        and not re.search(r"\bcast\w*\b|\bknock\b", action, re.I)
    )


_MEANS_WELL = re.compile(
    r"\b(?:can|could|may|shall|how can|what can) (?:i|we) (?:be of |do to )?(?:help|assist|service)\b|\b(?:i|we)(?:['’]ll| will| can| would| want to| wish to| am here to| are here to|['’]m here to) (?:gladly |also )?"
    r"(?:help|assist|keep (?:the )?(?:first )?watch|stand (?:guard|watch)|take (?:the )?(?:first |next )?watch|look into)\b|\b(?:offer(?:ing)?|lend(?:ing)?) (?:my |a |our |some )?(?:help|hand|assistance|aid|services|condolences)\b|"
    r"\b(?:greetings|well met|good (?:morning|evening|day|afternoon)|hello|farewell|thank you|thanks)\b|\b(?:greet|thank|introduce myself|bow|nod|wave|bid \w+ (?:good|farewell))\b|"
    r"\bask(?:ing)? (?:him |her |them )?for a word\b|\bcatch(?:ing)? (?:his|her|their|\w+['’]s) (?:eye|attention)\b|\b(?:get|go|have) some (?:rest|sleep)\b",
    re.I,
)
_WANTS_MORE = re.compile(
    r"\b(?:let (?:me|us)|may (?:i|we) (?!help|be of|assist)|can you|could you|would you|will you|please|must|have to|need you|trust me|believe|join|stop|don['’]t|do not|put (?:down|away)|lower|hand over|"
    r"give (?:me|us)|sell|buy|pay|price|gold|coins?|reward|instead|unless|or else|calm(?! voice)|peace|weapons?|(?:both|all) (?:sides|of you)|listen to|hear me|convinc\w*|persuad\w*|assur\w*|reassur\w*|sooth\w*|"
    r"charm\w*|flirt\w*|flatter\w*|impress\w*|lie|bluff|pretend\w*|threat\w*|demand\w*|insist\w*|beg\w*|plead\w*|argu\w*|confess|admit|secrets?|password|enter|pass(?:age)?|permission|allow)\b",
    re.I,
)


def wants_nothing(skill: str, action: str) -> bool:
    """“Can I help with anything?” asked a cleric, rolled an 8, and was told to stay out of it. Whoever greets, thanks or offers
    help wants nothing that somebody could refuse."""
    said = action.replace("’", "'")
    return (
        skill.casefold() in {"persuasion", "performance", "insight", "deception", ""}
        and bool(_MEANS_WELL.search(said))
        and not _WANTS_MORE.search(said)
    )


def only_walks_up(skill: str, action: str) -> bool:
    """“I set down my lute and approach Peg, my hand on the hilt”: nobody has said a word yet."""
    return (
        skill.casefold() in {"persuasion", "deception"}
        and not _QUOTED.search(action)
        and not _SPEAKS.search(action)
        and not _WANTS_MORE.search(action)
        and bool(
            re.search(
                r"\b(?:approach|walk (?:up |over )?to|step (?:closer|up|toward)|sit (?:down )?(?:across|beside|next|with)|join \w+ at)\b",
                action,
                re.I,
            )
        )
        and not re.search(
            r"\b(?:smil\w*|hands? (?:up|raised|open)|open hands|gestur\w*|slow\w*|gentl\w*|soft\w*|friendly|unthreatening)\b",
            action,
            re.I,
        )
    )


_LOOKS_FOR = re.compile(
    r"\b(?:eyes|scan\w*|search\w*|look\w*|peer\w*|watch\w*|check\w*)\b[^.!?]{0,40}\bfor (?:any |some |the )?(?:\w+ )?(?:signs?|tracks?|traces?|clues?|movement|footprints|evidence|trouble|danger)\b",
    re.I,
)
_HARD_WORK = re.compile(
    r"\b(?:climb\w*|jump\w*|leap\w*|lift\w*|push\w*|pull\w*|break\w*|force\w*|swim\w*|drag\w*|hold\w* (?:back|up|the door)|wrestl\w*|run|sprint\w*|balanc\w*|tumbl\w*|dodg\w*|roll\w*)\b",
    re.I,
)


def looks_out_for_it(skill: str, action: str) -> bool:
    """“I grip my greataxe, eyes scanning the bridge for tracks”, and the referee wanted strong arms for it."""
    return (
        skill.casefold() in {"athletics", "acrobatics", "sleight of hand", "stealth"}
        and bool(_LOOKS_FOR.search(action))
        and not _HARD_WORK.search(action)
        and not re.search(
            r"\b(?:sneak|creep|hide|unseen|unnoticed|quietly|silently|shadows)", action, re.I
        )
    )
