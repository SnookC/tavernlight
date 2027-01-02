from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

MAX_DM_CHARS = 3_000
MAX_DM_WORDS = 260

_PLACEHOLDER_CHOICES = (
    "a concise action",
    "another concise action",
    "specific playable action",
    "the player can take",
    "option 1",
    "option 2",
    "option 3",
    "insert action",
    "player action here",
    "next move",
    "next step",
)
_PLACEHOLDER_TEXT = (
    "short current location",
    "current immediate objective",
    "one sentence scene summary",
    "specific scene summary",
    "location here",
    "objective here",
)


def strip_dm_meta_output(text: str) -> str:
    clean = text.strip()
    # Only a preface, "Here is a possible opening:", with the whole scene in quotation marks after it.
    # Somebody in the scene who says "This is the finest piece!" isn't one: that used to cost the
    # player everything but the words between two lines of speech.
    quoted = re.match(
        r"""\s*(?:\w+[,!.]\s*)?(?:here(?:'s| is)|this is|a possible|possible first|first dm message)"""
        r"""[^"“”\n]{0,120}\s*["“](?P<body>[^“”]+)["”]\s*(?:this message|the message|it establishes|$)""",
        clean,
        flags=re.IGNORECASE,
    )
    if quoted and len(quoted.group("body").split()) > 20:
        clean = quoted.group("body").strip()
    clean = re.sub(
        r"^\s*(?:here(?:'s| is)|this is|a possible|possible)\b(?=[^:]*\b(?:scene|message|opening|response|"
        r"reply|narration|version|draft|continuation|next|dm|gm|story|text)\b)[^:.!?\"“”\n]*:\s*",
        "",
        clean,
        flags=re.IGNORECASE,
    )
    clean = re.split(
        r"\n?\s*(?:this message establishes|the message establishes|it establishes the (?:scene|setting|tone))\b",
        clean,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return clean.strip()


_KEEN = re.compile(
    r"\b(?P<your>Y|y)our (?:keen|sharp|trained|heightened|experienced) (?:senses|eyes|ears|eye|ear)(?:,? however,?)? "
    r"(?:(?:quickly|immediately|also|soon) )?(?P<does>detect|notice|spot|catch|pick(?= up\b| out\b)|find|sense|see|hear)s?\b"
)


def plainly_noticed(text: str) -> str:
    """ "Your keen senses detect a pouch": you notice a pouch. Every hero of this storyteller has keen senses."""

    def said(found: re.Match[str]) -> str:
        does = found["does"]
        return f"{'Y' if found['your'] == 'Y' else 'y'}ou {'notice' if does in ('detect', 'sense') else does}"

    return once_is_enough(_KEEN.sub(said, text))


# "System: you gain Inspiration": the game says that, when it's so, and the storyteller has only seen it say so.
_THE_GAMES_OWN = re.compile(
    r"(?:^|(?<=\n))[ \t]*[\[(*]*(?:system|roll|dice|game|note|encounter check|check)[\])*]*\s*:[^\n]*(?:\n|$)|"
    r"(?:(?<=[.!?”\"])[ \t]+)System: [^\n]*?(?:[.!?](?=\s|$)|$)", re.I,
)  # fmt: skip
# "You can:", and then three lines with dashes: the buttons under the scene are there for that.
_A_LIST_OF_MOVES = re.compile(
    r"\n\s*(?:(?:you|[A-Z][\w'’-]+) (?:can|could|may|might)(?: now)?(?: [\w ]{1,24})?|[^\n:“”\"]{0,70}\b(?:options?|choices|proceed|do next|next move)\b[^\n:“”\"]{0,40})"
    r"\s*:\s*\n\s*(?:[-*•–]|\d+[.)])\s.*\Z", re.I | re.S,
)  # fmt: skip
# 'Nessa Underhill: "Good timing."' is how a play is written down.
_LIKE_A_PLAY = re.compile(
    r"(?:(?<=\n)|(?<=[.!?”\"] )|^)(?P<who>[A-Z][\w'’-]+(?: [A-Z][\w'’-]+){0,2}): (?=[\"“])"
)


def trim_dm_text(text: str) -> str:
    clean = "\n".join(line.strip() for line in text.replace("\r\n", "\n").splitlines())
    clean = re.sub(r"(?m)^(?:-{3,}|\*{3,}|_{3,}|(?:\* ){2,}\*)$", "", clean)
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    clean = strip_dm_meta_output(clean)
    clean = _LIKE_A_PLAY.sub(r"\g<who> says, ", clean)
    clean = re.split(
        r"\n\s*(?:(?:you have )?the following options|choices|options|what do you do)(?:\s+are)?\s*:.*",
        clean,
        maxsplit=1,
        flags=re.IGNORECASE | re.DOTALL,
    )[0].strip()
    clean = _A_LIST_OF_MOVES.sub("", _THE_GAMES_OWN.sub("", clean)).strip()
    clean = re.sub(r"\n{3,}", "\n\n", clean)
    words = clean.split()
    if len(words) > MAX_DM_WORDS:
        clean = " ".join(words[:MAX_DM_WORDS]).rstrip()
    if len(clean) > MAX_DM_CHARS:
        candidate = clean[:MAX_DM_CHARS]
        sentence = max(candidate.rfind(". "), candidate.rfind("! "), candidate.rfind("? "))
        clean = (
            candidate[: sentence + 1]
            if sentence > MAX_DM_CHARS // 2
            else candidate.rsplit(" ", 1)[0]
        ).rstrip()
    # Small local models often stop halfway through a numbered list or sentence.
    # Keep the last complete sentence when enough useful prose precedes it.
    if clean and clean[-1] not in '.!?"”':
        endings = [clean.rfind(mark) for mark in (". ", "! ", "? ", '."', '!"', '?"')]
        boundary = max(endings)
        if boundary >= max(80, len(clean) // 2):
            clean = clean[: boundary + 1].rstrip()
    return clean


_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“])|(?<=[.!?][\"”])\s+(?=[A-Z\"“])")
_DECIDES = re.compile(
    r"\byou (?:\w+ly |then |finally |now )?(?:decide|choose|resolve|opt|make up your mind|"
    r"set your mind|settle on|determine) (?:to|on|that)\b|"
    r"\byou (?:\w+ly )?(?:nod|agree|accept|shake your head|shrug)\b(?! at)|"
    r"\byou (?:\w+ly )?(?:consider|weigh|ponder|contemplate|mull over) (?:your|the|all your) (?:options|choices|next|possibilities)\b|"
    r"\byou (?:realize|realise|know|understand) (?:that )?you(?:'ll)? (?:need|must|should|have) to\b", re.I,
)  # fmt: skip
_NODS_AND = re.compile(
    r"^You (?:\w+ly )?(?:nod|agree|accept|shake your head|shrug)\b[^.!?\"“”]{0,70}?,? (?:and|as|while|but) (?=[A-Z][\w'’-]+ )"
)
# "The boat leaves with the tide if you accept": nobody has decided anything.
_UP_TO_YOU = re.compile(
    r"\b(?:if|whether|unless|until|till|should|once|before|in case|as soon as|the moment|for)\s+$",
    re.I,
)
_COMMITS = re.compile(r"\b(pay|give|hand over|sell|buy|sign|promis|swear|vow|agree|accept|join|lend|trade)\w*", re.I)  # fmt: skip
_SMALL = frozenset(
    "with that this from your into about some them they then there what have will just".split()
)
_STILL_ON = re.compile(r"^(?:As|While) you (?:\w+ly )?(?:continue|keep|go on)\b", re.I)
_THINKING = re.compile(r"\b(?:consider|weigh|ponder|contemplate|mull)", re.I)
_THINKS = re.compile(
    r"\b(?:plan\w*|think\w*|consider\w*|ponder\w*|weigh\w*|mull\w*|reflect\w*|take stock|catch (?:my|your) breath|"
    r"(?:my|your) (?:options|choices|next (?:move|step)))\b", re.I,
)  # fmt: skip
# "As you ponder your next move, Harrow comes over": Harrow comes over all the same.
_FIRST_YOU = re.compile(r"^(?:As|While|When|After|Once) you\b[^,.!?\"“”]*,\s+(?=\S+(?: \S+){2})(?!you\b)", re.I)  # fmt: skip
_THEN_YOU = re.compile(
    r"(?<=\w),?\s+(?:as|when|while|after)\s+(?:(?:he|she|they|it|[A-Z][\w'’-]+)\s+(?:sees?|watch(?:es)?|notices?)\s+)?"
    r"you\b[^.!?\"“”]*(?=[.!?]$)"
)  # fmt: skip
# "Satisfied, you slip away unnoticed": leaving is the player's to say.
_GOES_OFF = re.compile(
    r"\byou (?:\w+ly )?(?:slip|sneak|creep|steal|melt|back|hurry|walk|head|run|turn|retreat|withdraw|"
    r"make your way|leave|return)\b(?: \w+){0,2}? (?:away|off|back|home|unnoticed|unseen|the way you came)\b"
    r"|\byou (?:leave|exit) (?:the|his|her|their|this) [\w' ]{1,30} and (?:return|head|go|walk|make)\b"
    r"|\byou (?:\w+ly )?leave [\w' ]{1,30} behind\b"
    r"|\byou (?:\w+ly )?(?:leave|exit) (?:the|his|her|their|this) [\w' ]{1,30}(?:[,.]|$)"
    r"|\byou (?:[^.!?\"“”]{0,60}? and )?(?:\w+ly )?(?:hurry|walk|head|run|slip|step|stride|rush|dash|push) out\b"
    r"|^as you (?:\w+ly )?(?:leave|walk away|step (?:away|out|back)|head (?:off|out|back)|make your way|"
    r"turn (?:away|to leave))\b|\byou (?:[^.!?]{0,40}? and )?turn to (?:leave|go)\b",
    re.I,
)  # fmt: skip
_WANTS_OFF = re.compile(
    r"\b(?:leav\w*|away|back|return\w*|escap\w*|flee\w*|run|home|retreat\w*|withdraw\w*|slip|head|go|"
    r"then|until|off)\b", re.I,
)  # fmt: skip
# "With your arms full, you head towards the eastern stalls": where to go next is the player's.
_HEADS_FOR = re.compile(
    r"\byou (?:[^.!?]{1,40}? and )?(?:\w+ly )?(?:start to |begin to |turn and |then )?(?:head|walk|stroll|wander|set (?:off|out)|"
    r"make your way|move on|continue|proceed) (?:on |over |off |back )?(?:towards?|to|into|for)\b"
    r"(?P<where>[^.!?]{0,50})", re.I,
)  # fmt: skip
_ANYWHERE = re.compile(
    r"\b(?:leav\w*|explor\w*|look (?:for|around)|search\w*|find|follow\w*|travel\w*|wander\w*|escap\w*|"
    r"flee|run|lead|somewhere|anywhere|(?<!ask )(?<!asking )around|onward|on)\b", re.I,
)  # fmt: skip
# "You ask about the cheapest item he has": the player just wrote that.
_RETELLS = re.compile(
    r"^(?:as |when )?you (?:\w+ly )?(?:ask|inquire|enquire|explain|repeat|mention|offer|tell (?:him|her|them))\b",
    re.I,
)
_SAYS = (
    r"you (?:\w+ly )?(?:say|ask|reply|call|shout|whisper|murmur|answer|begin|respond|add|mutter|"
    r"retort|snap back|fire back|scoff|object|protest|quip|remark|comment|observe|admit|concede|confess|repeat|"
    r"chuckle|laugh|grin|smirk|interject|cut in|point out|remind (?:him|her|them)|deadpan|growl|snarl|spit|"
    r"offer|venture|announce|declare|explain|inquire|exclaim|continue|assure|promise|confirm|insist|"
    r"state|agree|counter|shoot back|urge|probe|prompt|plead|joke|tease|demand|greet (?:him|her|them)|warn (?:him|her|them)|order|command|hiss|"
    r"press(?! (?:the|a|an|your|on|against|into|down))|tell (?:him|her|them))\b"
)
_QUOTE = r"[\"“][^\"“”]*[\"”]"
_HERO_SPEAKS = re.compile(
    rf"(?P<before>{_QUOTE})\s*{_SAYS}[^.!?\"“”]*(?:[.!?]|(?=[\"“]))"
    rf"(?P<after>\s*{_QUOTE})?"
    rf"|(?:(?<=[.!?\"”]\s)|^)[^.!?\"“”]*\b(?:{_SAYS}|you\b[^.!?\"“”]{{1,70}}?,? (?:saying|speaking|whispering|murmuring|asking|calling out)\b)"
    rf"[^.!?\"“”]*[,:]\s*(?P<quote>{_QUOTE})",
    re.I | re.M,
)


_TALKS = re.compile(
    r"\b(?:ask|tell|offer|say|greet|thank|warn|propos|suggest|explain|invit|promis|beg|plead|demand|order|call|shout|"
    r"answer|repl(?:y|ies)|apologi[sz]|persuad|convinc|talk|speak|inform|mention|compliment|insult|threaten|negotiat|haggl|"
    r"barter|jok|introduc|confess|admit|accus|comfort)(?:e|s|es|ing)?\b",
    re.I,
)


_LITTLE = frozenset(
    "the and but for you your she her his him their our are was were can could may might would should those these please "
    "any all not".split()
)


def _spoken_by_player(quote: str, action: str) -> bool:
    words = re.findall(r"[a-z']+", quote.casefold())
    said = set(re.findall(r"[a-z']+", action.casefold()))
    if words and sum(word in said for word in words) / len(words) >= 0.6:
        return True
    # "Offer the old woman help with her eggs" → "Old Berta, might I help you with those eggs?": the player chose to
    # say that, and somebody has to find the words.
    if not _TALKS.search(action):
        return False
    mine = {word[:4] for word in words if len(word) > 2 and word not in _SMALL | _LITTLE}
    move = {word[:4] for word in said}
    if any(word[:4] not in move for word in _COMMITS.findall(quote.casefold())):
        return False
    if set(re.findall(r"\d+", quote)) - set(re.findall(r"\d+", action)):
        return False
    return len(mine & move) >= max(2, len(mine) / 2)


# "Elara: Offers 15 gold pieces for the herbs": the model's own notes under the scene.
_NOTE_TO_SELF = re.compile(r"^[A-Z][\w'’ -]{1,40}: [A-Z]?[a-z]+s\b[^\"“]*$")


def _just_arrived(sentence: str, action: str) -> bool:
    """ "You leave the bazaar", when the move was to go to the bazaar."""
    left = re.search(r"\byou (?:\w+ly )?(?:leave|exit) (?:\w+ )?([\w' ]{1,30})", sentence, re.I)
    went = " ".join(re.findall(r"\b(?:to|into|at|in|inside) ([^.!?,;\"“”]{1,40})", action, re.I))
    if left is None or not went:
        return False
    return bool(
        set(re.findall(r"[a-z]{4,}", left[1].casefold()))
        & set(re.findall(r"[a-z]{4,}", went.casefold()))
    )


def _wants_off(action: str) -> bool:
    """The move ends with going somewhere, and not with a question to somebody."""
    plain = action.strip()
    return not plain.endswith("?") and bool(_WANTS_OFF.search(_SENTENCE.split(plain)[-1]))


_GOES_BACK = re.compile(
    r"\byou (?:[^.!?]{1,40}? and )?(?:\w+ly )?(?:return|go back|head back|hurry back|walk back|make your way back)"
    r"(?: \w+ly)? to (?P<where>[^.!?,]{3,40}?)(?= (?:with|and|to|where|as|in)\b|[.,!?]|$)", re.I,
)  # fmt: skip
_COMING_BACK = re.compile(
    r"\b(?:back|return\w*|home|bring|take (?:it|them|him|her)|tell|report|show|deliver|go to|leave)\b",
    re.I,
)


def _goes_elsewhere(sentence: str, action: str) -> bool:
    """The hero sets off for somewhere the move said nothing about."""
    back = _GOES_BACK.search(re.sub(r"[\"“][^\"“”]*[\"”]", " ", sentence))
    if back and not _COMING_BACK.search(
        action
    ):  # "look for boots": found, but nobody went to Isolde
        there = set(re.findall(r"[a-z]{4,}", back["where"].casefold())) - {"your", "with", "that"}
        if there and not there & set(re.findall(r"[a-z]{4,}", action.casefold())):
            return True
    found = _HEADS_FOR.search(re.sub(r"[\"“][^\"“”]*[\"”]", " ", sentence))
    # "I find Marta Quill": found, and that's all the finding there was.
    if not found or _ANYWHERE.search(re.sub(r"\b[Ff]ind (?=[A-Z])", " ", action)):
        return False
    where = set(re.findall(r"[a-z]{4,}", found["where"].casefold())) - {"your", "with", "that"}
    return bool(where) and not where & set(re.findall(r"[a-z]{4,}", action.casefold()))


_GETS_TO = re.compile(
    r"^(?:As|When|Once) you (?:\w+ly )?(?:approach|near|reach|enter|arrive at|step into|draw near(?: to)?|come to)"
    r" (?:the |a |an )?(?P<where>[^,.!?]{3,40})", re.I,
)  # fmt: skip
_LEAVES = re.compile(
    r"^(?:As|When|Once|After) you (?:\w+ly )?(?:leave|leaving|exit|step out of|walk away from|depart from) (?:the |his |her |their )?"
    r"[\w'’ ]{3,40},", re.I,
)  # fmt: skip
_MOVES = re.compile(
    r"\b(?:go|goes|going|walk|head|travel|ride|sail|row|enter|return|climb|follow|sneak|visit|cross|back|leave|"
    r"run|set|come|find|look|search|explore|wander|continue|onward|way|carry|bring|take (?:it|them|him|her|me|us)|to the)\b",
    re.I,
)  # fmt: skip


def _is_taken_elsewhere(sentence: str, action: str) -> bool:
    """ "As you approach the river, you see...", when the move was to say yes to a job."""
    from dndllm26.game.places import is_a_place

    found, leaves = _GETS_TO.search(sentence), _LEAVES.search(sentence)
    # "Where do I find him?" goes nowhere yet.
    does = " ".join(one for one in _SENTENCE.split(action) if not one.rstrip("\"”' ").endswith("?"))
    if not (found or leaves) or _MOVES.search(does):
        return False
    if leaves:
        return True
    if not is_a_place(found["where"]):
        return False
    where = set(re.findall(r"[a-z]{4,}", found["where"].casefold()))
    return not where & set(re.findall(r"[a-z]{4,}", action.casefold()))


_PASSES_TIME = re.compile(
    r"\b(?:wait\w*|sleep\w*|rest\w*|until|till|dawn|sunrise|morning|noon|afternoon|dusk|sunset|evening|night\w*|"
    r"midnight|dark|hours?|days?|weeks?|later|travel\w*|ride|sail\w*|journey|road|march|walk to|go to|head|"
    r"return\w*|watch|camp|leave|set (?:off|out)|follow\w*)\b", re.I,
)  # fmt: skip
_BY_NIGHT = re.compile(
    r"\bmoon(?:light|lit|beams?)\b|\bstarlight\b|\bnight (?:air|sky|breeze)\b|\bstars (?:above|overhead|twinkle|shine|glitter)",
    re.I,
)
_AT_DAWN = re.compile(
    r"\bsun ?rise\b|\bsun (?:continues to |begins to |starts to |is (?:just )?)?ris(?:e|es|ing)\b|\brising sun\b|"
    r"\bmorning (?:sun|light|air|mist|market|breeze|dew|bustle)\b|\b(?:dawn|day) (?:breaks|is breaking)\b", re.I,
)  # fmt: skip
_AT_DUSK = re.compile(
    r"\bsunset\b|\bsetting sun\b|\bsun (?:begins to |starts to )?(?:dips?|sinks?|sets?)\b|"
    r"\bfading light of (?:the )?day\b|\blast light of (?:the )?day\b", re.I,
)  # fmt: skip
_CANT_BE = {
    "dawn": (_AT_DUSK,), "morning": (_BY_NIGHT, _AT_DUSK), "afternoon": (_BY_NIGHT, _AT_DAWN),
    "evening": (_AT_DAWN,), "night": (_AT_DAWN,),
}  # fmt: skip


# "Moonlit Wonders", the shop: a name says nothing of the hour.
_A_NAME = re.compile(r"(?<=[a-z,] )(?:[A-Z][\w'’]+(?: (?=[A-Z])|\b))+")


def in_its_time(text: str, action: str, clock: str) -> str:
    """The scene without a sunrise in the afternoon: scenery that isn't what the clock says. Left alone
    when the move takes time itself."""
    wrong = _CANT_BE.get(clock.rpartition(", ")[2].strip().casefold(), ())
    if not wrong or _PASSES_TIME.search(action):
        return text
    kept, spoken = [], False
    for paragraph in text.split("\n"):
        lines = []
        for one in _SENTENCE.split(paragraph):
            talk = spoken or bool(re.search(r"[\"“”]", one))
            for mark in re.findall(r"[\"“”]", one):
                spoken = {"“": True, "”": False}.get(mark, not spoken)
            if talk or not any(each.search(_A_NAME.sub(" ", one)) for each in wrong):
                lines.append(one)
        kept.append(" ".join(lines))
    told = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return told if len(told) >= max(40, len(text) // 3) else text


# Endings that say nothing: "the map and your ally await your next move".
_STOCK_END = re.compile(
    r"\bawait(?:s|ing)? (?:your|the)\b|\byour next (?:move|step|action|decision)\b|\bwhat (?:will|do|would) you (?:like to )?do\b|"
    r"\b(?:stand|stands|are|is) (?:now )?ready to (?:delve|embark|face|begin|uncover|explore|take)\b|"
    r"\b(?:the )?(?:mystery|adventure|story|night|intrigue) (?:only )?(?:deepens|awaits|continues|unfolds|begins)\b|"
    r"\breminder of (?:the|what|how|your)\b|\b(?:mystery|mysteries|secrets?|dangers?|challenges?) (?:that|which) "
    r"(?:lies?|awaits?|holds?)\b|\bsecrets (?:it|they|this place|he|she) (?:holds?|keeps?|hides?)\b|"
    r"\blies ahead\b|\bwhatever (?:comes|lies|may come)\b|\bonly time will tell\b|\bthe choice is yours\b|\bsetting the stage for\b|"
    r"\b(?:you )?(?:can't|cannot) (?:help but|shake) (?:wonder|feel|the feeling)\b|"
    r"\b(?:a|an?|the) (?:\w+ )?(?:sense|surge|wave|mix|feeling) of (?:\w+ and )?(?:accomplishment|satisfaction|relief|"
    r"purpose|excitement|anticipation|contentment|determination|achievement|pride|hope)\b|"
    r"\bthe air (?:is|feels|grows|hangs|seems) (?:thick|heavy|charged|alive) with (?:the |a |an )?(?:\w+ )?"
    r"(?:secrets?|tension|weight|anticipation|expectation|unease|suspicion|uncertainty|mystery|possibilit\w+|"
    r"promise|intrigue|agendas?|emotions?|energy)\b|"
    r"\b(?:he|she|they|someone|somebody) (?:might|may|could|must) know (?:something|more)\b|"
    r"\bwaiting (?:for you )?to (?:be )?(?:uncover|discover|reveal|explor|unravel)\w*\b|"
    r"\byou (?:now|finally|at last) (?:know|understand|have) (?:the (?:culprit|truth|answer|cause)|"
    r"a (?:clearer|better|clear) (?:picture|idea|understanding|sense))\b|"
    r"\b(?:waiting|waits?|looks? (?:expectantly )?at you) for (?:your|you to) (?:\w+ )?(?:decision|answer|response|reply|decide|answer|respond|reply)\b|"
    r"\ba place of (?:mystery|mysteries|danger|secrets)\b|"
    r"\bas you continue your (?:investigation|search|journey|quest|work|exploration)\b|"
    r"\b(?:might|may|could) (?:still )?hold (?:more |further |some )?(?:clues?|answers?|secrets?)\b|"
    r"\byou(?: now)? have (?:the|a|an) (?:\w+ )?(?:chance|opportunity) to\b|"
    r"\b(?:secrets?|truth|answers?|clues?) (?:\w+ )?(?:remains?|stays?) (?:\w+ )?(?:hidden|elusive|buried|unknown|out of reach|a mystery|locked|sealed|unspoken|untold)\b|"
    r"\b(?:secrets?|questions?|mystery|mysteries) (?:still )?lingers?\b|\bpaves? the way (?:for|to)\b|\bweight of (?:your|the) (?:search|task|quest|mystery)\b|"
    r"\byou have no (?:more|further|other|new) (?:clues|leads)\b|\bmystery (?:still )?(?:remains|is) (?:still )?unsolved\b|\b(?:more|new) questions than answers\b|\b(?:offers?|yields?|gives?|provides?|reveals?|holds?) (?:you )?(?:no|nothing) (?:further|more|new|additional)\b|"
    r"^the (?:tension|atmosphere|mood|air|silence)\b[^.!?,]{0,50}\b(?:palpable|tense|thick|heavy|charged|unsettling|electric|oppressive)\b(?! (?:with|from|of)\b)[^.!?,]{0,40}[.!?]$|"
    r"\b(?:step|steps) closer to\b|\ba clearer path\b|\bwhat (?:your|the) next \w+ (?:might|may|will) bring\b", re.I,
)  # fmt: skip
# "What will you do? Will you fight the undead, help the sergeant, or hold the crack?": that's the player's to ask.
_ASKS_YOU = re.compile(
    r"\byou (?:have to|must|need to|will have to|should) (?:now )?(?:decide|choose|consider|find another|look for another|determine)\b|\bthe (?:path|choice|road|way) (?:that )?you (?:take|choose|make)\b|"
    r"\b(?:choice|decision) is yours\b|"
    r"^(?:(?:so|now|and),? )?(?:what|how|which|where) (?:will|do|would|are|should|can) you\b[^\"“”]*\?$|"
    r"^(?:(?:so|now|or),? )?(?:will|do|would|should|can|are) you\b[^\"“”]*\?$", re.I,
)  # fmt: skip
_LEFT_TO_WONDER = re.compile(
    r",? (?:leaving|and leaves?) you(?: both| all| two| and [A-Z][\w'’-]+)? (?:to (?:wonder|ponder|decide|question|contemplate|consider|reflect|process)|"
    r"with (?:a sense|more questions|no answers|nothing but|an? (?:uneasy|unsettling|strange|lingering|newfound)))"
    r"[^.!?\"“”]*(?=[.!?])", re.I,
)  # fmt: skip


# "She shakes her head, her concern evident": shaking her head said it.
_SAYS_IT_TWICE = re.compile(
    r",(?: and)? (?:the|his|her|their|its) (?:[\w'’-]+ ){1,5}?(?:(?:is|are|now|still|almost|quite|all too) )?(?:palpable|evident|clear|plain|obvious|apparent|unmistakable)"
    r"(?: (?:in|on) (?:his|her|their|the) [\w'’-]+(?: [\w'’-]+)?)?(?=[.!?])", re.I,
)  # fmt: skip


def once_is_enough(text: str) -> str:
    """The scene without the tags that only name what the sentence has just shown. Nothing that is said aloud is touched."""
    parts = re.split(r"([\"“][^\"“”]*[\"”])", text)
    return "".join(one if at % 2 else _SAYS_IT_TWICE.sub("", one) for at, one in enumerate(parts))


def without_stock_endings(text: str) -> str:
    """The scene without the sentences at its end that only say that it has ended."""
    told = _LEFT_TO_WONDER.sub("", text)
    while True:
        cut = max((found.start() for found in _SENTENCE.finditer(told)), default=-1)
        last = told[cut:].strip() if cut > 0 else ""
        if not last or re.search(r"[\"“”]", last) or not (_STOCK_END.search(last) or _ASKS_YOU.search(last)):  # fmt: skip
            break
        if cut < 60:
            break
        told = told[:cut].rstrip()
    return told if len(told) >= min(60, max(25, len(text) // 3)) else text


_FOLK = "human|elf|dwarf|halfling|gnome|orc|goliath|tiefling|dragonborn|aasimar|half-elf|half-orc"
_CALLED = re.compile(
    rf"(?P<before>,\s*(?:little |young |old )?)(?P<folk>{_FOLK})(?=[?!.,\"”])", re.I
)


def called_rightly(text: str, ancestry: str) -> str:
    """ "What do you want, human?" said to a halfling."""
    folk = ancestry.strip().casefold()
    if not folk:
        return text

    def rightly(quote: re.Match[str]) -> str:
        return _CALLED.sub(
            lambda found: found.group(0) if found["folk"].casefold() in folk
            else found["before"] + folk, quote.group(0),
        )  # fmt: skip

    return re.sub(_QUOTE, rightly, text)


_BARE_QUOTE = re.compile(rf"^\s*{_QUOTE}\s*$")
_YOU_THEN_SPEAK = re.compile(
    r"\byou\b[^\"“.!?]*\b(?:offer|suggest|propose|ask|reply|respond|counter|say|press on|venture|answer|"
    rf"continue|add|agree|explain)\b[^\"“.!?]*[.,:]?\s*(?P<quote>{_QUOTE})", re.I,
)  # fmt: skip


_SPEAK_THEN_YOU = re.compile(
    rf"^\s*(?P<quote>{_QUOTE})\s*{_SAYS}|"
    # Whatever the verb is: '"I don't take bribes," you shoot at her.'
    r"^\s*(?P<any>[\"“][^\"“”]*[,?!—-][\"”])\s*you (?:\w+ly )?(?!hear|see|notice|find|feel|recogni[sz]e|watch|know|"
    r"reali[sz]e|understand|think|remember|can|could|are|were|have|had)\w+", re.I,
)  # fmt: skip


# "she wontheses4552": now and then a local model stumbles over its own tongue.
_STUMBLES = re.compile(r"\b(?=[a-z\d]*[a-z]{4})[a-z]+\d{2,}[a-z\d]*\b|\ufffd|<\|[a-z_]+\|>", re.I)


def before_a_stumble(text: str) -> str:
    """The scene up to the sentence that falls to pieces."""
    found = _STUMBLES.search(text)
    if not found:
        return text
    start = max(
        text.rfind("\n", 0, found.start()),
        *(one.start() for one in _SENTENCE.finditer(text[: found.start()])),
        0,
    )
    before = text[:start].rstrip()
    # Not in the middle of what somebody says.
    if before.count("“") > before.count("”"):
        before = before[: before.rfind("“")].rstrip()
    if len(before) >= 80:
        return before
    after = _SENTENCE.split(text[found.end() :], maxsplit=1)
    return f"{before} {after[1]}".strip() if len(after) > 1 else text


def _same_question(quote: str, action: str) -> bool:
    asked = [
        {
            word for word in re.findall(r"[a-z]+", sentence.casefold())
            if word in {"who", "what", "where", "why", "when", "how"}
        }
        for sentence in re.findall(r"[^.!?]*\?", quote)
    ]  # fmt: skip
    meant = {
        word for sentence in re.findall(r"[^.!?]*\?", action)
        for word in re.findall(r"[a-z]+", sentence.casefold())
    }  # fmt: skip
    return bool(asked) and bool(asked[-1] & meant)


_SOMEBODY_SAYS = re.compile(
    r"\b(?:he|she|they|[A-Z][a-z]+)\b[^.!?\"“”]{0,30}\b\w+s\b|\b(?:says|asks|replies|answers) \w+"
)


def _led_quote(led: re.Match[str]) -> str:
    return str(led.groupdict().get("quote") or led.groupdict().get("any") or "")


# "I'll see what I can do. But for now, eat and stay dry.", after what the miners ask, and nobody says it.
_A_PROMISE = re.compile(
    r"^[\"“](?:I['’]ll|I will|I can|Let me|Don['’]t worry|Leave (?:it|that) to me|Of course|Very well)\b",
    re.I,
)


def _promised_for_the_hero(paragraphs: list[str], action: str) -> bool:
    last = paragraphs[-1].strip()
    return bool(
        len(paragraphs) > 2 and _BARE_QUOTE.match(last) and _A_PROMISE.match(last)
        and re.search(r"\byou(?:'ll|r)?\b|\b(?:we need|help|please)\b", " ".join(re.findall(_QUOTE, paragraphs[-2])), re.I)
        and not _spoken_by_player(last, action)
    )  # fmt: skip


# 'You shake your head. "I don't have anything, but I heard of the mill from Finnick."'
_A_GESTURE_THEN_WORDS = re.compile(
    rf"(?<=[.!?\"”]) (?P<you>You (?:\w+ly )?(?:shake|nod|hesitate|shrug|sigh|smile|pause|swallow|take|clear|meet|think|look|"
    rf"blush|grin|raise|spread|lower|straighten|bow|step|frown|explain)\b[^.!?\"“”]{{0,90}}[.!?,:]) ?(?P<quote>{_QUOTE})"
)
_OF_ONESELF = re.compile(
    r"^[\"“](?:(?:no|yes|well|oh|aye|sorry|yeah),? )?(?:I|I'm|I've|I'll|I'd|My|We|We're|We've)\b",
    re.I,
)
_SAID_BY_ANOTHER = re.compile(
    r"^\s*(?:(?:he|she|they)\b|(?:the |an? )?[\w'’-]+(?: [\w'’-]+){0,2} (?:says?|asks?|replies|answers?|adds|mutters|whispers|"
    r"calls|murmurs|growls|warns|explains)\b|(?:says|asks|replies|answers|adds|mutters|whispers|calls|murmurs|growls) )",
    re.I,
)


def _before_the_heros_answer(text: str, action: str) -> str:
    """The scene up to where the GM makes the hero speak of themselves, whom nobody had asked to."""
    for found in _A_GESTURE_THEN_WORDS.finditer(text):
        quote = found["quote"]
        plain = quote.replace("’", "'")
        if not _OF_ONESELF.match(plain) or re.search(r"\byou(?:r|'\w+)?\b", plain, re.I):
            continue  # "I can take you there": that's said to the hero
        if _SAID_BY_ANOTHER.match(text[found.end() :]) or _spoken_by_player(quote, action):
            continue
        kept = text[: found.start()].strip()
        if len(kept) >= 120:
            return kept
    return text


def stop_where_the_hero_speaks(text: str, action: str) -> str:
    """Some scenes run on into a whole conversation, the hero's half included. What the hero says is
    the player's, so the scene ends where they would answer."""
    text = _before_the_heros_answer(text, action)
    # “No one knows where she is.” “Do they know more?” “Probably,” Maris says: three lines, and the second is the hero's.
    apart = re.sub(r"(?<=”) +(?=“)|(?<=[.!?,]\") +(?=\"[A-Z])", "\n\n", text)
    paragraphs = [one for one in apart.split("\n") if one.strip()]
    if paragraphs and _promised_for_the_hero(paragraphs, action):
        paragraphs = paragraphs[:-1]
        text = "\n\n".join(paragraphs)
    for number, one in enumerate(paragraphs[1:], start=1):
        before = paragraphs[number - 1]
        if not re.search(_QUOTE, before):
            continue
        after = paragraphs[number + 1] if number + 1 < len(paragraphs) else ""
        led = _YOU_THEN_SPEAK.search(one) or _SPEAK_THEN_YOU.match(one)
        quote = _led_quote(led) if led else one if _BARE_QUOTE.match(one) else ""
        rest = one[led.end() :] if led else ""
        # '"You have the receipt?" you ask. "Then show me the ledger!"': the second half is new.
        more = [] if _SOMEBODY_SAYS.search(rest) else re.findall(_QUOTE, rest)
        if not quote or all(_spoken_by_player(each, action) for each in (quote, *more)):
            continue
        if _same_question(" ".join(re.findall(_QUOTE, one)) or quote, action):
            continue  # "Who gave you this?", in the GM's words: the answer to it comes next
        names = set(re.findall(r"\b[A-Z][a-z]{2,}", re.sub(_QUOTE, " ", before)))
        answers = re.search(
            rf"{_QUOTE}[^\"“]*\b(?:he|she|they|[A-Z][a-z]+) \w+s\b", after
        ) or re.search(
            r"\b(?:he|she|they|[A-Z][a-z]+) (?:\w+ )?(?:nods?|replies|gestures?|shakes?|answers?|shrugs?)\b",
            after,
        )
        if led or "?" in quote or any(name in quote for name in names) or answers:
            kept = "\n\n".join(paragraphs[:number]).strip()
            return kept if len(kept) >= 120 else text
    return text


# "You accept his offer and hand over the map", when the player only asked what it's worth.
_SETTLES = re.compile(
    r"\byou (?:[^.!?\"“”]{0,40}? and )?(?:\w+ly )?(?:accept (?:the|his|her|their|this|it)|"
    r"agree to (?:the|his|her|their|this|sell|buy|pay|help|take|work|join)|"
    r"take (?:him|her|them) up on|take (?:his|her|their|the) (?:offer|deal|job)|shake (?:hands )?on|"
    r"strike (?:a|the) deal|sell (?:him|her|them|the|your|it)|"
    r"hand (?:over |him |her |them )*(?:the|your) (?!coins?\b|gold\b|silver\b|money\b|purse\b)[^.!?\"“”]{1,60}?"
    r"\b(?:counts? out|pays?|the coins))\b|\bin exchange for the \w+ (?:gold|silver)\b",
    re.I,
)  # fmt: skip
_AGREED = re.compile(
    r"\b(?:sell|accept|agreed?|deal|take|yes|yeah|yep|aye|sure|ok|okay|fine|done|buy|trade|give|hand|sign|"
    r"shake|hire|pay|swap|exchange|it is|it's yours|all ?right|gladly|of course|join|swear|promise|part with|"
    r"get rid)\b", re.I,
)  # fmt: skip
_MAY_I = re.compile(
    r"\b(?:can|could|may|might) I (?:buy|have|get|take|join|sign|trade|hire|sell)\b", re.I
)


def before_the_deal(text: str, action: str) -> str:
    """An offer is on the table, and taking it is the player's to say: the scene stops there."""
    said = [one for one in _SENTENCE.split(action.strip()) if one]
    if any(_AGREED.search(one) if not one.endswith("?") else _MAY_I.search(one) for one in said):
        return text
    bare = re.sub(_QUOTE, lambda quote: " " * len(quote.group(0)), text)
    found = _SETTLES.search(bare)
    if not found:
        return text
    starts = [0, text.rfind("\n", 0, found.start()) + 1]
    starts += [one.end() for one in _SENTENCE.finditer(text) if one.end() <= found.start()]
    before = text[: max(starts)].rstrip()
    # The price may only have been named in the deal itself; then there is nothing to go back to.
    return before if re.search(_QUOTE, before) else text


# "I hide between the bales and wait to see who comes": who comes is the GM's to tell, and what the
# hero does about it is the player's.
WAITS = re.compile(
    r"\b(?:i|we|and|then|to) (?:\w+ly |just |then )?(?:wait|hide|watch|lie in wait|keep (?:watch|quiet|still|an eye)|"
    r"stand (?:guard|watch)|stay (?:hidden|put|still|quiet|where|out of sight)|listen|observe|crouch)\b", re.I,
)  # fmt: skip
_DOES_IT = re.compile(
    r"\b(?:attack|confront|jump|grab|strike|challenge|step out|ambush|stop (?:them|him|her|whoever|it)|catch|pounce|"
    r"call out|stab|shoot|tackle|surprise|follow|sneak (?:up|after)|then (?:go|run|leave|sleep|rest))\b", re.I,
)  # fmt: skip
_STEPS_IN = re.compile(
    r"\byou (?:\w+ly )?(?:(?:slip|step|leap|spring|jump|burst|come|emerge|dash|rush|creep|move|dart|glide) "
    r"(?:\w+ )?(?:out|forward|toward|towards|from|in front|into (?:the light|view|their path|his path|her path))|"
    r"confront|challenge|demand|call out|reveal yourself|lunge|attack|strike|tackle|grab|charge|"
    r"draw your|block|ambush|seize|pounce|close in|intercept|make your move|spring into|decide)\b|"
    r"\byou\b[^.!?\"“”]{0,60}\b(?:then|and|before you|to) (?:\w+ly )?(?:slip|step|leap|spring|jump|emerge|confront|"
    r"challenge|enter|approach|rush|attack|grab|seize|demand|burst|walk (?:up|in|over))\b|"
    r"\byou (?:\w+ly )?(?:enter|approach|follow (?:him|her|them)|have uncovered|complete)\b|"
    r"\bthe (?:night|hours?|rest of the night) (?:passes|pass|goes by|wears on)\b", re.I,
)  # fmt: skip


def waits_and_sees(action: str) -> bool:
    move = re.sub(_QUOTE, " ", action)
    return bool(WAITS.search(move)) and not _DOES_IT.search(move)


def wait_and_see(text: str, action: str) -> str:
    """The scene up to where a hero who only waits would do something about what has come."""
    if not waits_and_sees(action):
        return text
    kept: list[str] = []
    spoken = False
    for one in _SENTENCE.split(text):
        if not spoken and _STEPS_IN.search(re.sub(_QUOTE, " ", one)):
            before = " ".join(kept)
            if len(before) >= 120:
                return text[: text.index(one, max(0, len(before) - 40))].rstrip()
        for mark in re.findall(r"[\"“”]", one):
            spoken = {"“": True, "”": False}.get(mark, not spoken)
        kept.append(one)
    return text


def runs_on(text: str, action: str) -> bool:
    """Whether a scene has got to where it will be cut: the hero's own words, or their yes to a deal."""
    # Whole paragraphs only: '"How much?"' may still go on with 'Mara asks'.
    whole = text[: text.rfind("\n") + 1].rstrip()
    if whole and len(stop_where_the_hero_speaks(whole, action)) < len(whole):
        return True
    marks = re.findall(r"[\"“”]", text)
    speaking = marks.count("“") > marks.count("”") or marks.count('"') % 2
    told = text.rstrip()
    return not speaking and (
        len(before_the_deal(told, action)) < len(told)
        or len(wait_and_see(told, action)) < len(told)
    )


_ALIKE = {"i": "you", "me": "you", "my": "your", "mine": "your", "i'm": "you", "you're": "you", "am": "are",
          "we": "you", "our": "your", "yours": "your", "i've": "you", "you've": "you"}  # fmt: skip


def _same_words(sentence: str) -> set[str]:
    words = re.findall(r"[a-z0-9']+", sentence.casefold().replace("’", "'"))
    return {_ALIKE.get(word, word) for word in words}


def without_parrots(text: str, action: str) -> str:
    """ "Is there a rich widow who wants to sell something big? You have eleven thousand gold and you're
    bored?" she asks: the player's own question, back from the person they asked."""
    asked = [words for quote in re.findall(_QUOTE, action)
             for one in _SENTENCE.split(quote[1:-1]) if len(words := _same_words(one)) >= 6]  # fmt: skip
    if not asked:
        return text

    def parrots(sentence: str, least: int = 6) -> bool:
        words = _same_words(sentence)
        return len(words) >= least and any(
            len(words & one) >= 0.7 * max(len(words), len(one)) for one in asked
        )

    def quiet(found: re.Match[str]) -> str:
        if re.search(r"\byou(?:r)?\b", found["after"], re.I) or found["lead"].rstrip()[-1:] in {
            ",",
            ":",
        }:
            return found.group(0)  # '"Who pays best for silk?" you ask': that's the hero speaking
        spoken = _SENTENCE.split(found["quote"][1:-1])
        if not any(parrots(one, 10) for one in spoken):
            return found.group(0)
        left = [one for one in spoken if not parrots(one)]
        if any(len(one.split()) > 6 or not one.endswith("?") for one in left):
            return f"{found['lead']}“{' '.join(left)}”{found['after']}"
        return found["lead"]

    kept = re.sub(
        rf"(?P<lead>(?:^|.)\s*)(?P<quote>{_QUOTE})(?P<after>[^\"“”.!?\n]*[.!?]?)",
        quiet,
        text,
        flags=re.M,
    )
    kept = re.sub(r"[ \t]{2,}", " ", kept).strip()
    return kept if len(kept) >= max(80, len(text) // 3) else text


_LEADS_IN = re.compile(
    r"^(?:As|While|When|After) you (?P<did>[^“”\"]{8,140}?), (?P<then>(?!you\b|your\b|and\b|but\b|or\b|then\b)\S.*)$",
    re.S,
)
_DID_IT = re.compile(
    r"^(?:(?:Once|Then|Now|Back|Finally)\b[^,“”\"]{0,40}, )?[Yy]ou (?P<did>[^“”\"]{8,200}?)[.!]$",
    re.S,
)


def without_your_move(text: str, action: str) -> str:
    """ "As you climb the sea stack towards the chapel, the hum grows louder": the player has just said that. Only what's new
    is told, and a sentence that's nothing but the move goes."""

    def roots(words: str) -> list[str]:
        return [
            one[:5].rstrip("es")
            for one in re.findall(r"[a-z]{4,}", words.casefold())
            if one not in _SMALL
        ]

    move = set(roots(action))
    if len(move) < 3:
        return text

    def same(did: str, share: float = 0.75) -> bool:
        mine = roots(did)
        return len(mine) >= 3 and sum(one in move for one in mine) >= share * len(mine)

    paragraphs = text.split("\n")
    lines = _SENTENCE.split(paragraphs[0])
    kept: list[str] = []
    for at, line in enumerate(lines):
        if at < 3 and (found := _LEADS_IN.match(line)) and same(found["did"]):
            then = found["then"]
            kept.append(then[0].upper() + then[1:])
        elif at < 3 and (found := _DID_IT.match(line)) and same(found["did"]):
            continue
        elif at < 2 and not re.search(r"[“”\"]", line) and len(roots(line)) >= 5 and same(line, 1):
            continue
        else:
            kept.append(line)
    paragraphs[0] = " ".join(kept)
    told = "\n".join(paragraphs).strip()
    return told if len(told.split()) >= 25 else text


def _was_chosen(sentence: str, action: str, nods: bool) -> bool:
    """ "You nod to Margret, accepting the role", after "Accept the role": that's the move, and not one more."""

    def roots(text: str) -> set[str]:
        found = re.findall(r"[a-z]{4,}", text.casefold().replace("’", "'"))
        return {word[:5].rstrip("s") for word in found if word not in _SMALL}

    if any(more[1].casefold()[:5] not in action.casefold() for more in _COMMITS.finditer(sentence)):
        return False
    wanted = roots(action)
    shared = len(wanted & roots(sentence))
    return shared >= (1 if nods else max(1, len(wanted) / 2))


def without_your_part(sentence: str) -> str:
    """What the others do in a sentence that also decides something for the hero."""
    if not (rest := _FIRST_YOU.sub("", sentence)):
        return sentence
    if rest != sentence:
        return rest[0].upper() + rest[1:]
    rest = _THEN_YOU.sub("", sentence)
    return rest if len(rest.split()) >= 4 and not re.match(r"you\b", rest, re.I) else sentence


_TO_SOMEBODY = re.compile(r"^[“\"](?P<who>(?:[A-Z][\w'’-]+ ){0,2}[A-Z][\w'’-]+), [^”\"]+[”\"]$")


def not_your_line(text: str, action: str) -> str:
    """“Lady Crane, I need to know more about the real Prince Florian,” and then Lady Crane answers. The player had only looked at her: whoever speaks
    first in a scene, by nobody's mouth, to the very person who replies, is the hero, and that's the player's to write."""
    first, gap, rest = text.partition("\n\n")
    found = _TO_SOMEBODY.match(first.strip())
    if not found or not gap or re.search(r"[“\"]", action):
        return text
    name = re.escape(found["who"].split()[-1])
    answers = re.search(rf"\b{name}\b", re.sub(r"[“\"][^”\"]*[”\"]", " ", rest.split("\n\n")[0]))
    return rest.lstrip() if answers and len(rest.split()) >= 20 else text


def leave_to_player(text: str, action: str, *, whatever_is_left: bool = False) -> str:
    """The scene without what isn't the GM's to write: words put into the hero's mouth, and
    decisions made for them. Left alone when hardly anything else would remain."""

    from dndllm26.game.your_purse import until_you_pay

    text = until_you_pay(not_your_line(without_parrots(text, action), action), action)
    text = stop_where_the_hero_speaks(before_a_stumble(text), action)
    text = wait_and_see(text, action)
    text = before_the_deal(text, action)

    def silence(found: re.Match[str]) -> str:
        quote = found["before"] or found["quote"] or ""
        rest = found.group(0)[len(found["before"] or "") :]
        if found["before"] and re.match(r"\s*You\b", rest):
            # '"They come back with shaved heads." You ask, "Where?"': the first quote is not yours.
            mine = found["after"] or ""
            return found.group(0) if not mine or _spoken_by_player(mine, action) else quote
        if _spoken_by_player(quote, action):
            return found.group(0)
        # "How much?" you ask. "Five gold.": what follows a question may be the answer to it.
        after = found["after"] or ""
        asked = quote.rstrip("\"”’' ").endswith("?")
        return after if asked and not after.rstrip('"” ').endswith("?") else ""

    from dndllm26.game.coins import numbers_in

    named = {sum_ for sum_ in numbers_in(action) if sum_ > 12}

    def decided(sentence: str) -> bool:
        if named & numbers_in(sentence):
            return False  # "you agree on twenty thousand": the player's own price
        told = re.sub(r"[\"“][^\"“”]*[\"”]", " ", sentence)
        found = next(
            (one for one in _DECIDES.finditer(told) if not _UP_TO_YOU.search(told[: one.start()])),
            None,
        )
        if found and _THINKING.search(found.group(0)) and _THINKS.search(action):
            return False  # "Take a moment to plan your next move"
        if found:
            words = [
                one for one in found.group(0).split() if one[-2:] != "ly" and one.lower() != "you"
            ]
            verb = max(words, key=len)
            if re.search(rf"\b{re.escape(verb[:5])}", action, re.I):
                return False
            # "You agree to help", after "Help Elara with her crops": that was the player's own choice.
            to = re.match(
                r"\s+to (?:\w+ly )?(\w{4,})",
                sentence[sentence.find(found.group(0)) + len(found.group(0)) :],
            )
            if to and re.search(rf"\b{re.escape(to[1][:5])}", action, re.I):
                return False
            # Up to where somebody else does something: "You nod, and Ines goes on."
            mine = re.split(r",? (?:and |as |while )(?=[A-Z])|, (?=[A-Z])", told[found.start() :])[
                0
            ]
            nods = verb.casefold() == "nod"
            if (
                nods
            ):  # "You nod, understanding her, and you start towards the hold": the nod by itself
                mine = re.split(r",? and you\b", mine)[0]
            return not _was_chosen(mine, action, nods)
        # Only when nobody answers in the same breath.
        return bool(_RETELLS.search(sentence)) and not re.search(r"[\"“,;]", sentence)

    kept = []
    for paragraph in text.split("\n"):
        if kept and _NOTE_TO_SELF.match(paragraph.strip()):
            continue
        quiet = " ".join(_HERO_SPEAKS.sub(silence, paragraph).split())
        lines: list[str] = []
        spoken = False  # "You agree to pay them, and I'll take it" is what somebody says
        elsewhere = False
        for number, one in enumerate(_SENTENCE.split(quiet)):
            starts_spoken = spoken or one[:1] in '"“'
            for mark in re.findall(r"[\"“”]", one):
                spoken = {"“": True, "”": False}.get(mark, not spoken)
            if not starts_spoken and (number or any(kept)) and _is_taken_elsewhere(one, action):
                elsewhere = True
                break
            if not starts_spoken and decided(one):
                # "You nod, and Ines continues, "I need your help."": only the nod is the hero's.
                one = _NODS_AND.sub("", one)
                one = without_your_part(one) if decided(one) else one
            if not starts_spoken and _STILL_ON.match(one) and _goes_elsewhere(one, action):
                one = without_your_part(one)  # the sounds on the way are there all the same
            if not starts_spoken and (
                decided(one) or ((number or any(kept)) and _goes_elsewhere(one, action))
            ):
                continue
            lines.append(one)
        kept.append(" ".join(lines))
        if elsewhere:
            break
    told = without_stock_endings(re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip())
    last = _SENTENCE.split(told)[-1]
    off = _GOES_OFF.search(last) and not re.search(r"[\"“]", last)
    if off and (_just_arrived(last, action) or not _wants_off(action)):
        told = told[: -len(last)].strip()
    return told if whatever_is_left or len(told) >= max(40, len(text) // 4) else text


_MARK = re.compile(r"(?<!\d)[\"“”]|(?<=\d)[\"“”](?!\s+[a-z])")
_TOLD = re.compile(
    r"(?:(?:He|She|It|You)\b|(?:His|Her|Their|Your) \w+ \w+s\b|They (?!are|will|have|say|know|want)|"
    r"(?!This|That|Always|They|People|Some|Folks?)[A-Z][a-z]+ (?:\w+ly )?(?:says?|asks?|nods?|smiles?|leans?|looks?|turns?|"
    r"shrugs?|sighs?|laughs?|frowns?|folds?|points?|waits?|grins?)\b)"
)


def _mend(paragraph: str, *, goes_on: bool) -> str:
    """Give each spoken line the quotation mark it is missing."""
    if len(_MARK.findall(paragraph)) % 2 == 0:
        return paragraph
    opened: int | None = None
    since = 0  # where the narration after the last closing mark begins
    put: list[tuple[int, str]] = []

    def close(start: int, end: int, mark: str) -> None:
        said = paragraph[start:end].rstrip()
        stop = start + len(said)
        for gap in _SENTENCE.finditer(said):
            if _TOLD.match(said[gap.end() :]):
                stop = start + gap.start()
                break
        put.append((stop, "”" if mark == "“" else '"'))

    for found in _MARK.finditer(paragraph):
        at, mark = found.start(), found.group(0)
        before, after = paragraph[at - 1 : at], paragraph[at + 1 : at + 2]
        opens = mark == "“" or (
            mark == '"' and bool(after.strip()) and (not before.strip() or before in "(—-")
        )
        if opens:
            if opened is not None:
                close(opened, at, paragraph[opened])
            opened = at
            continue
        if opened is None:
            told = paragraph[since:at]
            starts = [0] if not since else []
            starts += [gap.end() for gap in _SENTENCE.finditer(told)]
            first = next(
                (
                    one
                    for one in starts
                    if not (_TOLD.match(told[one:]) or _STAGE.match(told[one:]))
                ),
                None,
            )
            if first is not None:
                put.append((since + first, "“" if mark == "”" else '"'))
        opened, since = None, at + 1
    if opened is not None and not goes_on:
        close(opened, len(paragraph), paragraph[opened])
    for at, mark in sorted(put, reverse=True):
        paragraph = paragraph[:at] + mark + paragraph[at:]
    return paragraph


# "Tilly Copperpot's eyes widen, but she smiles. I understand completely.": nobody says that of themselves.
_STAGE = re.compile(
    r"(?:Old |The )?[A-Z][\w-]+(?: [A-Z][\w-]+)*(?:"
    r"['’]s (?:\w+ ){0,2}?(?:eyes|face|voice|expression|gaze|smile|brow|eyebrows?|hands?|shoulders|lips|tone|features)\b|"
    r" (?:\w+ly )?(?:emerges|nods|smiles|leans|steps|sighs|pauses|shrugs|frowns|gestures|grins|glances|chuckles|hesitates)\b)"
)


def _out_of_quotes(paragraph: str) -> str:
    """Stage directions that the model has put inside the quotation marks, taken out again."""
    said = re.match(r"\s*([\"“])([^\"“”]+)([\"”])", paragraph)
    if said is None or not _STAGE.match(said[2]):
        return paragraph
    sentences = _SENTENCE.split(said[2])
    lead = next(
        (at for at, one in enumerate(sentences) if not (_STAGE.match(one) or _TOLD.match(one))),
        len(sentences),
    )
    told, spoken = " ".join(sentences[:lead]), " ".join(sentences[lead:])
    kept = f"{told} {said[1]}{spoken}{said[3]}" if spoken else told
    return kept + paragraph[said.end() :]


# '"I saw you earlier." he warns.'
_STOP_AND_TAG = re.compile(
    r"(?<=\w)\.(?P<mark>[\"”]) (?=(?:he|she|they|it|the [a-z]+) (?:\w+ly )?(?:says?|asks?|warns?|adds?|mutters?|whispers?|calls?|replies|reply|growls?|snaps?|continues?|explains?|"
    r"murmurs?|offers?|demands?|answers?|begins?|suggests?|insists?|pleads?|shouts?|repeats?)\b)"
)


def mend_quotes(text: str) -> str:
    """The model forgets a quotation mark now and then, and then nobody knows who is speaking."""
    paragraphs = [_out_of_quotes(one) for one in text.split("\n")]
    mended = []
    for number, one in enumerate(paragraphs):
        following = next((later for later in paragraphs[number + 1 :] if later.strip()), "")
        # A speech over two paragraphs opens again without having been closed.
        mended.append(_mend(one, goes_on=following[:1] in ('"', "“")))
    return _STOP_AND_TAG.sub(r",\g<mark> ", "\n".join(mended))


A_WALL = 95  # words: a paragraph that's longer is hard to read on a screen


def in_paragraphs(text: str) -> str:
    """A long scene in one piece, broken where somebody begins to speak or something else begins. Never in the middle
    of what somebody says."""
    out = []
    for paragraph in text.split("\n"):
        if len(paragraph.split()) <= A_WALL:
            out.append(paragraph)
            continue
        lines, piece, talking = _SENTENCE.split(paragraph), list[str](), False
        left = len(paragraph.split())
        for at, line in enumerate(lines):
            piece.append(line)
            left -= len(line.split())
            for mark in re.findall(r"[\"“”]", line):
                talking = {"“": True, "”": False}.get(mark, not talking)
            words, after = (
                len(" ".join(piece).split()),
                lines[at + 1] if at + 1 < len(lines) else "",
            )
            speaks = after[:1] in {"“", '"'} or line[-1:] in {"”", '"'}
            if not talking and left >= 25 and (words >= 70 or words >= 40 and speaks):
                out += [" ".join(piece), ""]
                piece = []
        out.append(" ".join(piece))
    return "\n".join(out).strip()


def _bare(sentence: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", sentence.casefold()))


_LINKS = re.compile(
    r"(?P<mark>[\"“]?)(?:Otherwise|However|Still|Instead|Then|Besides|Also),? (?P<next>[a-z])"
)


def after_a_cut(kept: str, whole: str) -> str:
    """ "Otherwise, leave this alone" makes no sense once the sentence before it is gone."""
    lines, before = _SENTENCE.split(kept), _SENTENCE.split(whole)
    if len(lines) == len(before):
        return kept
    for at, one in enumerate(lines):
        was = before.index(one) if one in before else 0
        if was and (at == 0 or lines[at - 1] != before[was - 1]):
            lines[at] = (
                _LINKS.sub(lambda f: f["mark"] + f["next"].upper(), one, count=1)
                if (_LINKS.match(one))
                else one
            )
    return " ".join(lines)


def _new_in(text: str, told: Iterable[str]) -> str:
    """The lines of a scene that weren't told before."""
    before = " | ".join(_bare(scene) for scene in told)
    if not before:
        return text

    def fresh_part(paragraph: str) -> str:
        lines = _SENTENCE.split(paragraph)
        said = [bool(_bare(one)) and _bare(one) in before for one in lines]
        copied = [
            was and len(_bare(one).split()) >= 4 for one, was in zip(lines, said, strict=True)
        ]
        # "Cora!" is no copy by itself, but it is when the line after it was one.
        near = [any(copied[max(0, n - 1) : n + 2]) for n in range(len(lines))]
        return " ".join(
            one
            for one, was, copy, by in zip(lines, said, copied, near, strict=True)
            if not (copy or (was and by))
        )

    kept, shown = [], False
    for paragraph in text.split("\n"):
        # "…which reads:", and below it what the note said last time as well: whoever looks again reads it again.
        kept.append(paragraph if shown else after_a_cut(fresh_part(paragraph), paragraph))
        shown = paragraph.rstrip().endswith(":") or shown and not paragraph.strip()
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def without_echoes(text: str, told: Iterable[str]) -> str:
    """A small model sometimes copies whole lines of its last scenes into the next. They have been
    told: leave them out, and what a copied line of speech was said with."""
    fresh = _new_in(text, told)
    return fresh if len(fresh) >= max(40, len(text) // 3) else text


def mostly_told_before(text: str, told: Iterable[str]) -> bool:
    """When more than two fifths of a scene is copied, what's left is no answer to anything."""
    return len(text) >= 120 and len(_new_in(text, told)) < 0.6 * len(text)


def clean_choice_value(value: Any) -> str:
    if isinstance(value, dict):
        for key in ("action", "choice", "text", "label", "description"):
            if key in value:
                return clean_choice_value(value[key])
        return ""
    if not isinstance(value, (str, int, float)):
        return ""
    text = str(value).strip()
    object_match = re.search(
        r"""["']?(?:action|choice|text|label)["']?\s*:\s*["'](?P<value>.+?)["']\s*[},]?$""",
        text,
        flags=re.IGNORECASE,
    )
    if object_match:
        text = object_match.group("value")
    text = re.sub(r"^\s*(?:\d+[\).:]|-|\*)\s+", "", text).strip()
    text = re.sub(r"^\{+|\}+$", "", text).strip()
    text = re.sub(r"^['\"]+|['\"]+$", "", text).strip()
    text = re.sub(r"\*\*", "", text)
    return re.sub(r"\s+", " ", text).strip()


# Doors have traps, and so have chests. People don't, and neither does a map.
_TRAPS_WHERE = re.compile(
    r"^(?:check|search|inspect|examine|test) (?P<what>.+?) for (?:any |hidden |more )*traps\b", re.I
)
_HAS_TRAPS = re.compile(
    r"\b(?:rooms?|passages?|passageways?|doors?|doorway|gates?|chests?|floors?|walls?|halls?|hallway|corridors?|paths?|"
    r"areas?|ground|caves?|caverns?|tunnels?|box(?:es)?|locks?|stairs?|staircase|steps?|entrance|way|ahead|"
    r"surroundings|chambers?|altar|statues?|tomb|crypt|sarcophagus|coffin|cellar|vault|bridge|ladder|hatch|"
    r"trapdoor|lid|cabinet|drawers?|desk|safe|lever|handle|archway|threshold|alcove|exit|cage|tiles?|plates?|"
    r"for|it|this|here|place|house|building|ruins?|ship|hold|deck|wreck|crates?|barrels?|bookcase|shelf|"
    r"shelves|window|throne|pedestal|well|shaft|mine|camp|clearing|trail|road|glint|pile|hoard|treasure)\b", re.I,
)  # fmt: skip


def is_placeholder_choice(choice: str) -> bool:
    normalized = choice.casefold()
    if re.match(r"(?:notice|realize|feel|sense|hear|see|remember|wonder|think)\b", normalized):
        return True  # that's nothing that anybody does
    if (trapped := _TRAPS_WHERE.match(choice)) and not _HAS_TRAPS.search(trapped["what"]):
        return True
    return any(fragment in normalized for fragment in _PLACEHOLDER_CHOICES)


def clean_choice_list(value: Any, *, limit: int = 4) -> list[str]:
    if isinstance(value, dict):
        value = value.get("choices") or value.get("actions") or value.get("options") or []
    if not isinstance(value, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for item in value:
        choice = clean_choice_value(item)[:140]
        normalized = choice.casefold()
        if 4 <= len(choice) <= 140 and not is_placeholder_choice(choice) and normalized not in seen:
            seen.add(normalized)
            result.append(choice)
        if len(result) >= limit:
            break
    return result


# Small words and "look at it" verbs that don't make two suggestions different ideas.
_CHOICE_FILLER = frozenset(
    """a an the to for at in into on of and or with near by from your you my some any more
    again quietly carefully closely briefly further away back up down out over
    attempt try examine inspect investigate study look check observe search find""".split()
)
# Used only when cutting repeats leaves fewer than two suggestions.
_FRESH_FALLBACKS = (
    "Ask someone nearby what they know.",
    "Change your approach entirely.",
    "Take a moment to plan your next move.",
    "Look for something you have missed.",
    "Head somewhere new.",
    "Check your gear and supplies.",
    "Try a bold, risky move.",
    "Talk your way into a better position.",
    "Set a trap or prepare an ambush.",
    "Follow a hunch.",
)


def _choice_words(choice: str) -> set[str]:
    words = re.findall(r"[a-z']+", choice.casefold())
    return {word.rstrip("s") or word for word in words if word not in _CHOICE_FILLER}


def is_similar_choice(first: str, second: str) -> bool:
    """True when two suggestions are the same idea, even if worded differently."""
    about = [re.findall(r"“([^”]+)”", one) for one in (first, second)]
    if about[0] and about[1] and about[0] != about[1]:
        return False  # "Ask who can help with “the ghost”" and "... with “the lost ring”"
    a, b = _choice_words(first), _choice_words(second)
    if not a or not b:
        return first.strip(" .").casefold() == second.strip(" .").casefold()
    if a == b:
        return True
    shared = len(a & b)
    return shared >= 2 and shared / min(len(a), len(b)) > 0.5


_SCENE_IDEAS: tuple[tuple[re.Pattern[str], str], ...] = (
    # Something to read, given to the hero or found by them.
    (
        re.compile(
            r"\b(?:hands?|gives?|passes|slides|presses|you find|you (?:un)?cover|you pull out)\b[^.!?]{0,60}?"
            r"\b(letter|note|paper|parchment|message|envelope|journal|diary|ledger|map)\b"
        ),
        "Read the {0}.",
    ),
    (re.compile(r"\bnamed ([A-Z][a-z]+)"), "Talk to {0}."),
    (
        re.compile(r"\b(passage|corridor|tunnel|hallway|labyrinth|stairs|stairway|path)\b", re.I),
        "Press on down the {0} and see where it leads.",
    ),
    (
        re.compile(
            r"\b(glow|glimmer|light) (?:ahead|beyond|in the distance|further|at the end)\b", re.I
        ),
        "Creep toward the light to see what's there.",
    ),
    # Small letters only: the Lantern Gate is a place, not a way in.
    # And one worth trying: not the door somebody sees you to.
    (
        re.compile(
            r"\b(?:(?:locked|closed|shut|barred|heavy|hidden|secret|iron|wooden|oak|stone|steel|strange|small|low|"
            r"narrow|rusty|rusted|old|another|second|single|carved|a|an) )+(door|grate|gate|hatch|trapdoor)\b"
        ),
        "Try the {0}.",
    ),
    (
        re.compile(
            r"\b(door|grate|gate|hatch|trapdoor) (?:is|stands|looks) (?:locked|closed|shut|barred|ajar|open)\b"
        ),
        "Try the {0}.",
    ),
    (re.compile(r"\b(footprints|tracks|trail)\b", re.I), "Follow the {0}."),
    (
        re.compile(
            r"\b(patrol|footsteps|heavy boots|(?:guards?|soldiers) (?:pass|come|approach|march|walk by|turn)\w*)\b",
            re.I,
        ),
        "Listen for anyone coming back this way.",
    ),
    (
        re.compile(r"\b(respite|quiet|alone|safe|catch your breath)\b", re.I),
        "Catch your breath and take stock.",
    ),
)
_PEOPLE_HERE = re.compile(
    r"\b(keeper|merchant|innkeeper|stranger|villagers?|farmer|priest|woman|man|child|"
    r"bartender|barkeep|crowd|traveller|traveler|old\s+\w+|named [A-Z])",
)
_SPEAKS = re.compile(
    r"\b(?!(?:He|She|They|It|You|The|One|Someone|Everyone|Nobody|This|That|Another|Then)\b)"
    r"((?:[A-Z][a-z]{2,} ){0,2}(?:(?:al|el|ibn|bin|von|van|de|du|la|of)[ -])?[A-Z][a-z]{2,}) (?:says|asks|replies|whispers|mutters|calls|adds|murmurs|answers|growls|"
    r"snaps|smiles|grins|nods|shrugs|leans|waits|informs|tells|explains|assures|insists|suggests|admits|warns|"
    r"confirms|greets|laughs|sighs|pauses|offers|thanks|agrees|hesitates|gestures|points)\b"
)
_NEEDS_PEOPLE = "Ask someone nearby what they know."
_NEEDS_FAILURE = "Change your approach entirely."


def scene_ideas(scene: str) -> list[str]:
    """Suggestions drawn from what the narration describes (a passage, a light, a door)."""
    scene = re.sub(r"[\"“][^\"“”]*[\"”]", " ", scene or "")  # what people say isn't what's there
    speaker = _SPEAKS.search(scene)
    ideas = [f"Talk some more with {speaker.group(1)}."] if speaker else []
    for pattern, template in _SCENE_IDEAS:
        match = pattern.search(scene or "")
        if match:
            word = match.group(1)
            if (
                template.startswith("Press on")
                or template.startswith("Try the")
                or (template.startswith("Follow"))
            ):
                word = word.casefold()
            ideas.append(template.format(word))
    return ideas


def fresh_choices(
    choices: list[str],
    recent: list[str],
    *,
    minimum: int = 2,
    scene: str = "",
    done: list[str] | None = None,
    errands: list[str] | None = None,
    earlier: list[str] | None = None,
    nobody: bool = False,
) -> list[str]:
    """Drop suggestions that repeat recent suggestions or things the player already did. When
    too few are left, top up first with ones offered before that the player hasn't `done`, then with
    ideas from the scene, then with what the hero has taken on (`errands`), then with what was on the
    buttons a moment ago and still waits to be done (`earlier`), then with general ones that fit the
    scene (asking around only when someone is there). `nobody`: none of the general ones at all."""
    kept = [
        choice for choice in choices if not any(is_similar_choice(choice, old) for old in recent)
    ]
    if (kept and len(kept) == len(choices)) or len(kept) >= minimum:
        return kept
    general = list(_FRESH_FALLBACKS)
    if nobody:  # down in an old place, with nobody to ask: what there is to do there has been said
        general = []
    elif scene:
        if not _PEOPLE_HERE.search(scene):
            general.remove(_NEEDS_PEOPLE)
        general.remove(_NEEDS_FAILURE)  # nothing says the last approach failed
    ideas = scene_ideas(scene)
    general = [*(errands or []), *general]
    spares = [*ideas, *general]
    fresh = [idea for idea in ideas if not any(is_similar_choice(idea, old) for old in recent)]
    open_still = [
        choice
        for choice in choices
        if done is not None and not any(is_similar_choice(choice, old) for old in done)
    ]
    # What the model thought of fits the scene better than an idea cut from a word in it, unless
    # it's word for word on the buttons already.
    offered = {old.casefold().strip(" .") for old in recent}
    again = [choice for choice in open_still if choice.casefold().strip(" .") in offered]
    unused = [
        *(choice for choice in open_still if choice not in again),
        *fresh,
        *(
            spare
            for spare in errands or []
            if not any(is_similar_choice(spare, old) for old in recent)
        ),
        *(
            idea
            for idea in earlier or []
            if not any(is_similar_choice(idea, old) for old in [*(done or []), *choices])
        ),
        *(spare for spare in general if not any(is_similar_choice(spare, old) for old in recent)),
    ]
    # When everything has been offered lately: what was offered longest ago, not the first on the list.
    again_now = sorted(
        spares, key=lambda one: max((at for at, old in enumerate(recent) if is_similar_choice(one, old)), default=-1)
    ) if recent else spares  # fmt: skip
    for spare in [*unused, *again_now]:
        if len(kept) >= minimum:
            break
        if not any(is_similar_choice(spare, other) for other in kept):
            kept.append(spare)
    return kept


def extract_choices(text: str) -> list[str]:
    cleaned = text.replace("\r\n", "\n")
    section = re.search(
        r"(?:^|\n)\s*(?:choices|what do you do)[?:]?\s*\n(?P<body>.*)$",
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if section:
        cleaned = section.group("body")
    choices: list[str] = []
    for line in cleaned.splitlines():
        match = re.match(
            r"^\s*(?:(?:\d+[\).:])|(?:option\s+\d+[\).:])|-|\*)\s+(.*?)\s*$",
            line,
            flags=re.IGNORECASE,
        )
        if match:
            choices.append(clean_choice_value(match.group(1)))
    return clean_choice_list(choices)


def is_placeholder_text(value: str) -> bool:
    normalized = value.casefold().strip()
    return any(fragment in normalized for fragment in _PLACEHOLDER_TEXT)


def clean_extracted_text(value: Any, fallback: str, *, limit: int, default: str) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not text or is_placeholder_text(text):
        text = fallback.strip()
    if not text or is_placeholder_text(text):
        text = default
    return text[:limit]


def format_summary_source(text: str) -> str:
    return re.sub(r"(\*\*|#{1,6}\s|---+)", "", text).strip()


def fallback_summary(text: str) -> str:
    return " ".join(format_summary_source(text).split()[:42])[:260]


def clean_roll_text(value: Any, fallback: str) -> str:
    text = clean_choice_value(value)
    blocked = (
        "you have three options",
        "you have 3 options",
        "option 1",
        "option 2",
        "option 3",
        "this message establishes",
    )
    if not text or any(fragment in text.casefold() for fragment in blocked):
        text = fallback
    return text[:180]


# Things a hero can strike, kick or shoot at without starting a fight.
_HARMLESS_STRIKE = re.compile(
    r"\b(?:strike|strikes|striking|kick|kicks|punch|punches|hit|hits|shoot|shoots|fire at|"
    r"attack|attacks|smash|smashes|stab|stabs|slash|slashes|whack|smack|bash|thump|beat|batter|club|swing (?:my|the|an?) (?:[\w'’-]+ ){1,3}?(?:at|into|against))\s+"
    r"(?:at\s+)?(?:a|an|the|my|his|her|its|their|this|that|some)?\s*(?:\w+\s+)?"
    r"(?:match|matches|gong|bell|drum|door|doors|dough|target|targets|apple|wall|lock|chest|"
    r"anvil|tree|rock|stone|ball|dummy|post|barrel|crate|window|flint|deal|bargain|pose|"
    r"balance|nail|log|bale|sack|lever|switch|button|ice|ground|floor|table|bottle|jar|"
    r"lantern|torch|rope|chain|bars|grate)\b",
    re.IGNORECASE,
)


_THINGS = _HARMLESS_STRIKE.pattern.rsplit("(?:match|", 1)[1]
# "I shoot an arrow at the apple", "I throw a stone at the bell".
_HARMLESS_SHOT = re.compile(
    r"\b(?:shoot|shoots|fire|fires|loose|looses|throw|throws|hurl|hurls)\s+(?:a|an|the|my)?\s*"
    r"\w+\s+at\s+(?:a|an|the|my|this|that)?\s*(?:\w+\s+)?(?:match|" + _THINGS,
    re.IGNORECASE,
)


_MADE_OF = re.compile(
    r"\b(?:stone|rock|ice|tree|iron|chain|torch)[- ]?"
    r"(?:giants?|golems?|elementals?|devils?|trolls?|wol(?:f|ves)|worms?|folk|dragons?|"
    r"drakes?|statues?|m[ae]n|wom[ae]n|bearers?|spiders?|mephits?)\b|\bawakened trees?\b",
    re.IGNORECASE,
)


def harmless_strike(action: str) -> bool:
    """True when the move hits a thing, not a creature ("I strike a match", "I kick the door")."""
    text = _MADE_OF.sub("creature", action or "")  # a stone giant is no stone
    return bool(_HARMLESS_STRIKE.search(text) or _HARMLESS_SHOT.search(text))
