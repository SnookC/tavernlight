"""Feelings weigh on the dice, good turns warm people, and a step of a quest isn't a quest."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import NpcMemory, Quest, Turn
from dndllm26.game.influence import edge_from_feelings, good_turn, grateful
from dndllm26.game.npc_memory import record_attitudes
from dndllm26.game.play import _a_step_of, _met
from tests.game.party import make_party
from tests.game.test_gm_quests import _quests, _ready, _turn


def _meets(session: Session, *lines: str) -> int:
    cid = make_party(session, companions=0)
    session.add(Turn(campaign_id=cid, speaker="DM",
                     content='Old Man Harrow leans on his cane. "What do you want?"'))  # fmt: skip
    record_attitudes(session, cid, lines)
    session.commit()
    return cid


def _feeling(session: Session, name: str) -> str:
    session.commit()
    return session.exec(select(NpcMemory.attitude).where(NpcMemory.name == name)).one()


def test_a_friend_is_easier_to_sway_and_an_enemy_harder(engine) -> None:
    with Session(engine) as session:
        cid = _meets(session, "Old Man Harrow: friendly - you mended his fence", "Kael: hostile")
        ask = "Would you come to town with me?"
        assert edge_from_feelings(session, cid, "Persuasion", ask) == (
            "Old Man Harrow is friendly", "")  # fmt: skip
        assert edge_from_feelings(session, cid, "Deception", "I tell Kael it's gold") == (
            "", "Kael is hostile")  # fmt: skip
        assert edge_from_feelings(session, cid, "Stealth", ask) == ("", "")
        assert edge_from_feelings(session, cid, None, ask) == ("", "")
        # Whoever is here counts, not everyone the hero mentions.
        assert edge_from_feelings(session, cid, "Persuasion", "Mister Harrow, Kael sent me")[0]
        lie = "I tell the ghost I'm the new costume lady and that Old Man Harrow sent me"
        assert edge_from_feelings(session, cid, "Deception", lie) == ("", "")
        assert edge_from_feelings(session, cid, "Persuasion", "I tell him that Kael sent me")[0]
        assert edge_from_feelings(session, cid, "Persuasion", "I ask Harrow about Kael")[0]
        # A crowd isn't Old Man Harrow, though he is standing there.
        spirit = "I climb onto the stage and call out: Ghost! How can I help you rest?"
        assert edge_from_feelings(session, cid, "Persuasion", spirit) == ("", "")
        crowd = "I shout to the people walking by that my spices are the best"
        assert edge_from_feelings(session, cid, "Persuasion", crowd) == ("", "")


def test_wary_and_neutral_people_change_nothing(engine) -> None:
    with Session(engine) as session:
        cid = _meets(session, "Old Man Harrow: wary - strangers")
        assert edge_from_feelings(session, cid, "Persuasion", "Please?") == ("", "")


def test_a_good_turn_warms_somebody_a_step_a_day(engine) -> None:
    with Session(engine) as session:
        cid = _meets(session, "Old Man Harrow: wary - strangers")
        told = "Old Man Harrow watches from the doorway as you mend his fence."
        line = good_turn(session, cid, "I fix the broken part of his fence.", told, False)
        assert line == "Old Man Harrow thinks better of you (neutral)."
        assert _feeling(session, "Old Man Harrow") == "neutral"
        assert not good_turn(session, cid, "I help him chop wood.", told, False)  # once a day
        from dndllm26.game.clock import sleep_until_morning

        sleep_until_morning(session, cid)
        line = good_turn(session, cid, "I help him chop wood.", told, False)
        assert "friendly: Advantage" in line
        sleep_until_morning(session, cid)
        assert not good_turn(session, cid, "I help him again.", told, False)  # no further than that


def test_a_failed_or_unkind_deed_warms_nobody(engine) -> None:
    with Session(engine) as session:
        cid = _meets(session, "Old Man Harrow: wary - strangers")
        told = "Old Man Harrow frowns."
        for action, failed in (
            ("I fix his fence.", True),
            ("I pretend to help him and steal his purse.", False),
            ("I ask him about the bridge.", False),
        ):
            assert not good_turn(session, cid, action, told, failed)
        assert _feeling(session, "Old Man Harrow") == "wary"


def test_somebody_you_worked_for_is_a_friend(engine) -> None:
    with Session(engine) as session:
        cid = _meets(session, "Piet Oster: wary")
        grateful(session, cid, "Piet Oster", "you did a good job for them")
        grateful(session, cid, "Wenna Hale", "you did a good job for them")
        assert _feeling(session, "Piet Oster") == _feeling(session, "Wenna Hale") == "friendly"


def test_a_step_of_a_quest_is_not_a_quest_of_its_own(engine) -> None:
    song = Quest(campaign_id=1, title="A Song for a Hard Man", status="active", milestone_reward=0,
                 objective="They say I ran at Harrow Bridge. Find me somebody who was there.")  # fmt: skip
    assert _a_step_of(song, "Find Old Man Harrow", "Speak with Old Man Harrow about Harrow Bridge.")
    cellar = Quest(campaign_id=1, title="Something in the Cellar", status="active",
                   milestone_reward=1, objective="Wenna Hale pays 35 gp when it's gone.")  # fmt: skip
    noises = ("Cellar Investigation", "Look into the strange noises.")
    assert _a_step_of(cellar, *noises, job=True) and not _a_step_of(cellar, *noises)
    assert not _a_step_of(song, "Rescue Sildar", "Free Sildar from the goblins.")
    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "s-0001", quest_started="Rescue Sildar Hallwinter",
              quest_objective="Free Sildar from the goblins of Cragmaw Hideout.")  # fmt: skip
        for number in range(4):
            _turn(session, cid, f"s-01{number}0")
        _turn(session, cid, "s-0201", quest_started="Reach Cragmaw Hideout",
              quest_objective="Find where the goblins sleep.")  # fmt: skip
        assert [title for title, _status in _quests(session, cid)][1:] == [
            "Rescue Sildar Hallwinter"
        ]


def test_finding_somebody_is_done_when_they_talk_to_you() -> None:
    told = 'An old man opens the door. "I\'m Old Man Harrow," he says.'
    assert _met("Find Old Man Harrow", told)
    assert _met("Speak with Old Man Harrow.", told)
    assert _met("Confront Old Man Harrow", told) and _met("Warn Old Man Harrow", told)
    assert not _met("Find Old Man Harrow", "People here speak of Old Man Harrow in whispers.")
    assert not _met("Find a way into the vault", told)
    assert not _met("Rescue Old Man Harrow", told)


def test_talking_a_job_over_with_the_employer_is_no_check() -> None:
    from dataclasses import replace

    from dndllm26.game.rules import _with_the_employer
    from dndllm26.game.schemas import RollDecisionOutput
    from dndllm26.game.types import CampaignContext, WorldSnapshot

    bare = WorldSnapshot("Grand Bazaar", "", "", ())
    world = replace(bare, jobs=("A Song for a Hard Man: Piet Oster, a retired mercenary, pays 10 gp "
                                "when somebody has told the truth in public. Where: a farm.",))  # fmt: skip
    context = CampaignContext(1, "", "", "", (), (), world, ())
    ask = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Persuasion", dc=15)
    assert _with_the_employer(ask, "I tell Piet that Harrow will come if he agrees.", context)
    assert not _with_the_employer(ask, "I ask Piet to pay me half the gold now.", context)
    done = "I go back to Piet, tell him it's done, and ask for my 10 gold."
    assert _with_the_employer(ask, done, context)
    assert not _with_the_employer(ask, done + " I lie about Harrow.", context)
    over = "I tell Piet that the meetings are over and the money is back with its owners."
    assert _with_the_employer(ask, over, context)
    assert not _with_the_employer(ask, "I ask Kael to come with me.", context)
    assert not _with_the_employer(ask, "I tell Piet Harrow agreed.",
                                  replace(context, world=bare))  # fmt: skip


def test_a_quest_ends_in_a_scene_that_has_to_do_with_it(engine) -> None:
    from dndllm26.game.play import _is_about

    herbs = Quest(campaign_id=1, title="Sell herbs for Varrick", status="active",
                  milestone_reward=1, objective="Sell herbs for Varrick to earn gold")  # fmt: skip
    wine = "Wenna Hale's eyes widen as you present the case of fine wine. I'll give you 100 gold for it."
    assert not _is_about(herbs, wine)
    assert _is_about(herbs, wine + " Varrick nods: every last bundle is gone.")
    opening = Quest(campaign_id=1, title="Answer the opening call", status="active",
                    milestone_reward=1, objective="Discover the threat.")  # fmt: skip
    assert _is_about(opening, wine)


def test_somebody_new_is_not_the_friend_from_the_last_scene(engine) -> None:
    with Session(engine) as session:
        cid = _meets(session, "Old Man Harrow: friendly - you mended his fence")
        new = 'I look for Marta Quill, the reeve, and tell her: "I accept your job."'
        assert edge_from_feelings(session, cid, "Persuasion", new) == ("", "")
        assert edge_from_feelings(session, cid, "Persuasion", "I tell him it's too much.")[0]


def test_the_one_who_is_named_is_the_one_who_is_swayed(engine) -> None:
    with Session(engine) as session:
        cid = _meets(session, "Debtor: friendly - you lent him forty gold")
        session.add(Turn(campaign_id=cid, speaker="DM", content=(
            "Nessa Underhill greets you in the yard. “The debtor still owes me interest,” she says. The "
            "Debtor looks at his shoes.")))  # fmt: skip
        session.commit()
        ask = "I put it on her desk. The man owes you nothing any more, Nessa. Please sign it."
        assert edge_from_feelings(session, cid, "Persuasion", ask) == ("", "")
        assert edge_from_feelings(session, cid, "Persuasion", "I tell the debtor to cheer up.")[0]
        assert edge_from_feelings(session, cid, "Persuasion", "Please trust me on this.")[0]


def test_two_people_can_have_one_surname(engine) -> None:
    from dndllm26.game.influence import _named

    assert _named("Old Man Harrow", "Mister Harrow leans on his cane.")
    assert _named("Old Man Harrow", "I ask Harrow about Kael")
    assert not _named("Old Man Harrow", "Pell Harrow eagerly greets you.")
    assert _named("Pell Harrow", "Pell Harrow eagerly greets you.")
    assert _named("Pell Harrow", "Pell nods.")
    assert not _named("Garrick Stone", "What is under that stone lid in the ditch?")
    assert _named("Garrick Stone", "I ask Stone about it.") and _named(
        "Garrick Stone", "hey garrick!"
    )


def test_a_name_dropped_in_talk_isnt_who_is_talked_to(engine) -> None:
    with Session(engine) as session:
        cid = _meets(session, "Runa Skarsgate: friendly - you were polite", "Vex Moss: hostile")
        move = 'I go to Lena Thorn, the wizard, and show her the stones. "Runa pays me 750. Can you do better?"'
        assert edge_from_feelings(session, cid, "Persuasion", move) == ("", "")
        move = 'I go to Vex Moss and show her the stones. "Runa pays me 750. Can you do better?"'
        assert edge_from_feelings(session, cid, "Persuasion", move) == ("", "Vex Moss is hostile")
        move = 'I go to the Grand Bazaar. "Runa, will you pay 800?"'
        assert (
            edge_from_feelings(session, cid, "Persuasion", move)[0] == "Runa Skarsgate is friendly"
        )
