"""Eyes that narrow in every scene. A storyteller falls in love with a gesture and then can't let go of it: the same
grip tightens on the same dagger for a whole evening. What the last scenes have shown already goes, where the sentence
stands without it."""

from __future__ import annotations

from collections.abc import Collection, Sequence
import re

from dndllm26.game.text import _SENTENCE

LATELY = 5  # scenes that the reader still has in mind

_OF_THE_BODY = (
    r"eyes?|gaze|grip|hands?|fingers?|voice|tone|brows?|eyebrows?|face|features|expression|lips?|mouth|jaw|head|arms?|shoulders?|"
    r"smile|grin|stance|posture|breath|knuckles|words|scales|fangs|teeth|ears?|tail"
)
_DOES = (
    r"narrow|widen|gleam|glint|glitter|glisten|sparkl|twinkl|flicker|flick|dart|scan|search|soften|harden|darken|tighten|tens|rest|hover|"
    r"cross|fold|furrow|knit|creas|tilt|shak|curl|twitch|lower|drop|rais|clench|drum|tap|fix|lock|bor|stud|linger|shift|fill|"
    r"steady|flutter|low|gruff|gravel|rasp|raspy|soft|firm|cold|tinged|lac|barely|laced|calm|unwaver|etch|wary|serious|grim|strain|trembl|quiver|waver|hoarse|sharp|quiet|tense|earnest|cool|crack|break|warm|bright|gentl|urgent"
)
_SHE_DOES = re.compile(
    rf"\b(?P<noun>{_OF_THE_BODY})\b(?:\s+(?!as\b|and\b|but\b|while\b)[\w’'-]+){{0,2}}?\s+(?P<does>{_DOES})[a-z]*\b", re.I
)  # fmt: skip
_DOES_HER = re.compile(
    rf"\b(?P<does>{_DOES})[a-z]*\s+(?:(?:his|her|their|an?|the)\s+)(?:[\w-]+\s+)?(?P<noun>{_OF_THE_BODY})\b", re.I
)  # fmt: skip
_OTHERS = re.compile(
    r"\b(?P<cast>cast(?:s|ing)?\s+(?:[\w-]+\s+){0,3}shadows?)\b|\b(?P<light>(?:light|lantern|candle|torch|flame)s?\b[^.,;]{0,30}?\bflicker)|"
    r"\b(?P<lean>lean(?:s|ing|ed)?\s+(?:in|closer|forward))\b|\b(?P<nod>nod(?:s|ding)?\s+(?:slowly|thoughtfully|solemnly|gravely|slightly|once))\b|"
    r"\b(?P<step>step(?:s|ping)?\s+(?:closer|forward))\b|\b(?P<glance>glanc(?:es?|ing)\s+(?:around|over|nervously|back))\b|"
    r"\b(?P<breath>tak(?:es|ing)\s+(?:a|another)\s+(?:\w+\s+)?breath)\b",
    re.I,
)
_ROOT = re.compile(r"(?:ing|en(?:s|ed|ing)?|ed|es|s|e|y|ly|ies|ied)$")


def gestures_in(text: str) -> set[str]:
    """What's shown, in two words each: "eyes narrow", "arms cross"."""
    found = set()
    for pattern in (_SHE_DOES, _DOES_HER):
        for one in pattern.finditer(text):
            noun = one["noun"].casefold().rstrip("s").replace("eyebrow", "brow")
            found.add(f"{noun} {_ROOT.sub('', one['does'].casefold())}")
    for one in _OTHERS.finditer(text):
        found.add(str(one.lastgroup))
    return found


_QUOTED = re.compile(r"[“\"][^“”\"]*[”\"]")
# ", his grip tightening on his dagger": a sentence stands without it.
_ASIDE = re.compile(
    rf",\s+(?:(?:his|her|their|its)\s+(?:[\w’'-]+\s+){{0,2}}?(?:{_OF_THE_BODY})\b|(?:{_DOES}|lean|nodd|stepp|glanc|cast|tak)ing\b)"
    r"[^,.;:!?“”\"—]*(?=[,.;!?]|\s—)",
    re.I,
)


