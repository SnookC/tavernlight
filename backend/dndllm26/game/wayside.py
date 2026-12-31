"""What a quiet road has to show: small meetings, hazards and wonders, none of them a fight unless the hero
makes one of it. All of it is written for this game.

A journey used to be either an ambush or nothing at all. Now one quiet journey in three comes upon one of
these, and none comes twice in a campaign while there are others."""

from __future__ import annotations

import json
import random

from sqlmodel import Session, col, select

from dndllm26.db.models import GameEvent, Turn, WorldState

MET = "wayside_met"
ONE_IN = 3  # one quiet journey in three has something to show

ANY = "any"
# key: (the lands it belongs to, what the hero comes upon, what the GM knows of it)
WAYSIDES: dict[str, tuple[str, str, str]] = {
    "two_carts": (ANY, "two carts stuck nose to nose on a narrow stretch, their drivers playing cards to settle who backs up",
                  "They've been at it since yesterday, and by now neither wants it to end."),
    "bride": (ANY, "a bride in full dress, walking fast, shoes in her hand",
              "She isn't running from the wedding. She's running to a different one, and is late."),
    "salt_man": (ANY, "a man sowing salt along the edge of the road, very evenly",
                 "It keeps something on the far side of it. He's run out, and there's a mile still to go."),
    "toll_child": (ANY, "a girl of eight behind a plank across the road, asking a toll of one good story",
                   "She writes them all down. One in her book is about somebody the hero knows."),
    "letter": (ANY, "a letter nailed to a milestone, addressed to 'whoever comes third'",
               "Two others have passed. It holds a key, and the name of an inn a day ahead."),
    "old_soldiers": (ANY, "two old men in the uniforms of opposite sides, sharing a bench and a pie",
                     "They meet each year where they once tried to kill each other. A third seat is empty this time."),
    "well": (ANY, "a wayside well with forty names scratched on the rim, the last one still wet",
             "Those who drink here and scratch their name sleep without dreams that night. Not everybody wants that."),
    "surveyors": (ANY, "surveyors with chains and little flags, measuring where a road will run through a farm",
                  "The farm isn't on their map. The farmer is, as 'obstacle'."),
    "horse": (ANY, "a saddled horse standing quite still, with a purse tied to the saddle and nobody near",
              "It's waiting for its rider, who is up a tree not far off, and too proud to call."),
    "auction": (ANY, "an auction in the middle of nowhere: one auctioneer, one lot, no bidders",
                "The lot is a locked box. He's been told to sell it to the first who doesn't ask what's in it."),
    "preacher": (ANY, "a preacher haranguing an empty field with great skill",
                 "He's rehearsing. Tomorrow he has to tell a town that he was wrong."),
    "gallows": (ANY, "a gallows with a fresh rope and a sign: 'Back at noon'",
                "The hangman has gone to look for proof that the man is innocent. The man is waiting, unguarded."),
    "piper": (ANY, "a boy with a pipe and eleven geese in step behind him",
              "The geese aren't his. Whoever owns them is an hour behind, with a stick."),
    "mirror_seller": (ANY, "a pedlar with a tall mirror on his back, which shows the road as it was yesterday",
                      "It's for sale, for almost nothing, as yesterday it showed something following him."),
    "mourners": (ANY, "a funeral with six bearers, a priest and nobody else, who ask the hero to walk along as a friend",
                 "Nobody knew the dead woman. She paid for all of it, and for a dinner for whoever comes."),
    "wager": (ANY, "a man standing on one leg beside the road, sweating",
              "If he lasts till sunset he wins back his house. The other party is watching from a tent, with a trumpet."),
    "lost_noble": (ANY, "a very well dressed young man who asks, politely, which way is out",
                   "He has never been anywhere without a coach. People are looking for him, not all of them kindly."),
    "bees": ("grassland forest hills", "a swarm of bees in the shape of a person, sitting on a stile",
             "They're moving house, and would like to be told where there's clover."),
    "scarecrow": ("grassland", "a field of forty scarecrows, all facing the road, one of them with its hat raised",
                  "The farmer moves one every night, to give his wife something to laugh at. He hasn't moved that one."),
    "haywain": ("grassland", "a hay wagon that's snoring", "Under the hay is a deserter who'll do nearly anything not to be woken by a "
                "bugle again."),
    "hill_race": ("grassland hills", "a village rolling a cheese down a hill and chasing it, for reasons lost to time",
                  "Strangers may join. The prize is the cheese, and the right to settle one quarrel."),
    "kites": ("grassland hills coast", "a dozen children flying kites with letters tied to the tails",
              "The letters are to fathers at the war. One kite has come down with an answer on it."),
    "plough": ("grassland", "a ploughman standing over a furrow he won't finish",
               "He's turned up a mosaic floor: a face, very beautiful, and it's plainly his daughter's."),
    "gate": ("grassland hills", "a gate standing alone in a field, with no fence, and a worn path that goes round it",
             "Everybody walks round it, and always has. Whoever goes through it comes out an hour later than they went in."),
    "woodcutter": ("forest", "a woodcutter apologising to a tree", "It has asked him to wait until the nestlings have flown, and the lord's "
                   "steward won't believe him."),
    "red_thread": ("forest", "a red thread tied from tree to tree, off the path and into the wood",
                   "A woman winds it out each morning so that her blind father can walk to the stream. Today it's been cut."),
    "charcoal": ("forest hills", "charcoal burners who offer stew and won't say what's in the third kiln",
                 "It's a runaway from the next town, hiding till the smoke clears in both senses."),
    "stag": ("forest", "a white stag with a hunting horn hung in its antlers", "It's looking for somebody to give the horn to. Hunters "
             "are half a mile behind, and they're its brothers."),
    "swing": ("forest", "a swing, moving, with nobody on it", "It belongs to a small ghost who doesn't know that she's one, and who counts "
              "very well to ten."),
    "ring_of_caps": ("forest swamp", "a ring of mushrooms with a tiny table laid for five, and a sixth place just added",
                     "It's a real invitation. The food is safe. The conversation is about the hero's shortcomings."),
    "honey_bear": ("forest hills mountains", "a brown bear with its head stuck in a crock",
                   "It'll follow whoever gets it out, for a day, at a respectful distance."),
    "ladder": ("forest", "a ladder against the tallest oak, with someone at the top describing the view to someone at the bottom",
               "The one below was the lookout for thirty years, and can't climb any more. Smoke, says the one above. That's new."),
    "standing_stones": ("hills", "nine standing stones where the map has eight", "The ninth is a stone giant having a rest, who'd "
                        "sooner nobody made a fuss."),
    "echo": ("hills mountains", "an echo that answers with better words", "It was a poet. It would love to hear any news of rhyme."),
    "dry_wall": ("hills", "a woman building a dry-stone wall in a perfect circle, with herself on the inside",
                 "She was told to stay out of trouble for a year and a day, and she takes people at their word."),
    "shepherd_flute": ("hills mountains", "a flock with no shepherd that parts neatly to let the hero through",
                       "The shepherd's down a sinkhole, whistling the orders, and getting hoarse."),
    "rope_bridge": ("mountains hills", "a rope bridge with a note: 'One at a time. It counts.'",
                    "It does. The bridge has let 9,999 people over, and nobody knows what it does at ten thousand."),
    "avalanche_bell": ("mountains arctic", "a hut with a bell and an old man with a finger to his lips",
                       "The slope above is about to go. He's waited three days for travellers to pass, in silence."),
    "eagle_post": ("mountains", "an eagle that drops a parcel at the hero's feet, looks at them, and clearly sees its mistake",
                   "The parcel is for a hermit two peaks away. The eagle would take a biscuit, and directions."),
    "goat_judge": ("mountains hills", "two shepherds arguing a case before a goat, which is wearing a chain of office",
                   "The goat has never yet been wrong. It's looking at the hero as if it needed a witness."),
    "wisp_lantern": ("swamp", "a light over the marsh that keeps politely to the safe path",
                     "It drowned somebody once and has been making up for it ever since. It'd like that known."),
    "stilt_walker": ("swamp", "a postman on stilts, up to his ankles, who asks what year it is",
                     "He took a short cut in his grandfather's day. The letters are still dry."),
    "frogs": ("swamp", "a thousand frogs falling silent, one after another, in a line towards the hero",
              "Something large is walking on the bottom. It passes by, and only wants to go to the sea."),
    "peat": ("swamp", "peat cutters who've dug up a boat, with oars shipped and a lamp still burning",
             "It goes where it's told. The last person to tell it anything said 'home', and never got there."),
    "bottle": ("coast water", "a bottle with a message: 'Disregard my last'", "Somewhere on this shore lies the first bottle. It says "
               "where a ship went down, and with what."),
    "tide_table": ("coast", "a long table laid for a feast on the sand, below the line of the tide",
                   "It's laid every year for those who were lost at sea. This year two chairs have been sat in."),
    "whale": ("coast", "a small whale on the beach, and a whole village passing buckets",
              "They need two more pairs of hands before the tide turns. Its mother is out beyond the bar, singing."),
    "lamp_wreckers": ("coast", "a woman walking the cliff with a lamp, up and down, up and down",
                      "Her family used to lure ships with it. She does it now to bring them in, and nobody trusts the light."),
    "ferry_ghost": ("water", "a rowing boat with a dog in it, keeping pace, and quite dry",
                    "The dog's master went in a mile back, and is holding on to a buoy."),
    "becalmed": ("water", "a flat calm, and another ship half a mile off with everybody on deck fast asleep",
                 "It's a cargo of poppies, split open. They'll wake up on the rocks unless someone goes over."),
    "caravan_bells": ("desert", "camel bells, all night, coming closer, and in the morning no tracks",
                      "It's a caravan that never arrived. It's glad of company, and leaves a full waterskin by the fire."),
    "buried_man": ("desert", "a man buried to the neck, reading a book that he turns with his nose",
                   "It's a cure for his back, he says. The people who buried him said the same thing, and laughed."),
    "glass_flowers": ("desert", "a garden of glass flowers where lightning struck the dunes, and a gardener dusting them",
                      "He's waiting for the next storm. He knows to the minute when it will come: before dark."),
    "mirage": ("desert", "a mirage of a city, with one very real donkey walking out of it",
               "The donkey knows the way back in. The city's gates are only open while someone believes in it."),
    "ice_fisher": ("arctic", "an old woman fishing through the ice, who asks the hero to hold the line a moment",
                   "Whatever's on it is much too big. She has been waiting for somebody with two hands and no hurry."),
    "snow_people": ("arctic", "a family of snow people, father, mother and three small ones, two days' walk from any house",
                    "One of the small ones is new since this morning. There are footprints leading to it, and none away."),
    "sledge_dogs": ("arctic", "eight sledge dogs in harness with no sledge, sitting in a row like a jury",
                    "Their driver is under the snow, alive, a hundred paces back. They've gone for help, and this is it."),
    "warm_stone": ("arctic mountains", "a ring of green grass in the snow, with a warm stone in the middle",
                   "It's a dragon's egg, abandoned or minded, and it's a very good place to spend the night. Once."),
    "knocking": ("underground", "a knocking in the rock that answers back, in the same number",
                 "It's a miner's spirit who counts people in and out. By its count there's one more here than the hero thinks."),
    "underground_orchard": ("underground", "a small orchard in the dark, white apples, neatly pruned",
                            "The gardener is blind, shy and very old, and would be glad to hear what colour they are."),
    "candle_shrine": ("underground", "a shrine with a hundred dead candles and one that's lit",
                      "It goes out when somebody nearby tells a lie."),
    "queue": ("town", "a long queue outside a door, with nobody at the front who knows what it's for",
              "It started as a joke two days ago. Behind the door a bewildered man is about to open a shop after all."),
    "statue_cleaner": ("town", "a woman washing a statue's face and telling it the news",
                       "It's her husband. A basilisk did it, and she's nearly saved enough."),
    "duel_umbrellas": ("town", "two gentlemen about to fight a duel with umbrellas, as swords are forbidden here",
                       "They need a second who hasn't been bribed. The quarrel is over a line in a poem."),
}  # fmt: skip


