"""Deeds: lasting renown the party earns.

Deeds are worked out from what has happened (fights won, foes slain, dice, coin, quests), and
each one is recorded once, as a "deed_earned" event, the moment it is first earned, so it can
never be lost later. The Journal lists them, and the GM is told the party's renown so the world
can react to it.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import func
from sqlmodel import Session, col, select

from dndllm26.db.models import Combatant, Encounter, GameEvent, Quest, Turn
from dndllm26.game.monsters import kind_of
from dndllm26.game.tally import campaign_tally

EVENT = "deed_earned"


@dataclass(frozen=True)
class Stats:
    fights_won: int
    foes: Counter
    natural_20s: int
    gold_found: int
    quests_done: int
    revived: int
    deadly_win: bool
    stories_told: int = 0
    has_bastion: bool = False
    fortune: int = 0
    jobs_paid: int = 0
    bouts_won: int = 0
    champion: bool = False
    purses_emptied: int = 0
    contests_won: int = 0
    old_places: int = 0
    devices_solved: int = 0
    chests_dug_up: int = 0
    scores_settled: int = 0
    peace_made: int = 0
    stood_by: int = 0
    blade_devoted: bool = False
    run_down: int = 0
    clean_away: int = 0
    ships_bought: int = 0
    houses_robbed: int = 0
    clean_jobs: int = 0
    at_the_table: bool = False
    slipped: bool = False
    ports_seen: int = 0
    far_places: int = 0
    gifts: int = 0
    beasts: int = 0
    worlds_seen: int = 0
    blessed_elsewhere: int = 0
    shopped_in_brass: bool = False
    holds_land: bool = False
    land_rank: int = 0
    land_works: int = 0
    petitions_heard: int = 0
    land_loved: bool = False
    battles_won: int = 0
    wars_written_off: int = 0
    villages_won: int = 0
    beasts_left_lying: int = 0
    greatest_beast: int = 0
    best_trade: int = 0
    one_life: int = 0  # the level of a hero who has only the one

    @property
    def foes_total(self) -> int:
        return sum(self.foes.values())

    def slain(self, keys: Callable[[str], bool]) -> int:
        return sum(count for key, count in self.foes.items() if keys(key))


@dataclass(frozen=True)
class Deed:
    id: str
    title: str
    how: str
    test: Callable[[Stats], bool]


DEEDS: tuple[Deed, ...] = (
    Deed("first_blood", "First Blood", "Win your first fight.", lambda s: s.fights_won >= 1),
    Deed("veteran", "Veteran", "Win 10 fights.", lambda s: s.fights_won >= 10),
    Deed("warlord", "Warlord", "Win 30 fights.", lambda s: s.fights_won >= 30),
    Deed("monster_hunter", "Monster Hunter", "Defeat 25 foes.", lambda s: s.foes_total >= 25),
    Deed(
        "dragonslayer",
        "Dragonslayer",
        "Slay a dragon.",
        lambda s: s.slain(lambda key: key.endswith("dragon")) >= 1,
    ),
    Deed(
        "giant_killer",
        "Giant-Killer",
        "Bring down a giant or an ettin.",
        lambda s: s.slain(lambda key: key == "ettin" or key.endswith("_giant")) >= 1,
    ),
    Deed(
        "troll_burner",
        "Troll-Burner",
        "Kill a troll.",
        lambda s: s.slain(lambda key: key == "troll") >= 1,
    ),
    Deed(
        "undead_bane",
        "Bane of the Dead",
        "Put down 10 undead.",
        lambda s: s.slain(lambda key: kind_of(key) == "undead") >= 10,
    ),
    Deed(
        "against_the_odds",
        "Against the Odds",
        "Win a fight rated Deadly.",
        lambda s: s.deadly_win,
    ),
    Deed(
        "fortunes_favourite",
        "Fortune's Favourite",
        "Roll 5 natural 20s.",
        lambda s: s.natural_20s >= 5,
    ),
    Deed(
        "treasure_seeker",
        "Treasure Seeker",
        "Find 500 gp of coin.",
        lambda s: s.gold_found >= 500,
    ),
    Deed("honest_work", "Honest Work", "Be paid for 5 jobs.", lambda s: s.jobs_paid >= 5),
    Deed(
        "sand", "Sand in Your Boots", "Win a bout in the fighting pit.", lambda s: s.bouts_won >= 1
    ),
    Deed(
        "last_name",
        "The Last Name on the Board",
        "Be the champion of the fighting pit.",
        lambda s: s.champion,
    ),
    Deed(
        "cleaned_out",
        "Cleaned Them Out",
        "Win somebody's whole purse at dice.",
        lambda s: s.purses_emptied >= 1,
    ),
    Deed(
        "toast_of_the_town",
        "Toast of the Town",
        "Win a contest at a feast.",
        lambda s: s.contests_won >= 1,
    ),
    Deed(
        "all_the_feasts",
        "Never Missed a Feast",
        "Win contests at 5 feasts.",
        lambda s: s.contests_won >= 5,
    ),
    Deed(
        "down_and_back",
        "Down and Back Again",
        "Beat the master of an old place.",
        lambda s: s.old_places >= 1,
    ),
    Deed(
        "ten_old_places",
        "Nothing Left to Haunt",
        "Beat the masters of 10 old places.",
        lambda s: s.old_places >= 10,
    ),
    Deed(
        "riddle_me_this",
        "Riddle Me This",
        "Solve a device in an old place.",
        lambda s: s.devices_solved >= 1,
    ),
    Deed(
        "clockwork_mind",
        "A Mind Like Clockwork",
        "Solve 5 devices in old places.",
        lambda s: s.devices_solved >= 5,
    ),
    Deed(
        "x_marks",
        "X Marks the Spot",
        "Dig up a buried chest.",
        lambda s: s.chests_dug_up >= 1,
    ),
    Deed(
        "old_score",
        "An Old Score",
        "Settle it with somebody who got away.",
        lambda s: s.scores_settled >= 1,
    ),
    Deed(
        "open_hand",
        "An Open Hand",
        "Make peace with somebody who swore revenge.",
        lambda s: s.peace_made >= 1,
    ),
    Deed(
        "old_friends",
        "Somebody to Go With",
        "Go with a companion to the place that they spoke of.",
        lambda s: s.stood_by >= 1,
    ),
    Deed(
        "light_fingers",
        "Light Fingers",
        "Get out of a house with something that isn't yours.",
        lambda s: s.houses_robbed >= 1,
    ),
    Deed(
        "like_a_ghost",
        "Like a Ghost",
        "Rob 5 houses without waking anybody.",
        lambda s: s.clean_jobs >= 5,
    ),
    Deed(
        "quiet_table", "The Empty Chair", "Sit down at the Quiet Table.", lambda s: s.at_the_table
    ),
    Deed("open_door", "Gone in the Morning", "Slip out of the town jail.", lambda s: s.slipped),
    Deed(
        "far_away", "Over the Hills", "Walk to one of the far places.", lambda s: s.far_places >= 1
    ),
    Deed(
        "gifted",
        "Something That Can't Be Sold",
        "Be given something at the end of a long road.",
        lambda s: s.gifts >= 1,
    ),
    Deed(
        "every_road",
        "Worn-Out Boots",
        "Walk to all twelve of the far places.",
        lambda s: s.far_places >= 12,
    ),
    Deed(
        "not_there_on_tuesday",
        "It Wasn't There on Tuesday",
        "Go through a door to another world, and come home.",
        lambda s: s.worlds_seen >= 1,
    ),
    Deed(
        "eight_doors",
        "Eight Doors",
        "See every one of the eight other worlds.",
        lambda s: s.worlds_seen >= 8,
    ),
    Deed(
        "perfect_guest",
        "The Perfect Guest",
        "Bring a blessing home from another world.",
        lambda s: s.blessed_elsewhere >= 1,
    ),
    Deed(
        "only_shopping",
        "That's Only Shopping",
        "Buy from under the white awning in the City of Brass.",
        lambda s: s.shopped_in_brass,
    ),
    Deed("the_chair", "The Chair", "Hold a land of your own.", lambda s: s.holds_land),
    Deed("the_hat", "There's a Hat", "Be made a baron or a baroness.", lambda s: s.land_rank >= 1),
    Deed(
        "own_hand",
        "In Their Own Hand",
        "Be a prince or a princess, and have kings write to you.",
        lambda s: s.land_rank >= 4,
    ),
    Deed(
        "hat_in_hand",
        "A Hat in Both Hands",
        "Hear 20 people who wanted a word.",
        lambda s: s.petitions_heard >= 20,
    ),
    Deed(
        "nothing_left_to_build",
        "Even the Statue",
        "Build everything that can be built in a land.",
        lambda s: s.land_works >= 15,
    ),
    Deed(
        "the_field",
        "Seven in the Morning",
        "Win a war for a land of your own.",
        lambda s: s.battles_won >= 1,
    ),
    Deed(
        "framed",
        "Then Has It Framed",
        "Write a letter that's so good that there's no war.",
        lambda s: s.wars_written_off >= 1,
    ),
    Deed(
        "no_second_draft",
        "No Second Draft",
        "Reach level 3 with one life.",
        lambda s: s.one_life >= 3,
    ),
    Deed("still_here", "Still Here", "Reach level 8 with one life.", lambda s: s.one_life >= 8),
    Deed("old_bones", "Old Bones", "Reach level 15 with one life.", lambda s: s.one_life >= 15),
    Deed(
        "no_next_hill",
        "No Next Hill",
        "Have every village that your neighbor had.",
        lambda s: s.villages_won >= 3,
    ),
    Deed(
        "through_fire",
        "Through Fire",
        "Be loved as well as a land can love anybody.",
        lambda s: s.land_loved,
    ),
    Deed(
        "notice_down",
        "Take the Notice Down",
        "Hunt down a beast that has a name.",
        lambda s: s.beasts >= 1,
    ),
    Deed(
        "room_on_the_board", "Room on the Board", "Hunt down five of them.", lambda s: s.beasts >= 5
    ),
    Deed(
        "let_it_lie",
        "Let It Lie",
        "Leave one where it fell, and sit with it a while.",
        lambda s: s.beasts_left_lying >= 1,
    ),
    Deed(
        "not_this_year",
        "Not This Year",
        "Stand up to the End of the Harvest, and be there in the morning.",
        lambda s: s.greatest_beast >= 40,
    ),
    Deed(
        "only_the_pins",
        "Nothing Left but the Pins",
        "Hunt down every beast on the board.",
        lambda s: s.beasts >= 19,
    ),
    Deed("captain", "Captain", "Buy a ship of your own.", lambda s: s.ships_bought >= 1),
    Deed("good_trade", "Buy Low", "Make 1,000 gp on one cargo.", lambda s: s.best_trade >= 1000),
    Deed(
        "every_port",
        "A Friend in Every Port",
        "Put in at all nine ports on the chart.",
        lambda s: s.ports_seen >= 9,
    ),
    Deed("long_legs", "Long Legs", "Run somebody down in a chase.", lambda s: s.run_down >= 1),
    Deed(
        "clean_away",
        "Clean Away",
        "Get away from somebody who chases you.",
        lambda s: s.clean_away >= 1,
    ),
    Deed(
        "of_one_mind",
        "Of One Mind",
        "Win the trust of a weapon with a mind of its own.",
        lambda s: s.blade_devoted,
    ),
    Deed("hearth", "Hearth and Home", "Found a bastion of your own.", lambda s: s.has_bastion),
    Deed("rich", "Well Off", "Have 1,000 gp to your name.", lambda s: s.fortune >= 1_000),
    Deed(
        "merchant_prince",
        "Merchant Prince",
        "Have 10,000 gp to your name.",
        lambda s: s.fortune >= 10_000,
    ),
    Deed(
        "richest",
        "Richest in History",
        "Have 100,000 gp to your name.",
        lambda s: s.fortune >= 100_000,
    ),
    Deed("word_kept", "Word Kept", "Complete 3 quests.", lambda s: s.quests_done >= 3),
    Deed(
        "back_from_the_dead",
        "Back from the Dead",
        "Bring a fallen hero back to life.",
        lambda s: s.revived >= 1,
    ),
    Deed(
        "tale_told",
        "A Tale Told",
        "See a ready-made adventure through to its end.",
        lambda s: s.stories_told >= 1,
    ),
    Deed(
        "teller_of_tales",
        "Teller of Tales",
        "Finish 3 ready-made adventures with one hero.",
        lambda s: s.stories_told >= 3,
    ),
    Deed(
        "whole_shelf",
        "The Whole Shelf",
        "Finish all 12 ready-made adventures with one hero.",
        lambda s: s.stories_told >= 12,
    ),
)
BY_ID = {deed.id: deed for deed in DEEDS}


def _one_life(session: Session, campaign_id: int) -> int:
    from dndllm26.game import one_life
    from dndllm26.game.evening.common import hero_of

    hero = hero_of(session, campaign_id)
    return hero.level if hero and one_life.vowed(session, campaign_id) else 0


def _stats(session: Session, campaign_id: int, deadly_win: bool) -> Stats:
    from dndllm26.game.bastions.house import read

    tally = campaign_tally(session, campaign_id)
    won = [
        item.id
        for item in session.exec(
            select(Encounter).where(
                Encounter.campaign_id == campaign_id, Encounter.status == "victory"
            )
        ).all()
    ]
    foes: Counter = Counter()
    if won:
        for foe in session.exec(
            select(Combatant).where(
                col(Combatant.encounter_id).in_(won),
                Combatant.side == "enemy",
                Combatant.defeated == True,  # noqa: E712 - SQL comparison
            )
        ).all():
            resources = json.loads(foe.resources_json or "{}")
            if not resources.get("fled"):
                foes[str(resources.get("enemy_key") or "")] += 1

    def count(statement) -> int:
        return int(session.exec(statement).one())

    kept: dict[str, list[dict]] = {}
    for kind, payload in session.exec(
        select(GameEvent.event_type, GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id,
            col(GameEvent.event_type).in_(
                [
                    "bout_over",
                    "bout_title",
                    "bones_away",
                    "feast_won",
                    "delve",
                    "chart_found",
                    "nemesis",
                    "bond_done",
                    "chase_over",
                    "ship_log",
                    "journey_log",
                    "crime_log",
                    "spirit",
                ]
            ),
        )
    ).all():
        kept.setdefault(kind, []).append(json.loads(payload or "{}"))
    from dndllm26.game.hunts.run import hunted

    from dndllm26.game.realm.rule import ruled
    from dndllm26.game.worlds.visit import been_through

    doors = been_through(session, campaign_id)
    prey, chair = hunted(session, campaign_id), ruled(session, campaign_id)
    return Stats(
        bouts_won=sum(bool(one.get("won")) for one in kept.get("bout_over", [])),
        champion=any(one.get("held") for one in kept.get("bout_title", [])),
        purses_emptied=sum(one.get("why") == "empty" for one in kept.get("bones_away", [])),
        contests_won=len(kept.get("feast_won", [])),
        houses_robbed=sum(one.get("what") == "job" for one in kept.get("crime_log", [])),
        clean_jobs=sum(
            one.get("what") == "job" and bool(one.get("clean")) for one in kept.get("crime_log", [])
        ),
        at_the_table=any(one.get("what") == "table" for one in kept.get("crime_log", [])),
        slipped=any(one.get("what") == "slipped" for one in kept.get("crime_log", [])),
        ships_bought=sum(one.get("what") == "bought" for one in kept.get("ship_log", [])),
        far_places=len(
            {one["to"] for one in kept.get("journey_log", []) if one.get("what") == "arrived"}
        ),
        gifts=sum(one.get("what") == "given" for one in kept.get("journey_log", [])),
        worlds_seen=doors["worlds"],
        blessed_elsewhere=doors["blessed"],
        shopped_in_brass=bool(doors["shopped"]),
        holds_land=bool(chair["land"]),
        land_rank=chair["rank"],
        one_life=_one_life(session, campaign_id),
        land_works=chair["works"],
        petitions_heard=chair["heard"],
        land_loved=bool(chair["loved"]),
        battles_won=chair["battles"],
        wars_written_off=chair["letters"],
        villages_won=chair["taken"],
        beasts=prey["beasts"],
        beasts_left_lying=prey["left"],
        greatest_beast=prey["greatest"],
        ports_seen=len(
            {one["port"] for one in kept.get("ship_log", []) if one.get("what") == "landed"}
            - {"home"}
        ),
        best_trade=max(
            (
                one["gold"] - one["paid"]
                for one in kept.get("ship_log", [])
                if one.get("what") == "traded"
            ),
            default=0,
        ),
        run_down=sum(
            one.get("mode") == "hunter" and one.get("how") in {"caught", "brought down"}
            for one in kept.get("chase_over", [])
        ),
        clean_away=sum(one.get("how") == "escaped" for one in kept.get("chase_over", [])),
        stood_by=len(kept.get("bond_done", [])),
        blade_devoted=any(one.get("what") == "grew" for one in kept.get("spirit", [])),
        peace_made=sum(
            one.get("what") == "ended" and one.get("how") == "truce"
            for one in kept.get("nemesis", [])
        ),
        scores_settled=sum(one.get("what") == "ended" for one in kept.get("nemesis", [])),
        chests_dug_up=len(kept.get("chart_found", [])),
        devices_solved=sum(
            one.get("what") == "unsealed" and one.get("how") == "solved"
            for one in kept.get("delve", [])
        ),
        old_places=sum(one.get("what") == "won" for one in kept.get("delve", [])),
        fights_won=tally["fights_won"],
        foes=foes,
        natural_20s=tally["natural_20s"],
        gold_found=tally["gold_found"],
        quests_done=count(
            select(func.count())
            .select_from(Quest)
            .where(Quest.campaign_id == campaign_id, Quest.status == "complete")
        ),
        revived=count(
            select(func.count())
            .select_from(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "revived")
        ),
        deadly_win=deadly_win,
        has_bastion=read(session, campaign_id) is not None,
        fortune=tally["fortune"],
        jobs_paid=count(
            select(func.count())
            .select_from(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "job_paid")
        ),
        stories_told=len(
            set(
                session.exec(
                    select(GameEvent.payload_json).where(
                        GameEvent.campaign_id == campaign_id,
                        GameEvent.event_type == "story_finished",
                    )
                ).all()
            )
        ),
    )


def earned_ids(session: Session, campaign_id: int) -> list[str]:
    """Deeds already earned, oldest first."""
    rows = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == EVENT)
        .order_by(col(GameEvent.id))
    ).all()
    ids: list[str] = []
    for payload in rows:
        deed = str(json.loads(payload or "{}").get("deed") or "")
        if deed in BY_ID and deed not in ids:
            ids.append(deed)
    return ids


def award_deeds(
    session: Session, campaign_id: int, *, deadly_win: bool = False, announce: bool = True
) -> list[Deed]:
    """Record any deed newly earned. Returns the new ones. No commit.

    With announce, each new deed is also noted in the story log; a fight passes False and puts
    the news in its own results instead, so it reads in order.
    """
    session.flush()
    have = set(earned_ids(session, campaign_id))
    stats = _stats(session, campaign_id, deadly_win)
    new = [deed for deed in DEEDS if deed.id not in have and deed.test(stats)]
    for deed in new:
        session.add(
            GameEvent(
                campaign_id=campaign_id,
                event_type=EVENT,
                payload_json=json.dumps({"deed": deed.id}),
            )
        )
        if announce:
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=deed_line(deed)))
    if announce:
        from dndllm26.game.fortunes import climb

        climb(session, campaign_id)
    return new


def deed_line(deed: Deed) -> str:
    return f"Deed earned: {deed.title}. {deed.how}"


def campaign_deeds(session: Session, campaign_id: int) -> list[dict[str, object]]:
    """Every deed, earned ones first (in the order earned), for the Journal."""
    have = earned_ids(session, campaign_id)
    rows = [{"id": d, "title": BY_ID[d].title, "how": BY_ID[d].how, "earned": True} for d in have]
    rows += [
        {"id": deed.id, "title": deed.title, "how": deed.how, "earned": False}
        for deed in DEEDS
        if deed.id not in have
    ]
    return rows


def renown(session: Session, campaign_id: int) -> str:
    """A line for the GM: what the hero is known for, or empty."""
    from dndllm26.game.renown import known_for

    return "; ".join(known_for(session, campaign_id))
