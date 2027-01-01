"""The voices in a hero's head. Two of them at most, and they only speak up when there's something to say. Whoever
gives in to one plays their hero as they are, flaws and all, and for that the 2024 rules have Heroic Inspiration.

A voice never decides anything. It says a line under the scene, and has a move ready that the player can take or
leave."""

from __future__ import annotations

from dataclasses import dataclass
import random
import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Turn
from dndllm26.game.evening.common import hero_of, keep, latest

VOICES, HEARD, GAVE_IN = "inner_voices", "inner_whisper", "inner_gave_in"
MOST = 2
REST = 3  # scenes between two whispers


@dataclass(frozen=True, slots=True)
class Whisper:
    when: str  # what the scene has to speak of
    line: str
    move: str  # what giving in looks like, in the player's own words


@dataclass(frozen=True, slots=True)
class Voice:
    key: str
    name: str
    told: str
    whispers: tuple[Whisper, ...]


INNER = (
    Voice("greed", "Greed", "Counts other people's money for them.", (
        Whisper(r"\bcoins?\b|\bpurse\b|\bgold\b", "Nobody has counted those. I've checked.", "I pocket a few of the coins while nobody's looking."),
        Whisper(r"\bchest\b|\bstrongbox\b|\bcoffer\b", "A chest is only a question with a lid on it.", "I open the chest, whoever it belongs to."),
        Whisper(r"\bring\b|\bnecklace\b|\bamulet\b|\bjewel\w*|\bgems?\b", "That would look better on us. Most things would.", "I ask, as if it didn't matter, what that piece is worth."),
        Whisper(r"\breward\b|\bpay\b|\bpayment\b", "They said the first number that came to them. So can you.", "\"Double it, and we'll say no more about it.\""),
        Whisper(r"\bmerchant\b|\bstall\b|\bshop\b", "He has put the good ones at the back. They always do.", "\"And now show me the ones that you don't show people.\""),
        Whisper(r"\bbod(?:y|ies)\b|\bcorpse\b|\bdead\b", "He won't be needing the boots.", "I go through the dead one's pockets."),
        Whisper(r"\bsilver\b|\bcandlesticks?\b|\bgoblets?\b", "One candlestick looks lonely. None at all looks tidy.", "I slip a piece of the silver under my cloak."),
        Whisper(r"\bgift\b|\boffers? you\b|\bhands you\b", "Take it. Then look as if there ought to be another.", "I take it, and I look at their other hand."),
        Whisper(r"\bpoor\b|\bbeggar\b|\bhungry\b", "If we give him one, he'll want one tomorrow too.", "I tell the beggar that I've got nothing, and I jingle as I walk off."),
        Whisper(r"\btemple\b|\bshrine\b|\baltar\b", "The gods don't use it. I've watched that plate for an hour.", "I see what people have left on the altar, and whether it's heavy."),
    )),
    Voice("pride", "Pride", "Has read what people will say about you one day.", (
        Whisper(r"\blaugh(?:s|ed|ing|ter)?\b|\bsnickers?\b|\bsmirks?\b", "They're laughing. Nobody has laughed at us and had a nice evening.", "\"Say that again. Slowly, so that they can hear it in the back.\""),
        Whisper(r"\bwho are you\b|\bstranger\b|\bnever heard of\b", "They don't know who we are. That can be put right.", "I tell them who I am, at some length."),
        Whisper(r"\bkneel\b|\bbow\b|\bbows\b|\bthrone\b", "We don't bow. We nod, and they're welcome to it.", "I stay on my feet, and look them in the eye."),
        Whisper(r"\bhelp you\b|\bneed help\b|\blet me\b", "We don't need help. We've never needed help. Put it down and lift it properly.", "\"Thank you, no. I'll do it alone.\""),
        Whisper(r"\bimpossible\b|\bnobody has ever\b|\btoo dangerous\b|\bcan't be done\b", "Nobody ever has. Yet.", "\"Watch me.\""),
        Whisper(r"\borders?\b|\bcommands?\b|\bdemands?\b", "Was that an order? It had the shape of one.", "\"Try that again, as a question.\""),
        Whisper(r"\bsongs?\b|\bbard\b|\btale\b|\bstory\b", "There should be a song. It should have your name in the chorus.", "I correct the story, in my favor."),
        Whisper(r"\bapolog\w+|\bsorry\b", "Somebody ought to apologize, and I don't think that it's us.", "I wait for an apology, with my arms crossed."),
        Whisper(r"\bduel\b|\bchallenge\w*", "Yes. Say yes. Say it before they've finished asking.", "\"Name the place.\""),
        Whisper(r"\bboots?\b|\bmud\b|\brags\b|\btorn\b", "We can't be seen like this. People will think that we're like this.", "I put my clothes in order before I do anything else."),
    )),
    Voice("fear", "Fear", "Has thought of it already, whatever it is.", (
        Whisper(r"\bdark(?:ness)?\b|\bshadows?\b|\bblack\b", "There's something in there. There's always something in there. That's what it's for.", "I light everything that burns before I take another step."),
        Whisper(r"\bdoor\b", "Listen first. Then listen again. Then go home.", "I put my ear to the door and wait for a good long while."),
        Whisper(r"\bgrowl\w*|\bhowl\w*|\broar\w*|\bsnarl\w*", "That was an animal. It was a big one. It knows our name.", "I back away, slowly, with my face to it."),
        Whisper(r"\bcliff\b|\bledge\b|\bbridge\b|\bdrop\b|\bheights?\b", "Don't look down. You looked down. I said don't.", "I get on my hands and knees and crawl."),
        Whisper(r"\bblood\b", "That used to be inside somebody.", "I look for the quickest way out, before I look at anything else."),
        Whisper(r"\bstairs?\b|\bcellar\b|\bcrypt\b|\btomb\b", "Nobody has ever gone down there for something nice.", "\"After you. I insist.\""),
        Whisper(r"\balone\b|\bsilen(?:t|ce)\b|\bquiet\b", "It's too quiet. It was too loud before. It has never once been right.", "I call out, to hear whether anybody's there."),
        Whisper(r"\bsmiles?\b|\bsmiling\b|\bfriendly\b", "Why's he smiling? What does he know?", "I take a step back and keep one hand on my weapon."),
        Whisper(r"\bwater\b|\briver\b|\bsea\b|\blake\b", "We can't see the bottom. The bottom can see us.", "I look for a way around the water."),
        Whisper(r"\bguards?\b|\bsoldiers?\b|\bpatrol\b", "They're looking for us. I don't know what for. They'll know.", "I turn up my collar and take the long way around the guards."),
    )),
    Voice("mercy", "Mercy", "Would like everybody to go home.", (
        Whisper(r"\bbegs?\b|\bplead\w*|\bon (?:his|her|their) knees\b|\bplease\b", "He means it. Look at his hands.", "I let them go."),
        Whisper(r"\bwounded\b|\bbleeding\b|\bhurt\b|\binjured\b", "You've got a bandage. They've got a hole. It isn't complicated.", "I kneel down and see to the wound."),
        Whisper(r"\bchild(?:ren)?\b|\bboy\b|\bgirl\b", "Somebody should ask that child when it last ate.", "I share what I've got to eat with the child."),
        Whisper(r"\bprisoner\b|\bcaptive\b|\bchains?\b|\bcage\b", "The key's on that hook. I'm only mentioning it.", "I look for a way to set them free."),
        Whisper(r"\bbeggar\b|\bpoor\b|\brags\b", "One coin. We'd only have spent it.", "I give the beggar a silver piece and ask for their name."),
        Whisper(r"\bweep\w*|\bcr(?:y|ies|ying)\b|\btears?\b|\bsobs?\b", "Don't say anything. Sit down next to them.", "I sit down beside them and say nothing for a while."),
        Whisper(r"\bdog\b|\bcat\b|\bhorse\b|\bdonkey\b|\bbird\b", "That animal has had a hard day.", "I hold out my hand to the animal and let it make up its mind."),
        Whisper(r"\bgoblins?\b|\bbandits?\b|\bthief\b|\bthieves\b", "Somebody was fond of that one once. His mother, for a start.", "\"Put it down, and nobody gets hurt. You neither.\""),
        Whisper(r"\bgraves?\b|\bburied\b|\bdead\b", "Say something for them. It needn't be long.", "I say a few words for the dead."),
        Whisper(r"\bcold\b|\brain\b|\bsnow\b", "You've got a cloak. They haven't.", "I give them my cloak."),
    )),
    Voice("wrath", "Wrath", "Has been counting to ten since breakfast, and is at nine.", (
        Whisper(r"\blaugh(?:s|ed|ing|ter)?\b|\bsneers?\b|\bsmirks?\b|\bmocks?\b", "Nine.", "I knock the drink out of their hand."),
        Whisper(r"\blie(?:s|d)?\b|\blying\b|\bliar\b", "He's lying, and he isn't even trying. That's the part I mind.", "I take them by the collar. \"Once more. And the truth, this time.\""),
        Whisper(r"\btable\b", "That table's very turnable.", "I turn the table over."),
        Whisper(r"\bdoor\b|\bgate\b", "It's locked, or it isn't. My boot would like to know.", "I kick the door in."),
        Whisper(r"\bwaits?\b|\bwaiting\b|\bin a moment\b|\bpatien\w+", "We've waited. That was it. That was the waiting.", "\"Now.\""),
        Whisper(r"\bguards?\b|\bsoldiers?\b", "There are only so many of them.", "I walk straight at them and don't slow down."),
        Whisper(r"\bthreat\w*|\bwarns?\b|\bor else\b", "Oh, good.", "\"Or else what?\""),
        Whisper(r"\bchild(?:ren)?\b|\bold (?:man|woman)\b|\bhits?\b|\bstrikes?\b", "He did that to somebody smaller. Let's be somebody bigger.", "I step in between, and I'm not polite about it."),
        Whisper(r"\blord\b|\bnoble(?:man|woman)?\b|\bbaron\w*", "He has never once been shouted at. You can hear it.", "I tell His Lordship what I think of him, in front of everybody."),
        Whisper(r"\bsmall\b|\bpolite\w*|\bsmiles?\b", "I don't like how calm everybody is.", "I bang my fist on the nearest thing and ask what's really going on."),
    )),
    Voice("curiosity", "Curiosity", "Would only like to know what it does.", (
        Whisper(r"\blever\b|\bswitch\b|\bwheel\b|\bhandle\b", "It's a lever. Somebody went to the trouble of making it pullable.", "I pull the lever."),
        Whisper(r"\bbooks?\b|\bscroll\b|\bjournal\b|\bletters?\b", "We could read only the last page.", "I read it, although nobody has said that I may."),
        Whisper(r"\bdoor\b|\bcurtain\b", "It has got another side. Somebody has put a door in front of that, which is rude.", "I open it and look."),
        Whisper(r"\brunes?\b|\bsymbols?\b|\bcarv\w+|\binscri\w+", "Say it out loud. What's the worst that it can say back?", "I read the signs out loud."),
        Whisper(r"\bbutton\b|\bglow\w*|\bhum(?:s|ming)?\b|\bpuls\w+", "It's glowing. Things that glow want to be touched, or else they'd be grey.", "I touch the thing that glows."),
        Whisper(r"\bpotion\b|\bvial\b|\bbottle\b|\bflask\b", "We can find out what it is by drinking a small one. That's called science.", "I take a very small sip."),
        Whisper(r"\bsecret\b|\bwhisper\w*|\bhush\w*", "They stopped talking when we came in. So it's either very bad, or a cake.", "I ask straight out what they were whispering about."),
        Whisper(r"\bwell\b|\bhole\b|\bpit\b|\bshaft\b", "How deep, do you think? We've got a stone.", "I drop a stone in and count."),
        Whisper(r"\bstatues?\b|\bmask\b|\bpainting\b|\bportrait\b", "Its eyes have moved. Or they haven't, and that's interesting too.", "I go up close and look it in the eyes."),
        Whisper(r"\bstrange\b|\bodd\b|\bpeculiar\b", "Oh, what's THAT.", "I forget what I was doing and have a closer look at it."),
    )),
    Voice("doubt", "Doubt", "Thinks that there's something you've forgotten.", (
        Whisper(r"\btrust\b|\bpromis\w+|\bswears?\b|\bbelieve\b", "People who say “trust me” have generally had to say it before.", "\"Why should I believe a word of that?\""),
        Whisper(r"\bplan\b|\bagree[sd]?\b|\bdeal\b", "It's a good plan. I only count four places where we die.", "I go through the plan again, out loud, from the beginning."),
        Whisper(r"\bfriend\w*|\ball(?:y|ies)\b", "He's being nice. What have we got that he wants?", "\"What's in it for you?\""),
        Whisper(r"\beasy\b|\bsimple\b|\bonly\b", "“Only.” That's how it always starts.", "\"And what aren't you telling me?\""),
        Whisper(r"\bopen\b|\bunlocked\b|\bempty\b", "It's open. Who leaves a thing like that open?", "I look for the trap before I touch anything."),
        Whisper(r"\bleft\b|\bright\b|\bpaths?\b|\bfork\b", "Whichever we take, it'll be the other one.", "I go back and look at both ways once more."),
        Whisper(r"\bgold\b|\breward\b|\bgift\b", "That's too much money for what it is. So it isn't what it is.", "\"That's a lot of money. What happened to the last one who took this job?\""),
        Whisper(r"\bfire\b|\bcandles?\b|\blantern\b", "Did we put out the fire this morning? I'm nearly sure that we put out the fire.", "I go over in my head what I may have left behind."),
        Whisper(r"\bsmiles?\b|\bnods?\b", "She nodded. But how did she nod?", "I watch their face for what they aren't saying."),
        Whisper(r"\bsure\b|\bcertain\w*|\bof course\b", "Nobody who's sure has to say so.", "\"You're sure? Would you put your hand on that?\""),
    )),
    Voice("duty", "Duty", "Stands up straight, also in bed.", (
        Whisper(r"\blaw\b|\bguards?\b|\bmagistrate\b|\bwatch\b", "We should tell somebody. Preferably somebody with a ledger.", "I report the whole thing to the watch, in the right order."),
        Whisper(r"\bpromis\w+|\bsw(?:ore|orn|ear)\b|\boath\b", "You gave your word. I was there. I wrote it down.", "\"I said I would, and so I will.\""),
        Whisper(r"\bhelp\b|\bdanger\b|\bsave\b", "Somebody has to. Look around. It's us.", "\"I'll do it.\""),
        Whisper(r"\bsteal\w*|\bstolen\b|\bthie(?:f|ves)\b", "That isn't ours, and it isn't theirs either.", "I take it back to whoever it belongs to."),
        Whisper(r"\bale\b|\bwine\b|\bdrinks?\b|\btavern\b", "One. And then there's an early start.", "I order water, and go over tomorrow."),
        Whisper(r"\bchild(?:ren)?\b|\bvillagers?\b|\bfarmers?\b", "They can't do it themselves. That's what the armor is for.", "I put myself between them and whatever's coming."),
        Whisper(r"\blate\b|\btired\b|\bsleep\b|\bbed\b", "Sleep is what happens when it's done.", "I take the first watch."),
        Whisper(r"\btemple\b|\bpriest\w*|\bshrine\b", "It wouldn't hurt to kneel for a minute.", "I kneel and say thank you, for today."),
        Whisper(r"\bmess\b|\bbroken\b|\bruins?\b", "We could at least put the chairs back.", "I help to clear up."),
        Whisper(r"\bcaptain\b|\blord\b|\blady\b|\bqueen\b|\bking\b", "Chin up. Heels together. Speak when you're spoken to.", "I salute, and wait until I'm asked."),
    )),
    Voice("mischief", "Mischief", "Has just had an idea, and it's already too late.", (
        Whisper(r"\bguards?\b|\bsoldiers?\b|\bofficial\b", "His helmet's loose. You could turn it around before he noticed.", "I tell the guard that his superior's looking for him, two streets away."),
        Whisper(r"\blord\b|\bnoble\w*|\blady\b|\bbaron\w*", "Curtsy. But too low. And don't come up again.", "I bow so low that it can't possibly be meant."),
        Whisper(r"\bsigns?\b|\bnotices?\b|\bposters?\b", "We've got a pencil.", "I add a line of my own to the notice."),
        Whisper(r"\bcards?\b|\bdice\b|\bgame\b", "We could win honestly. We could also win.", "I swap the dice."),
        Whisper(r"\bsoup\b|\bstew\b|\bsupper\b|\bbread\b", "He has put down his spoon. It's a long way from his hand.", "I move his spoon a little further away each time that he looks up."),
        Whisper(r"\bsleep\w*|\bsnor\w+|\bdozing\b", "Nobody that fast asleep should have eyebrows that even.", "I draw a mustache on the sleeper."),
        Whisper(r"\bserious\w*|\bsolemn\w*|\bsilen(?:t|ce)\b", "Somebody ought to say something unsuitable. I've got three.", "I say the most unsuitable thing that I can think of."),
        Whisper(r"\bname\b|\bwho are you\b", "We could be anybody. We could be the Duchess of Somewhere.", "I give a false name, with a title."),
        Whisper(r"\bgoats?\b|\bchickens?\b|\bgeese\b|\bsheep\b|\bpigs?\b", "There's a gate. There are animals. There's a market day.", "I leave the gate open and walk on, whistling."),
        Whisper(r"\bhats?\b|\bcloak\b|\brobes?\b", "It would fit us. It would fit us over there, by the door.", "I try it on, without asking."),
    )),
)  # fmt: skip
INNERS = {one.key: one for one in INNER}


