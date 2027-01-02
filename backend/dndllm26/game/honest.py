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
    r"move (?:on|forward|along|closer|deeper)|make (?:my|our) way|follow (?:the |my |his |her |this |that )?(?:[\w-]+ )?(?:map|directions|instructions)|follow (?:the|this|that) (?:[\w-]+ )?(?:path|road|trail|street|lane|stairs?|steps|corridor|passage|tunnel|river|stream|track)|"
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


_THINGS = (
    r"bed|cot|bunk|mattress|pillow|blanket|table|desk|drawers?|counter|bench|chair|stool|rug|carpet|curtains?|tapestry|painting|mirror|door|window|shutters?|cupboard|wardrobe|closet|cabinet|"
    r"shel(?:f|ves)|bookshel(?:f|ves)|box|crates?|chest|trunk|barrels?|casks?|baskets?|bags?|sacks?|pots?|jars?|urn|hearth|fireplace|stove|oven|cart|wagon|boat|stairs|stairwell|well|trough|log|rock|boulder|"
    r"bush|tree|wall|corner|hatch|cellar|room|alcove|statue|altar|bar|stall|boots?|coat|cloak|hat|glove|pockets?|plate|cup|tankard"
)
# “Look under the bed”: whoever looks in the right place sees what's there. The dice are for those who don't know where.
_RIGHT_THERE = re.compile(
    r"^\W*(?:i |we )?(?:(?:carefully|quickly|quietly|slowly|just|then|kneel(?: down)? and|bend(?: down)? and|go and|crouch and|lean (?:down|over) and) )*"
    r"(?:look|peek|peer|glance|check|reach|feel|see (?:who|what)(?:'s| is))(?: (?:down|up|over|quickly|carefully|inside))?"
    rf" (?:under|underneath|beneath|behind|inside|into|in|through|on top of|on) (?:the |my |his |her |their |that |this |one of the |its )?(?:[\w'’-]+ ){{0,2}}(?:{_THINGS})\b"
    r"(?P<rest>[^.!?;]{0,40})[.!?\s]*$", re.I,
)  # fmt: skip
_ONLY_LOOKS = re.compile(r"^\W*(?:i |we )?(?:look|glance|turn) (?:at|to|toward|towards|up at|back at) (?:the |my )?(?:[\w'’-]+ ?){1,4}[.!?\s]*$", re.I)  # fmt: skip
_IN_SECRET = re.compile(
    r"\b(?:without|unseen|secret\w*|trap\w*|clues?|hidden|sneak\w*|lie|lying|hint|sign of|for )\b",
    re.I,
)


def looks_right_there(skill: str, action: str) -> bool:
    """“Look at Tilly Marrow”, and the dice said that she took it badly. A look costs nothing, and whoever looks under the bed sees what's under it."""
    if skill.casefold() not in {"investigation", "perception", "insight", "persuasion", ""}:
        return False
    if found := _RIGHT_THERE.match(action.replace("’", "'")):
        return not _IN_SECRET.search(found["rest"])
    return bool(_ONLY_LOOKS.match(action)) and not _IN_SECRET.search(action)


def right_there_line(action: str) -> str:
    """For the storyteller, who'd rather keep it for later."""
    if not _RIGHT_THERE.match(action.replace("’", "'")):
        return ""
    return (
        "The hero looks exactly there, so they see what's there: say it plainly in the first two sentences. Whoever or whatever the story has put there is found now, and has something to say "
        "for itself. If nothing was ever there, say what an ordinary place like that has in it. No trap, no sting and no hidden mechanism that wasn't told of before."
    )


_HARMLESS = re.compile(
    r"^(?:i |we |then |finally |just |simply )*(?:\w+ly )?(?:nod|bow|smile|grin|glance|shrug|sigh|wait|pause|wave|blink|frown|wince|chuckle|laugh|swallow|stretch|yawn|sit|stand|kneel|lean (?:back|against)|turn (?:to|back|toward|away)|look (?:at|back|up|down|over|away|toward|from)|"
    r"meet|hold|tuck|pocket|put (?:away|down|on)|adjust|straighten|square|take (?:a|another) (?:\w+ )?(?:breath|sip|seat|step back|bow)|step (?:back|aside|forward)|exit|leave|thank|raise|lower|tip|fold|cross|clear|scratch|rub|stay|remain|keep)\b", re.I,
)  # fmt: skip
_TAIL = re.compile(
    r"^(?:(?:\w+ly )?(?:wondering|planning|thinking|feeling|considering|weighing|pondering|appreciating|acknowledging|asking for strength|holding|keeping|letting|leaving|ready)\b|my (?:eyes|gaze|expression|heart|face|voice|hands?|shoulders|jaw|head|chin|back|grip|next)\b|with (?:a|an|my)\b|without\b|a (?:small|faint|wry|slight)\b|eyes\b)", re.I,
)  # fmt: skip
_AFTER_SOMETHING = re.compile(
    r"\b(?:for any|sign of|signs|clues?|search\w*|listen\w*|scan\w*|watch (?:for|out)|look(?:ing)? for|study\w*|examin\w*|inspect\w*|notice|spot|find|hid(?:e|ing|den)|sneak\w*|steal\w*|unseen|unnoticed|quietly|silently (?:slip|move|creep)\w*|"
    r"convinc\w*|persuad\w*|charm\w*|threat\w*|intimidat\w*|lie|lying|pretend\w*|bluff\w*|trick\w*|calm\w*|sooth\w*|beg\w*|plead\w*|demand\w*|whether (?:he|she|they)|if (?:he|she|they)|hilt|sword|blade|dagger|axe|bow\b(?! my)|weapon|potion|lock)\b", re.I,
)  # fmt: skip