def fitting(land: str) -> list[str]:
    return [
        key for key, (lands, _seen, _known) in WAYSIDES.items()
        if lands == ANY or land in lands.split()
    ]  # fmt: skip


def _met(session: Session, campaign_id: int) -> list[tuple[int, dict]]:
    return [
        (event.id or 0, json.loads(event.payload_json))
        for event in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == MET)
            .order_by(col(GameEvent.id))
        )
    ]


def come_upon(session: Session, campaign_id: int, action: str, *, trouble: bool, note: int) -> None:
    """A journey begins: choose what it comes upon, if anything. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.wilds import land_of

    # `note` is the journey's own number: the same journey asked twice gets the same answer.
    # (Not simply the number's remainder: a journey takes three turns, so that would never change.)
    if trouble or random.Random(f"{campaign_id}:{note}:quiet").randrange(ONE_IN):
        return  # something worse is on its way (road.py), or nothing at all
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    land = land_of(action, state.current_location if state else "")
    before = [one["key"] for _id, one in _met(session, campaign_id)]
    choices = fitting(land)
    fresh = [key for key in choices if key not in before] or choices
    key = random.Random(f"{campaign_id}:{note}:wayside").choice(fresh)
    add_event(session, campaign_id, MET, {"key": key})


def wayside_line(session: Session, campaign_id: int) -> str:
    """For the GM, while the journey is being told: what the party comes upon."""
    seen = _met(session, campaign_id)
    if not seen:
        return ""
    told = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "dm_response")
        .order_by(col(GameEvent.id).desc())
    ).first()
    at, one = seen[-1]
    if told and told > at or one["key"] not in WAYSIDES:
        return ""
    _lands, what, known = WAYSIDES[one["key"]]
    return (
        f"On the way the party comes upon {what}. Make this the scene: show it, let them speak if there's "
        f"somebody to speak, and stop where the hero can do something about it. It isn't a fight, and the journey isn't "
        f"over yet. Only you know this, until the hero finds it out: {known}"
    )


def last_note(session: Session, campaign_id: int) -> int:
    from dndllm26.game.road import NOTE_PREFIX

    return session.exec(
        select(Turn.id)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "System",
               col(Turn.content).startswith(NOTE_PREFIX))
        .order_by(col(Turn.id).desc())
    ).first() or 0  # fmt: skip