def voices_of(session: Session, campaign_id: int) -> list[str]:
    return [key for key in latest(session, campaign_id, VOICES).get("voices", []) if key in INNERS]


def choose(session: Session, campaign_id: int, voices: list[str]) -> list[str]:
    """Whom the hero listens to from now on. Nobody at all is fine."""
    wanted = list(dict.fromkeys(voices))
    if any(key not in INNERS for key in wanted):
        raise ValidationError("There's no such voice.")
    if len(wanted) > MOST:
        raise ValidationError(f"{MOST} voices at most. More than that is a tavern.")
    keep(session, campaign_id, VOICES, {"voices": wanted}, alone=True)
    session.commit()
    return wanted


def _last_scenes(session: Session, campaign_id: int, count: int) -> list[Turn]:
    return list(
        session.exec(
            select(Turn)
            .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
            .order_by(col(Turn.id).desc())
            .limit(count)
        ).all()
    )


def _plain(text: str) -> str:
    """What's told, without what somebody says in it: a voice reacts to what's there."""
    return re.sub(r"[“\"][^”\"]*[”\"]", " ", text)


def listen(session: Session, campaign_id: int) -> dict[str, Any] | None:
    """After a scene: does one of them have something to say about it? No commit of its own."""
    from dndllm26.game.combat import active_encounter

    voices = voices_of(session, campaign_id)
    scenes = _last_scenes(session, campaign_id, REST + 1)
    if not voices or not scenes or active_encounter(session, campaign_id):
        return None
    before = latest(session, campaign_id, HEARD)
    if before.get("turn") in {scene.id for scene in scenes[:REST]}:
        return None
    told = _plain(scenes[0].content)
    said = list(before.get("said", []))
    ready = [
        (voice, number)
        for voice in voices
        for number, one in enumerate(INNERS[voice].whispers)
        if f"{voice}:{number}" not in said and re.search(one.when, told, re.I)
    ]
    if not ready:
        return None
    voice, number = random.Random(f"whisper:{campaign_id}:{scenes[0].id}").choice(ready)
    told_ = {"turn": scenes[0].id, "voice": voice, "number": number, "said": [*said, f"{voice}:{number}"][-12:], "open": True}  # fmt: skip
    keep(session, campaign_id, HEARD, told_, alone=True)
    return told_


