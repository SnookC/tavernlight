"""“You find nothing out of the ordinary.” That was the answer to every second search that failed, whatever the storyteller had been told about
trouble that has to be definite. It does better with something definite in its hand."""

from __future__ import annotations

import random

LOOKING = (
    "Something that was left standing on an edge falls over, and breaks, and it was somebody's.",
    "It takes too long: the light goes, or the lamp does, and now it has to be done by feel or not at all.",
    "Somebody has been standing behind the hero for a while, watching, and now clears their throat.",
    "The hero finds the wrong thing: it's private, and embarrassing, and its owner comes in at that moment.",
    "A perfectly good explanation turns up that points at the wrong person. It looks convincing.",
    "Something bites, stings or cuts the hero's hand, not badly; it was there to keep people out.",
    "Whatever was here has just been moved: there's a clean patch in the dust, and the dust is still coming down.",
    "A child, a dog or a bird makes a great deal of noise about what the hero is doing.",
    "Somebody helpful joins in, and tramples over everything that could have told anybody anything.",
    "A bell strikes, and it's an hour later than it should be: somewhere else, somebody has been waiting.",
    "The hero has left tracks of their own all over the place, and somebody will come to the wrong conclusion about them.",
    "A door that stood open is shut, and it wasn't the wind.",
    "What looked like the spot is a hole, and a foot goes into it. Getting it out again makes a noise.",
    "Two people stop outside to talk, and the hero has to stay quite still until they're done. They aren't done.",
    "Somebody else is looking for the same thing. They've been here before, they were thorough, and they've left a mark that says so.",
    "The hero drops something of their own here and only notices it when somebody else holds it up.",
)
TALKING = (
    "It comes out wrong: one word in it means something else here, and it isn't polite.",
    "They've heard the same thing yesterday, word for word, from somebody who cheated them.",
    "They look at the hero's boots, or weapon, or hands, and draw a conclusion.",
    "Somebody at the side laughs, and now it's a question of pride.",
    "They'd like to, but there's somebody in the room in front of whom they can't, and their eyes say who.",
    "They ask a question back that the hero would rather not be asked in front of these people.",
    "They name a price, and it isn't money: a favor, an apology, or somebody's name.",
    "A third person takes the hero's side, loudly, and that's the last person whose help they needed.",
    "They take it for a threat, step back, and call a name over their shoulder.",
    "They agree, much too fast, and it's clear that they'll do the opposite.",
    "They're hurt by it. It was about something that they don't talk about, and the hero couldn't have known.",
    "It has reached the wrong ears: at the next table, somebody gets up, pays and leaves in a hurry.",
    "They've stopped listening halfway: something behind the hero has caught their eye, and they don't like it.",
    "They send for somebody who's responsible for this sort of thing, and who is in no good mood.",
    "They mistake the hero for somebody else, and it's somebody who owes them something.",
    "They say no, kindly, and give a reason, and the reason is a good one.",
)
MOVING = (
    "Something tears, and it isn't the rope: it's the hero's cloak, strap or sleeve, and a piece of it stays behind.",
    "It holds, and holds, and then it doesn't, and everybody within a hundred yards knows it.",
    "The hero gets half of the way and can't go on or back without help, or without making a noise.",
    "A foot comes down on the one thing on the floor that rolls.",
    "Something falls out of the hero's pack, and it falls a long way, and rings at every step.",
    "Somebody looks up at exactly the wrong moment. For a breath they only stare.",
    "A dog has woken up. It isn't barking yet. It's making up its mind.",
    "It works, but on the wrong side: the hero ends up where they didn't want to be.",
    "It costs more strength than it should: the hands shake afterward, and there's another one just like it ahead.",
    "The thing gives way in one piece and comes down with the hero, and blocks the way.",
    "Somebody hurries to help, pulls at the wrong end, and makes it worse.",
    "The hero is in time to see it shut, leave or sink, and not in time to do anything about it.",
    "There's a second lock, step or guard behind the first, and nobody has mentioned it.",
    "It can be seen now that somebody has tried. Whoever comes by next will see it, too.",
    "The ground is wet, and the hero sits down in it, in front of people.",
    "It goes wrong so quietly that the hero only notices when a light moves toward them.",
)
KNOWING = (
    "The hero remembers it, and it was the other one: the word, the sign, the saint. They've said the wrong name aloud.",
    "Somebody who knows better is standing within earshot, and can't keep it to themselves.",
    "It comes back to the hero only as far as the teacher's voice, and how cross it was.",
    "Two stories are told about this, and they can't both be true, and the hero can't say which one is.",
    "It looks like something that the hero knows well, and it behaves quite differently.",
    "The hero has touched it while thinking, and it's warmer than it was.",
    "The book, sign or wound says something, and the line that matters is the one that can't be made out.",
    "Someone asks the hero to explain it to everybody, now, and they're all listening.",
    "It answers. Not in words, and not to the question.",
    "The remedy, prayer or rule that comes to mind is for something else, and it has begun to do that.",
    "Somebody believes the hero's first guess at once, and runs off to act on it.",
    "It's older than it ought to be, or newer. Something about it has been faked, and the hero can't say what.",
)
_BY_SKILL = {
    **dict.fromkeys(("investigation", "perception", "survival"), LOOKING),
    **dict.fromkeys(("persuasion", "deception", "intimidation", "insight", "performance", "animal handling"), TALKING),
    **dict.fromkeys(("stealth", "sleight of hand", "athletics", "acrobatics"), MOVING),
    **dict.fromkeys(("arcana", "history", "religion", "nature", "medicine"), KNOWING),
}  # fmt: skip


def trouble_for(skill: str, campaign_id: int, moves: int) -> str:
    """For the storyteller, when a check has failed: what goes wrong, this time. In turn, so that none of it comes twice in an evening."""
    those = _BY_SKILL.get(skill.casefold())
    if not those:
        return ""
    order = list(those)
    random.Random(f"{campaign_id}:{skill.casefold()}").shuffle(order)
    return (
        f"This is what goes wrong here: {order[moves % len(order)]} Fit it to this place and to who is here, in plain words of your own, or take something just as definite. "
        "The words “nothing out of the ordinary” don't come up."
    )