# "…, his eyes narrowing as he spots the vial in your hand": the eyes are old, the vial isn't.
_AND_SEES = re.compile(
    r"\bas (?:he|she|they|it) (?P<sees>(?:spot|notice|see|recogni[sz]e|realize|catch|take|reach|step|turn|pull|draw|hand|point)\w*\b.*)$",
    re.I | re.S,
)
# "Garret's grip tightens on his dagger as he peers at you."
_ONLY_THAT = re.compile(
    rf"^(?P<who>(?:(?:The|A|An|Old|Young)\s+)?[\w’' -]{{2,40}}?)[’']s?\s+(?:[\w-]+\s+){{0,2}}?(?:{_OF_THE_BODY})\b[^“”\"]*[.!]$"
)
_THEN = re.compile(r",? and (?:he|she|they) (?P<then>(?!is\b|was\b)\w+s\b.*)$", re.S)
_PRONOUN = re.compile(r"\b(?:he|she|He|She)\b")
_ENOUGH_LEFT = 25  # words: a scene that would have fewer stays as it is


_FAMILIES = ("eye", "gaze", "voice", "tone", "expression", "brow", "face")
_OFTEN = 2  # of the last scenes: then it doesn't matter any more what the eyes do this time


def _seen_in(told: Sequence[str]) -> set[str]:
    """Every gesture of the last scenes, and by one word whatever there has been too much of: "eye"."""
    shown = [gestures_in(scene) for scene in told]
    worn = {
        noun for noun in _FAMILIES
        if sum(any(one.startswith(f"{noun} ") for one in scene) for scene in shown[:4]) >= _OFTEN
    }  # fmt: skip
    return set().union(worn, *shown)


def _all_old(shown: set[str], seen: set[str]) -> bool:
    return bool(shown) and all(one in seen or one.split()[0] in seen for one in shown)


def _shorter(sentence: str, seen: set[str]) -> str | None:
    """What's left of a sentence that's only there for an old gesture: '' when that's nothing, None when it says more."""
    found = _ONLY_THAT.match(sentence)
    first = re.split(r",\s|\sas\s", sentence, maxsplit=1)[0]
    if not found or not _all_old(gestures_in(first), seen):
        return None
    who = found["who"]
    if more := _THEN.search(sentence):
        return f"{who} {more['then']}"
    if more := _AND_SEES.search(sentence):
        return f"{who} {more['sees']}"
    rest = re.split(r",\s", sentence)[1:]
    return "" if all(gestures_in(one) for one in rest) else None


_HAPPENS = re.compile(
    r"\b(?:leav(?:es?|ing)|hurr(?:y|ies|ying)|walks?|goes|enters?|arrives?|returns?|gives?|hands (?:you|him|her|over)|takes|picks|opens|"
    r"closes|falls|dies|runs|comes|throws|pulls|sits|offers?)\b", re.I,
)  # fmt: skip


def without_old_gestures(text: str, told: Sequence[str]) -> str:
    """The scene without what the last scenes have shown already: the asides, and sentences that say nothing else."""
    seen = _seen_in(told)
    out = "\n".join(_part(paragraph, seen) for paragraph in text.split("\n"))
    return out if len(out.split()) >= min(_ENOUGH_LEFT, len(text.split())) else text