_ONLY_TALKS = re.compile(
    r"^\W*(?:i |we )?(?:go and |go over and )?(?:(?:talk|speak|chat) (?:some more |again |a bit |a little )?(?:to|with)|have a (?:word|chat|talk) with|greet|say hello to|ask(?= [\w.' -]+ (?:some )?more\b)) "
    r"(?:the |my |our |old |this |that )?(?:(?:(?:Mrs|Mr|Dr)\. )?[\w'-]+ ?){1,4}?(?: (?:more|some more|again|a bit more|how (?:he|she|they|it)(?:'s| is| are)(?: doing)?))?[.!\s]*$", re.I,
)  # fmt: skip


def only_talks(skill: str, action: str) -> bool:
    """“Talk to Mrs. Amory”, and a 9 on the die. A conversation that has only begun can't have failed yet."""
    said = action.replace("’", "'")
    return (
        skill.casefold() in {"persuasion", "insight", "investigation", "perception", ""}
        and bool(_ONLY_TALKS.match(said))
        and not _WANTS_MORE.search(said)
        and not re.search(
            r"\b(?:into|for|about (?:a|the) (?:discount|price|favor)|to (?!the\b|my\b|our\b|old\b|[A-Z]))\b",
            re.sub(r"^\W*(?:I |We )?(?:\w+ ){1,4}?(?:to|with) ", "", said),
        )
    )


_INVITES = re.compile(
    r"\b(?:we (?:need|have|ought|should) to (?:talk|speak)|(?:talk|speak) (?:in private|privately|somewhere|elsewhere)|(?:come|walk|go) with me|follow me|this way|(?:can|could|will|would) you (?:please )?(?:help|come|follow)|"
    r"please,? (?:help|come|you have to help)|i need your help|help (?:me|us)|meet me|lead (?:me|us|the way)|sit down|have a seat)\b", re.I,
)  # fmt: skip
_GOES_ALONG = re.compile(
    r"\b(?:lead (?:the way|on)|after you|of course|gladly|very well|all right|agreed|yes|let's (?:go|talk|speak|sit|find)|i(?:'ll| will) (?:come|help|follow|go)|i'm (?:coming|listening)|show me the way|we can (?:talk|speak))\b|"
    r"^\W*(?:i |we )?(?:\w+ly )?(?:follow|go (?:along )?with|accompany) (?:him|her|them|[A-Z])", re.I,
)  # fmt: skip


def goes_along(skill: str, action: str, scene: str) -> bool:
    """“We need to talk in private,” she whispers. “Lead the way,” says the hero, rolls a 4, and she can't trust them yet. Nobody has to be
    talked into what they've just asked for themselves."""
    if skill.casefold() not in {"persuasion", "performance", "insight", ""}:
        return False
    last = " ".join(_QUOTED.findall(scene.replace("’", "'"))[-2:])
    said = action.replace("’", "'")
    return bool(_INVITES.search(last) and _GOES_ALONG.search(said)) and not _WANTS_MORE.search(
        re.sub(r"\breassur\w+", " ", said)
    )


def means_nothing_by_it(skill: str, action: str) -> bool:
    """“I nod to Doctor Cole, then glance back at the library door, wondering if I should check inside”: and the dice said that the
    librarian didn't like it. Whoever nods, sighs and looks over a shoulder hasn't tried anything yet."""
    if skill.casefold() not in {"perception", "insight", "investigation", "persuasion", "performance", "deception", "intimidation", ""}:  # fmt: skip
        return False
    said = action.replace("’", "'").strip()
    said = re.split(r",?\s+(?:wondering|considering|planning|thinking)\b", said)[0]
    if _QUOTED.search(said) or _SPEAKS.search(said) or _AFTER_SOMETHING.search(said):
        return False
    parts = [one.strip(" .!") for one in re.split(r",\s*(?:and |then |but )*|\s+(?:and|then)\s+(?:then )?|;\s*|\.\s+", said)]  # fmt: skip
    parts = [one for one in parts if one]
    return bool(parts) and bool(_HARMLESS.match(parts[0])) and all(_HARMLESS.match(one) or _TAIL.match(one) for one in parts)  # fmt: skip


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