def whisper(session: Session, campaign_id: int) -> dict[str, Any] | None:
    """What's being whispered just now, under the scene that it's about."""
    from dndllm26.game.inspiration import has_inspiration

    heard = latest(session, campaign_id, HEARD)
    if not heard.get("open") or heard.get("voice") not in voices_of(session, campaign_id):
        return None
    last = _last_scenes(session, campaign_id, 1)
    if not last or last[0].id != heard["turn"]:
        return None
    voice = INNERS[heard["voice"]]
    one = voice.whispers[heard["number"]]
    return {
        "voice": voice.key, "name": voice.name, "line": one.line, "move": one.move,
        "earns": not has_inspiration(hero_of(session, campaign_id)) and _not_today(session, campaign_id),
    }  # fmt: skip


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def _not_today(session: Session, campaign_id: int) -> bool:
    return latest(session, campaign_id, GAVE_IN).get("day") != _day(session, campaign_id)


def answer(session: Session, campaign_id: int, *, give_in: bool) -> dict[str, Any]:
    """Giving in is being oneself: Heroic Inspiration, once a day, and the move to make."""
    from dndllm26.game.inspiration import award_inspiration

    now = whisper(session, campaign_id)
    if now is None:
        raise ConflictError("It's quiet in there just now.")
    heard = latest(session, campaign_id, HEARD)
    keep(session, campaign_id, HEARD, {**heard, "open": False}, alone=True)
    if give_in and now["earns"]:
        award_inspiration(session, campaign_id, f"listened to {now['name']}", whenever=True)
        keep(session, campaign_id, GAVE_IN, {"day": _day(session, campaign_id)}, alone=True)
    session.commit()
    return {"move": now["move"] if give_in else "", "earned": bool(give_in and now["earns"])}


def view(session: Session, campaign_id: int) -> dict[str, Any]:
    return {
        "mine": voices_of(session, campaign_id), "most": MOST,
        "all": [{"key": one.key, "name": one.name, "told": one.told} for one in INNER],
        "now": whisper(session, campaign_id),
    }  # fmt: skip