def _part(paragraph: str, seen: set[str]) -> str:
    quotes = [(one.start(), one.end()) for one in _QUOTED.finditer(paragraph)]
    kept, last = [], 0
    for one in _ASIDE.finditer(paragraph):
        if any(a < one.start() < b for a, b in quotes):
            continue
        before, aside = paragraph[last : one.start()], one.group(0)
        shown = gestures_in(aside)
        kept.append(before)
        if not _all_old(shown, seen) or _HAPPENS.search(aside):
            kept.append(aside)
        elif more := _AND_SEES.search(aside):
            kept.append(f" and {more['sees']}")
        last = one.end()
    whole = "".join([*kept, paragraph[last:]])

    lines = _SENTENCE.split(whole)
    told: list[str] = []
    who = ""  # whoever the next "he" is, when the sentence that named them is gone
    for at, line in enumerate(lines):
        if who:
            line, who = _PRONOUN.sub(_named(who, line), line, count=1), ""
        left = _shorter(line, seen)
        if left is None:
            told.append(line)
        elif left:
            told.append(left)
        else:
            name = _ONLY_THAT.match(line)["who"]  # type: ignore[index]
            after = lines[at + 1] if at + 1 < len(lines) else ""
            bare = _QUOTED.sub(" ", after)
            if not after or name in bare:
                continue
            if not _PRONOUN.search(bare) or _PRONOUN.search(after).start() != _outside(after):  # type: ignore[union-attr]
                told.append(line)  # nobody would know who's speaking
                continue
            who = name
    seen |= gestures_in(_QUOTED.sub(" ", paragraph))
    return " ".join(told)


def _outside(line: str) -> int:
    """Where the first "he" stands that isn't in somebody's mouth."""
    inside = [(one.start(), one.end()) for one in _QUOTED.finditer(line)]
    for one in _PRONOUN.finditer(line):
        if not any(a < one.start() < b for a, b in inside):
            return one.start()
    return -1


def _named(who: str, line: str) -> str:
    starts = _outside(line) == 0
    return who if starts or not who.startswith(("The ", "A ", "An ")) else who[0].lower() + who[1:]


# "The Old Finger looms in the distance, its silhouette dark against the sky", in the fifth scene running.
_MOOD = re.compile(
    r"\b(?:loom\w*|silhouettes?|ominous\w*|forebod\w*|cast(?:s|ing)? (?:\w+,? ){0,3}(?:shadows?|patterns?|glow|light)|brooding|eeri\w*|oppressive|unsettling\w*|"
    r"(?:air|silence|atmosphere|tension)\b[^.!?]{0,30}\b(?:thick|heavy|palpable|tense|cold\w*)|weight of the|whispers? (?:through|warnings?)|"
    r"(?:rain|wind|storm|snow|waves?|fog|mist)\b[^.!?]{0,40}\b(?:continues?|taps?|patters?|howls?|lash\w*|pelts?|gusts?|falls?|outside))\b",
    re.I,
)
_CHANGES = re.compile(
    r"\b(?:ceas\w*|stop\w*|dies? down|clear\w*|break\w*|sudden\w*|no longer|lifts?|for the first time|still(?=[,.])|worse|closer)\b",
    re.I,
)
_TOO_OFTEN = 2  # of the last four scenes


def _of_what(line: str) -> set[str]:
    bare = _MOOD.sub(" ", line)
    return {one[:6] for one in re.findall(r"[a-z]{4,}", bare.casefold()) if one not in _LITTLE} | {
        one.casefold() for one in re.findall(r"\b(?:rain|wind|storm|snow|waves?|fog|mist|air|silence|tension)\b", line, re.I)
    }  # fmt: skip


def without_the_same_mood(text: str, told: Sequence[str]) -> str:
    """The scene without the sentences that only say once more how dark the tower is, or that it's still raining."""
    moods = [
        [_of_what(line) for line in _SENTENCE.split(_QUOTED.sub(" ", scene)) if _MOOD.search(line)]
        for scene in told[:4]
    ]
    first = True

    def part(paragraph: str) -> str:
        nonlocal first
        kept, talking = [], False
        for line in _SENTENCE.split(paragraph):
            marks = re.findall(r"[“”\"]", line)
            spoken = talking or bool(marks)
            for mark in marks:
                talking = {"“": True, "”": False}.get(mark, not talking)
            mine = _of_what(line)
            seen = sum(any(len(mine & one) >= max(1, min(2, len(mine) // 3)) for one in scene) for scene in moods)  # fmt: skip
            old = (
                not (first or spoken or _HAPPENS.search(line) or _CHANGES.search(line) or re.search(r"\byou\b", line, re.I))
                and _MOOD.search(line) and seen >= _TOO_OFTEN
            )  # fmt: skip
            if not old:
                kept.append(line)
            first = first and not line.strip()
        return " ".join(kept)

    out = re.sub(r"\n{3,}", "\n\n", "\n".join(part(one) for one in text.split("\n"))).strip()
    return out if len(out.split()) >= max(_ENOUGH_LEFT, 0.5 * len(text.split())) else text


AGAIN = 6  # words in a row


def without_old_descriptions(text: str, told: Sequence[str]) -> str:
    """ "The mine entrance remains sealed, its secrets hidden behind the bars", for the third time. What somebody says
    is left alone, and so is the first sentence, which answers the move."""
    runs: set[tuple[str, ...]] = set()
    for scene in told:
        words = _words(scene)
        runs |= {tuple(words[at : at + AGAIN]) for at in range(len(words) - AGAIN + 1)}
    if not runs:
        return text
    first = True

    def part(paragraph: str) -> str:
        nonlocal first
        kept, talking = [], False
        for line in _SENTENCE.split(paragraph):
            words = _words(line)
            # A sign may be quoted: "its words clear: “Closed for a Reason.”" What people say may not be cut.
            marks = re.findall(r"[“”\"]", re.sub(r": [“\"][^“”\"]*[”\"]", "", line))
            spoken = talking or bool(marks)
            for mark in marks:
                talking = {"“": True, "”": False}.get(mark, not talking)
            old = [tuple(words[at : at + AGAIN]) in runs for at in range(len(words) - AGAIN + 1)]
            if (
                first
                or spoken
                or _HAPPENS.search(line)
                or sum(old) + AGAIN - 1 < 0.5 * len(words)
                or not any(old)
            ):
                kept.append(line)
            first = first and not line.strip()
        return " ".join(kept)

    out = re.sub(r"\n{3,}", "\n\n", "\n".join(part(one) for one in text.split("\n"))).strip()
    return out if len(out.split()) >= max(_ENOUGH_LEFT, 0.5 * len(text.split())) else text


_LITTLE = frozenset(
    "the and but for you your she her his him their our are was were can could may might would should those these this that they them with from have has had "
    "will what who how when where why not now here there just all any some its it's i'm i'll we'll we're you're don't get got let about into out someone anyone somebody anybody something anything around".split()
)


def _means(sentence: str) -> frozenset[str]:
    return frozenset(
        one for one in re.findall(r"[a-z']{3,}", sentence.casefold().replace("’", "'")) if one not in _LITTLE
    )  # fmt: skip


_A_SUM = re.compile(r"\b(?:gold|silver|coppers?|gp|sp|cp|coins?)\b", re.I)


def _is_old(sentence: str, said: Sequence[frozenset[str]], asked: frozenset[str] = frozenset(), word_for_word: Collection[str] = ()) -> bool:  # fmt: skip
    mine = _means(sentence)
    if len(words := _words(sentence)) >= 4 and " ".join(words) in word_for_word:
        return not _A_SUM.search(sentence)  # "What are you up to now?", for the fourth time
    if _A_SUM.search(sentence) or len(mine & asked) >= 2:
        return False  # a price is a price, and whoever is asked again says it again
    if len(mine) < 3:
        return len(mine) == 2 and len(sentence.split()) >= 6 and any(mine <= one for one in said)
    return any(len(mine & one) >= 0.8 * len(mine) for one in said)


def without_old_words(text: str, told: Sequence[str], action: str = "") -> str:
    """ "We need to secure this area," for the fourth time. A speech keeps what's new in it; when nothing is, it stays,
    because somebody has to say something, unless it's the last thing in the scene."""
    said = [
        _means(line) for scene in told for quote in _QUOTED.findall(scene)
        for line in re.split(r"(?<=[.!?])\s+", quote.strip("“”\""))
    ]  # fmt: skip
    asked = _means(action)
    same = {
        " ".join(_words(line)) for scene in told for quote in _QUOTED.findall(scene)
        for line in re.split(r"(?<=[.!?])\s+", quote.strip("“”\""))
    }  # fmt: skip
    if not said:
        return text

    def newer(found: re.Match[str]) -> str:
        quote = found.group(0)
        lines = re.split(r"(?<=[.!?])\s+", quote[1:-1].strip())
        kept = [one for one in lines if not _is_old(one, said, asked, same)]
        if len(kept) == len(lines) or len(" ".join(kept).split()) < 3:
            return quote
        left = " ".join(kept)
        if quote[-2:-1] == "," and left[-1:] == ".":
            left = f"{left[:-1]},"
        return f"{quote[0]}{left}{quote[-1]}"

    new = _QUOTED.sub(newer, text)
    lines = _SENTENCE.split(new)
    last = _QUOTED.findall(lines[-1]) if len(lines) > 2 else []
    if (
        last and lines[-1][:1] in "“\"" and len(new.split()) - len(lines[-1].split()) >= 45
        and all(_is_old(one, said, asked, same) for one in last)
    ):  # fmt: skip
        new = new[: new.rstrip().rfind(lines[-1])].rstrip()
    return new


_SMALL_WORDS = frozenset("the and but you your his her their its with from into that this there here then than for not are was were has have had she him they them all one out off over some any who what when where which while just only still more very down through back onto toward about around before after behind".split())  # fmt: skip


# What comes of a move, even for the second time.
_HAPPENS = re.compile(
    r"\b(?:this time|now|finally|at last|reveal\w*|open(?:s|ing)?|slid(?:e|es|ing)|fall(?:s|ing)?|break(?:s|ing)?|appears?|hands? (?:you|over)|gives? you|offers?|nestl\w+|as you|you)\b",
    re.I,
)


def _gist(sentence: str) -> frozenset[str]:
    return frozenset(
        _ROOT.sub("", one) for one in _words(sentence) if len(one) > 2 and one not in _SMALL_WORDS
    )


def without_the_running_gag(text: str, told: Sequence[str], action: str = "") -> str:
    """“Under the bed, the boot shifts again”, for the eighth time. What has been shown in two of the last scenes needs no third, unless the
    player has just asked for it."""
    before = [
        [_gist(one) for one in _SENTENCE.split(_QUOTED.sub(" ", scene.replace("\n", " ")))]
        for scene in told[:LATELY]
    ]
    wanted = _gist(action)
    known = frozenset(word for scene in before for one in scene for word in one)

    def again(sentence: str) -> bool:
        if (
            re.search(r"[“”\"]", sentence)
            or re.match(r"(?:You|As you|When you)\b", sentence.strip())
            or _HAPPENS.search(sentence)
        ):
            return False
        mine = _gist(sentence)
        # Something new in it, or somebody who isn't named again in the scene: then it stays.
        if len(mine) < 4 or len(mine & wanted) >= 2 or len(mine - known) > 2:
            return False
        rest = text.replace(sentence, " ")
        if any(
            name not in rest
            for name in re.findall(
                r"(?<!^)\b[A-Z][a-z]{2,}|^(?!The\b|With\b|His\b|Her\b|He\b|She\b)[A-Z][a-z]{2,}",
                sentence.strip(),
            )
        ):
            return False
        seen = 0
        for scene in before:
            seen += any(
                len(mine & one) >= 3 and len(mine & one) >= 0.6 * min(len(mine), len(one)) for one in scene if len(one) >= 4
            )  # fmt: skip
        return seen >= 2

    kept = []
    for paragraph in text.split("\n\n"):
        left = [one for one in _SENTENCE.split(paragraph) if not again(one)]
        if left:
            kept.append(" ".join(one.strip() for one in left if one.strip()))
    shorter = "\n\n".join(one for one in kept if one)
    return shorter if len(shorter.split()) >= _ENOUGH_LEFT else text


def nothing_twice(text: str, told: Sequence[str], action: str = "") -> str:
    text = without_the_running_gag(text, told, action)
    told_once = without_the_same_mood(without_old_descriptions(without_old_gestures(text, told), told), told)  # fmt: skip
    return without_old_words(told_once, told[:4], action)


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold().replace("’", "'"))
