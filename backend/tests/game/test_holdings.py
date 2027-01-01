"""Businesses of the hero's own, and letters from the rich."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Campaign, Character, Quest, Turn
from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.clock import sleep_until_morning
from dndllm26.game.fortunes import LADDER, PASSED, climb, fortune
from dndllm26.game.campaigns import add_event
from dndllm26.game.holdings import (
    BY_KEY,
    HOLDINGS,
    WEEK,
    _name_of,
    bought_in_story,
    buy,
    good_day,
    holdings_view,
    mend,
    owned,
    sell,
    take_over,
    week_passes,
    without_buildings,
    without_takings,
)
from dndllm26.game.jobs import open_jobs
from dndllm26.game.market import purse_copper
from dndllm26.game.progression import finish_quest
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.proposals import (
    BACK,
    BOX,
    DAYS,
    LETTERS,
    answer_letter,
    collect_debts,
    letter_view,
    owed,
    waiting,
)
from dndllm26.game.stories.shape import LADDERS
from dndllm26.game.combat import _enemy_template
from dndllm26.game.treasury import BY_NAME as MAGIC
from tests.game.test_fortunes import _rich
from tests.game.test_inspiration import Dice


def _purse(hero: Character) -> int:
    return purse_copper(hero) // 100


def test_every_business_is_whole() -> None:
    assert len(BY_KEY) == len(HOLDINGS) and len({one.title for one in HOLDINGS}) == len(HOLDINGS)
    sold = [one for one in HOLDINGS if one.for_sale]
    assert [one.price for one in sold] == sorted(one.price for one in sold)
    # Nobody has to save up for more than two and a half times what the last one cost.
    assert all(b.price <= 2.5 * a.price for a, b in zip(sold, sold[1:], strict=False))
    for one in HOLDINGS:
        assert one.price % 20 == 0, one.key
        assert bool(one.pitch) == one.for_sale and one.twist.endswith("."), one.key
        assert not one.trouble.endswith(".") and one.trouble[0].islower(), one.key
    average = sum(
        next(part for top, part in WEEK if roll <= top) for roll in range(1, 21)
    ) / 20  # fmt: skip
    assert 95 <= average <= 100


def test_buy_a_stall_and_be_paid_every_week(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "300 gp")
        view = holdings_view(session, cid)
        assert [(one["key"], one["can"]) for one in view["for_sale"]] == [
            ("stall", True), ("bees", True), ("baths", False)]  # fmt: skip
        before = fortune(session, cid)
        assert "5 gp a week" in buy(session, cid, "stall")
        assert _purse(hero) == 200 and fortune(session, cid) == before
        with pytest.raises(NotFoundError):
            buy(session, cid, "stall")
        with pytest.raises(NotFoundError):
            buy(session, cid, "corner")  # not for sale: it comes with a letter
        assert week_passes(session, cid, 1, 6) == []
        assert week_passes(session, cid, 6, 7, Dice(10)) == [
            "The week's takings from The Fruit Stall: 5 gp."]  # fmt: skip
        assert week_passes(session, cid, 7, 22, Dice(20, 3)) == [
            "2 weeks' takings from The Fruit Stall: 12 gp."]  # fmt: skip
        assert _purse(hero) == 217
        assert "sells The Fruit Stall for 90 gp" in sell(session, cid, "stall")
        assert owned(session, cid) == [] and _purse(hero) == 307


def test_trouble_stops_the_money_until_somebody_sees_to_it(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "2000 gp")
        buy(session, cid, "inn")
        news = week_passes(session, cid, 1, 14, Dice(1))
        assert len(news) == 1 and "Trouble at The Second-Best Inn" in news[0]
        assert week_passes(session, cid, 14, 21) == [] and _purse(hero) == 1000
        world = build_campaign_context(session, cid, turn_limit=5)
        told = build_dm_prompt(world, "I look around.", [])[1]
        assert "run by Hob Larder" in told and "guests leave in the night" in told
        mine = holdings_view(session, cid)["owned"][0]
        assert mine["trouble"] and mine["mend"] == 100 and mine["sells_for"] == 500
        mend(session, cid, "inn", in_person=False)
        assert _purse(hero) == 900 and owned(session, cid)[0][1] is False
        with pytest.raises(ConflictError, match="All is well"):
            mend(session, cid, "inn", in_person=False)
        assert week_passes(session, cid, 21, 28, Dice(10)) != []


def test_seven_troubles_and_one_purse(engine) -> None:
    from dndllm26.game.holdings import TROUBLE, mend_all

    with Session(engine) as session:
        cid, hero = _rich(session, "10000 gp")
        with pytest.raises(ConflictError, match="everywhere"):
            mend_all(session, cid)
        for _one in range(2):
            buy(session, cid, next(one["key"] for one in holdings_view(session, cid)["for_sale"] if one["can"]))  # fmt: skip
        mine = [one.key for one, _bad in owned(session, cid)]
        for key in mine:
            add_event(session, cid, TROUBLE, {"key": key})
        session.commit()
        before = _purse(hero)
        prices = sum(one["mend"] for one in holdings_view(session, cid)["owned"])
        assert "open again" in mend_all(session, cid)
        assert _purse(hero) == before - prices
        assert not any(bad for _one, bad in owned(session, cid))


def test_trouble_seen_to_in_person_is_a_job(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "1000 gp")
        buy(session, cid, "inn")
        week_passes(session, cid, 1, 7, Dice(1))
        mend(session, cid, "inn", in_person=True)
        with pytest.raises(ConflictError, match="already promised"):
            mend(session, cid, "inn", in_person=True)
        assert owned(session, cid)[0][1] is True
        assert open_jobs(session, cid)[0]["title"] == "Trouble at The Second-Best Inn"
        quest = session.exec(select(Quest).where(Quest.title.startswith("Trouble at"))).one()
        campaign = session.get(Campaign, cid)
        finish_quest(session, campaign, quest)
        assert owned(session, cid)[0][1] is False and _purse(hero) == 50
        # The next trouble there is a new one, though it has the same name.
        week_passes(session, cid, 7, 14, Dice(1))
        assert owned(session, cid)[0][1] is True
        mend(session, cid, "inn", in_person=True)
        assert open_jobs(session, cid)[0]["title"] == "Trouble at The Second-Best Inn (2)"


@pytest.mark.parametrize("place, move, starts", [
    ("The Second-Best Inn", "Which room did they leave from, Hob, and what did they leave behind?", True),
    ("The Second-Best Inn", "I search the empty rooms.", True),
    ("The Second-Best Inn", "I go to bed.", False),
    ("The Second-Best Inn", "I leave for the market.", False),
    ("Market square", "I go to The Second-Best Inn and see to the trouble there.", True),
    ("Market square", "I ask Hob Larder what is wrong with his guests.", True),
    ("Market square", "What's for sale here, and who has trouble with money?", False),
    ("Market square", "I go to The Second-Best Inn for a beer.", False),
])  # fmt: skip
def test_an_owner_who_looks_into_it_has_taken_it_on(engine, place, move, starts) -> None:
    from dndllm26.db.models import WorldState
    from dndllm26.game.play import prepare_action

    with Session(engine) as session:
        cid, _hero = _rich(session, "1000 gp")
        buy(session, cid, "inn")
        week_passes(session, cid, 1, 7, Dice(1))
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = place
        session.add(state)
        session.commit()
        ready = prepare_action(session, campaign_id=cid, idempotency_key="see", action=move)
        assert bool(open_jobs(session, cid)) is starts
        told = build_dm_prompt(ready.context, move, [])[1]
        assert ("Hob Larder, an innkeeper, pays the hero" in told) is starts
        # Asked, Hob can only say what he has seen; whoever searches can find it.
        assert ("pays a man to moan in the cellar" in told) is (starts and "Hob" not in move)


def test_nothing_is_wrong_so_nothing_is_taken_on(engine) -> None:
    from dndllm26.game.holdings import see_to_it

    with Session(engine) as session:
        cid, _hero = _rich(session, "1000 gp")
        buy(session, cid, "inn")
        assert see_to_it(session, cid, "What is wrong at The Second-Best Inn?") == ""


def test_the_days_bring_the_takings_by_themselves(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "100 gp")
        buy(session, cid, "stall")
        for _ in range(8):
            sleep_until_morning(session, cid)
        said = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert any(
            "Fruit Stall" in line and ("takings" in line or "Trouble" in line) for line in said
        )


def test_a_stall_bought_in_the_story_is_a_business(engine) -> None:
    pay = "I pay Marlon 200 gold for his spice stall."
    told = "Marlon counts the coins twice and hands you a small brass key. “She's yours, stall and all.”"
    with Session(engine) as session:
        cid, hero = _rich(session, "420 gp")
        line = bought_in_story(session, cid, pay, told, ["200 gp"])
        assert "Marlon's Spice Stall is yours" in line and "10 gp a week" in line
        assert owned(session, cid)[0][0].price == 200
        assert bought_in_story(session, cid, pay, told, ["200 gp"]) == ""  # not twice
        assert week_passes(session, cid, 1, 7, Dice(10)) == [
            "The week's takings from Marlon's Spice Stall: 10 gp."]  # fmt: skip
        week_passes(session, cid, 7, 14, Dice(1))
        mend(session, cid, "own:marlon-s-spice-stall", in_person=True)
        assert open_jobs(session, cid)[0]["title"] == "Trouble at Marlon's Spice Stall"


TAM = (
    "Tam Weir’s weathered face breaks into a grin. “Deal!” he exclaims. “You’ve got yourself six barges for "
    "2,800 gold pieces.” He hands over the titles and keys to the barges."
)
TO_TAM = '"2,800 and I take them now? Deal, Tam!" I count out 2,800 gold and shake his hand. I own six barges!'


def test_a_business_on_the_list_can_be_had_for_less(engine) -> None:
    from dndllm26.db.models import WorldState

    with Session(engine) as session:
        cid, _hero = _rich(session, "4000 gp")
        session.add(Quest(campaign_id=cid, title="Barge Purchase", objective="Buy the barges."))
        session.flush()
        line = bought_in_story(session, cid, TO_TAM, TAM, ["2800 gp"])
        assert "Six River Barges" in line and "160 gp a week" in line
        assert [one.key for one, _bad in owned(session, cid)] == ["barges"]
        quest = session.exec(select(Quest).where(Quest.title == "Barge Purchase")).one()
        assert quest.status == "complete"
        assert bought_in_story(session, cid, TO_TAM, TAM, ["2800 gp"]) == ""
        assert session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()


def test_a_song_doesnt_buy_a_fleet_of_barges(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "4000 gp")
        line = bought_in_story(session, cid, TO_TAM, TAM, ["100 gp"])
        assert "5 gp a week" in line and owned(session, cid)[0][0].price == 100


def test_a_purchase_the_game_missed_is_found_again(engine) -> None:
    from dndllm26.game.holdings import found_again

    with Session(engine) as session:
        cid, _hero = _rich(session, "4000 gp")
        add_event(session, cid, "player_action", {"content": TO_TAM})
        session.add(Turn(campaign_id=cid, speaker="Player", content=TO_TAM))
        session.flush()
        session.add(Turn(campaign_id=cid, speaker="DM", content=TAM))
        add_event(session, cid, "inventory_changed", {"gained": [], "lost": ["2800 gp"]})
        session.flush()
        assert "Six River Barges" in found_again(session, cid)
        assert found_again(session, cid) == "" and len(owned(session, cid)) == 1


def test_what_was_bought_and_sold_again_isnt_found_again(engine) -> None:
    from dndllm26.game.holdings import found_again

    with Session(engine) as session:
        cid, _hero = _rich(session, "4000 gp")
        add_event(session, cid, "player_action", {"content": TO_TAM})
        session.add(Turn(campaign_id=cid, speaker="Player", content=TO_TAM))
        session.flush()
        session.add(Turn(campaign_id=cid, speaker="DM", content=TAM))
        add_event(session, cid, "inventory_changed", {"gained": [], "lost": ["2800 gp"]})
        take_over(session, cid, "barges")
        session.commit()
        sell(session, cid, "barges")
        assert found_again(session, cid) == ""


def test_a_bought_place_has_a_proper_name() -> None:
    told = "Your new business venture is off to a promising start. The stall is now yours."
    assert _name_of("I pay Bertrand 200 gold for his stall. Deal!", told) == "Bertrand's Stall"
    assert _name_of("I buy the old mill for 90 gp", "It's yours.") == "The Old Mill"
    assert (
        _name_of("Deal! I buy the stall.", "Marlon's spice stall is yours.")
        == "Marlon's Spice Stall"
    )


@pytest.mark.parametrize(("action", "told", "lost"), [
    ("I pay 500 gp for the stall.", "“It's yours.”", ["500 gp"]),  # there are only 420
    ("I pay for a bun at the bakery.", "The bun is yours.", ["2 cp"]),
    ("I ask Marlon about his spice stall.", "“It could be yours,” he says.", []),
    ("I pay the innkeeper 30 gp for the week.", "“The room is yours.”", ["30 gp"]),
    ("I buy the ruby for 200 gp.", "“It's yours.”", ["200 gp"]),
    ("I pay 200 gp for the stall.", "Marlon shakes his head. “Three hundred.”", ["200 gp"]),
])  # fmt: skip
def test_what_isnt_buying_a_business(engine, action, told, lost) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "420 gp")
        assert bought_in_story(session, cid, action, told, lost) == ""


def test_the_gm_knows_what_is_for_sale_when_asked(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "420 gp")
        world = build_campaign_context(session, cid, turn_limit=5)
        asked = build_dm_prompt(world, "Who would sell a small business to a beginner?", [])[1]
        assert "Forty Hives of Bees, 240 gp, ask Barnaby Comb" in asked
        assert "Forty Hives" not in build_dm_prompt(world, "I look at the sky.", [])[1]
        assert without_buildings(["spice stall", "key"]) == ["key"]


def test_a_place_can_have_a_new_name(engine) -> None:
    from dndllm26.core.errors import ConflictError, ValidationError
    from dndllm26.game.holdings import rename

    with Session(engine) as session:
        cid, _hero = _rich(session, "1200 gp")
        buy(session, cid, "inn")
        buy(session, cid, "stall")
        assert "now called Cora's Corner" in rename(session, cid, "stall", "  cora's   Corner <b>")[
            :200
        ].replace(" b", "")
        assert [one.title for one, _bad in owned(session, cid)][0] == "The Second-Best Inn"
        rename(session, cid, "stall", "Cora's Corner")
        assert owned(session, cid)[1][0].title == "Cora's Corner"
        assert owned(session, cid)[1][0].price == 100
        with pytest.raises(ConflictError, match="already owns"):
            rename(session, cid, "stall", "Second-Best Inn")
        with pytest.raises(ValidationError):
            rename(session, cid, "stall", " ?! ")
        with pytest.raises(Exception, match="own"):
            rename(session, cid, "mint", "My Mint")
        assert "Cora's Corner" in sell(session, cid, "stall")


def test_a_good_day_in_your_own_shop_pays_once_a_week(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "1000 gp")
        buy(session, cid, "inn")
        assert good_day(session, cid, "The market") == ""
        assert "25 gp more than usual" in good_day(session, cid, "The Second-Best Inn, taproom")
        assert good_day(session, cid, "The Second-Best Inn") == "" and _purse(hero) == 25
        for _ in range(7):
            sleep_until_morning(session, cid)
        assert good_day(session, cid, "the second-best inn") != "" or owned(session, cid)[0][1]


def test_counting_the_till_doesnt_pay_twice(engine) -> None:
    told = "Marlon informs you that your stall earned 50 gold pieces today. He hands you the money."
    with Session(engine) as session:
        cid, _hero = _rich(session, "420 gp")
        place = "Marlon's spice stall"
        assert without_takings(session, cid, ["50 gp"], told, place) == ["50 gp"]  # not hers yet
        bought_in_story(
            session, cid, "I buy Marlon's spice stall for 200 gold.", "“It's yours.”", ["200 gp"]
        )
        assert without_takings(session, cid, ["50 gp", "ledger"], told, place) == ["ledger"]
        found = "Under the counter of Marlon's spice stall you find a purse of 5 gp."
        assert without_takings(session, cid, ["5 gp"], found, place) == ["5 gp"]
        world = build_campaign_context(session, cid, turn_limit=5)
        assert "about 10 gp a week" in build_dm_prompt(world, "I look around.", [])[1]


# --- Letters --------------------------------------------------------------------------------------


def test_everybody_on_the_list_writes() -> None:
    assert [one.name for one in LETTERS] == [one.name for one in LADDER]
    for letter in LETTERS:
        assert 2 <= len(letter.answers) <= 3, letter.name
        assert any(one.cost == 0 or one.cost <= 5_000 for one in letter.answers), letter.name
        for one in letter.answers:
            assert not one.holding or not BY_KEY[one.holding].for_sale, one.key
            assert not one.cost or f"{one.cost:,}" in one.what, (letter.name, one.key)
            for item in one.gain:
                name = item.partition(" (")[0]
                assert name in MAGIC or name in {"gold bar"} or "patent" in name, item
            if one.holding:
                assert f"{BY_KEY[one.holding].price:,} gp" in one.what, one.key
            if one.errand and one.errand.foes:
                assert any(_enemy_template(one.errand.foes) in rung for rung in LADDERS.values()) or (
                    _enemy_template(one.errand.foes) == "adult_dragon")  # fmt: skip


def _pass(session: Session, cid: int, *names: str) -> None:
    for name in names:
        add_event(session, cid, PASSED, {"name": name})
    session.commit()


def test_a_letter_waits_for_an_answer(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "900 gp")
        assert letter_view(session, cid) is None
        climb(session, cid)
        letter = letter_view(session, cid)
        assert letter and letter["name"] == "Dobbin Marsh" and letter["more"] == 1
        with pytest.raises(NotFoundError):
            answer_letter(session, cid, "Mother Tansy", "nonsense")
        line = answer_letter(session, cid, "Dobbin Marsh", "box", Dice(19))
        assert "stone of good luck" in line and "d20: 19" in line
        assert "stone of good luck" in json.loads(hero.inventory_json) and _purse(hero) == 875
        assert letter_view(session, cid)["name"] == "Mother Tansy"
        answer_letter(session, cid, "Mother Tansy", "corner")
        assert owned(session, cid)[0][0].title == "Tansy's Other Corner" and _purse(hero) == 625
        assert waiting(session, cid) == []
        assert campaign_detail(session, cid, turn_limit=5)["fortune"]["letter"] is None


def test_the_box_holds_something_on_every_roll() -> None:
    assert BOX[-1][0] == 20 and [row[0] for row in BOX] == sorted(row[0] for row in BOX)


def test_a_loan_comes_back_with_interest(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "13000 gp")
        _pass(session, cid, "the Pell sisters")
        before = fortune(session, cid)
        answer_letter(session, cid, "the Pell sisters", "loan")
        assert _purse(hero) == 23_000 and owed(session, cid) == BACK
        assert fortune(session, cid) == before - 2_000
        assert collect_debts(session, cid, DAYS) == []
        hero.inventory_json = '["7000 gp"]'
        late = collect_debts(session, cid, DAYS + 1)
        assert "take 7,000 gp" in late[0] and "still owe them 5,500 gp" in late[0]
        world = build_campaign_context(session, cid, turn_limit=5)
        assert "collectors are about" in build_dm_prompt(world, "I look around.", [])[1]
        hero.inventory_json = '["6000 gp"]'
        assert "You're even" in collect_debts(session, cid, DAYS + 8)[0]
        assert _purse(hero) == 500 and owed(session, cid) == 0


def test_undercutting_is_a_check(engine) -> None:
    with Session(engine) as session:
        for roll, purse in ((20, 3_500), (1, 1_000)):
            cid, hero = _rich(session, "2000 gp")
            _pass(session, cid, "Corvin Ashlock")
            answer_letter(session, cid, "Corvin Ashlock", "undercut", Dice(roll))
            assert _purse(hero) == purse


def test_a_tenth_is_a_tenth_for_ever(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "1000 gp")
        _pass(session, cid, "Orsolya Quill")
        answer_letter(session, cid, "Orsolya Quill", "tenth")
        assert _purse(hero) == 26_000
        take_over(session, cid, "inn")
        week_passes(session, cid, 1, 7, Dice(10))
        assert _purse(hero) == 26_045


def test_every_answer_can_be_given(engine) -> None:
    """Whatever the letter and whatever the answer: it works, once, and the GM can go on."""
    with Session(engine) as session:
        for letter in LETTERS:
            for one in letter.answers:
                cid, _hero = _rich(session, "600000 gp", level=10)
                _pass(session, cid, letter.name)
                line = answer_letter(session, cid, letter.name, one.key, Dice(12))
                assert one.told in line and "  " not in line
                assert bool(open_jobs(session, cid)) == bool(one.errand)
                with pytest.raises(NotFoundError):
                    answer_letter(session, cid, letter.name, one.key)
                build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), "I go.", [])


def test_without_the_money_there_is_no_answer(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "100 gp")
        _pass(session, cid, "Hadrak Goldvein")
        assert [one["can"] for one in letter_view(session, cid)["answers"]] == [False, False]
        with pytest.raises(ConflictError, match="doesn't have 50,000 gp"):
            answer_letter(session, cid, "Hadrak Goldvein", "scale")


def test_down_at_the_river_a_deal_is_still_a_deal(engine) -> None:
    from dndllm26.db.models import WorldState
    from dndllm26.game.play import prepare_action
    from dndllm26.game.progression import settled

    with Session(engine) as session:
        cid, hero = _rich(session, "4000 gp")
        for place in ("Runa Skarsgate's pawnbroker's shop", "Vex Thorn's"):
            add_event(session, cid, "choices_updated", {"location": place, "choices": []})
            state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
            state.current_location = place
            session.add(state)
            session.flush()
            assert settled(session, cid)
        add_event(session, cid, "choices_updated", {"location": "river", "choices": []})
        state.current_location = "river"
        session.add(state)
        session.commit()
        assert not settled(session, cid)
        move = '"Six barges, slow and ugly, for 3,200? I\'ll buy them, Tam!"'
        prepare_action(session, campaign_id=cid, idempotency_key="tam", action=move)
        assert [one.key for one, _bad in owned(session, cid)] == ["barges"]
        session.refresh(hero)
        assert _purse(hero) == 800
        session.refresh(state)
        assert state.current_location == "river"


def test_nobody_carries_six_barges(engine) -> None:
    pack = ["barge (6)", "six barges", "rope", "toy ship", "2 stalls"]
    assert without_buildings(pack) == ["rope", "toy ship"]
    with Session(engine) as session:
        cid, hero = _rich(session, "4000 gp", "barge (6)", "rope")
        bought_in_story(session, cid, TO_TAM, TAM, ["2800 gp"])
        assert json.loads(hero.inventory_json) == ["4000 gp", "rope"]


def test_a_ship_s_papers_are_no_ship_in_the_pack(engine) -> None:
    from dndllm26.game.holdings import without_titles

    with Session(engine) as session:
        cid, _hero = _rich(session, "20000 gp")
        take_over(session, cid, "ship")
        session.flush()
        assert without_titles(session, cid, ["good intention", "rope"]) == ["rope"]


CELESTINE = (
    "Madame Celestine’s eyes widen as you hand her the 12,000 gold pieces. “The Grand Theater is yours, then,” she "
    "confirms, her voice tinged with relief. She signs the contract and hands you the deed."
)
TO_CELESTINE = '"Twelve thousand it is. The Grand Theater is mine, then?" I count out 12,000 gold and shake her hand.'


def test_a_theater_bought_for_half_is_the_theater(engine) -> None:
    """It became "The Is Mine", and the theater stayed on the list."""
    with Session(engine) as session:
        cid, _hero = _rich(session, "24346 gp")
        line = bought_in_story(session, cid, TO_CELESTINE, CELESTINE, ["12,000 gold"])
        assert "The Grand Theater is yours, for 12,000 gp" in line and "600 gp a week" in line
        [(one, _bad)] = owned(session, cid)
        assert (one.key, one.title, one.price) == ("theater", "The Grand Theater", 12000)
        listed = [each["key"] for each in holdings_view(session, cid)["for_sale"]]
        assert "theater" not in listed


def test_names_with_their_capitals_on() -> None:
    assert _name_of(TO_CELESTINE, CELESTINE) == "The Grand Theater"
    assert _name_of("I buy The Gilded Inn for 900 gp.", "Yours!") == "The Gilded Inn"
    assert _name_of("I pay Dorn 500 gold for his mine. It is mine!", "") == "Dorn's Mine"


@pytest.mark.parametrize("move", [
    "I ask what The Grand Theater earns in a week.", "I look for Madame Celestine.",
    "What does the grand theater cost?", "I buy a business.",
])  # fmt: skip
def test_the_price_is_known_when_a_name_is_named(engine, move) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "24346 gp")
        world = build_campaign_context(session, cid, turn_limit=5)
        assert (
            "The Grand Theater, 25,000 gp, ask Madame Celestine"
            in build_dm_prompt(world, move, [])[1]
        )


def test_trouble_down_the_mine_is_seen_to_down_there(engine) -> None:
    from dndllm26.db.models import WorldState
    from dndllm26.game.holdings import TROUBLE, see_to_it

    with Session(engine) as session:
        cid, _hero = _rich(session, "24346 gp")
        bought = {
            "key": "own:dorn-s-mine",
            "title": "Dorn's Mine",
            "price": 900,
            "who": "Emeric Voss",
        }
        add_event(session, cid, "holding_bought", bought)
        add_event(session, cid, TROUBLE, {"key": "own:dorn-s-mine"})
        world = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        world.current_location = "Dorn's Mine, deep under the hill"
        session.add(world)
        session.flush()
        asked = "I look around and ask the miners what has been going wrong here."
        assert "Trouble at Dorn's Mine" in see_to_it(session, cid, asked)
        assert open_jobs(session, cid)[0]["title"] == "Trouble at Dorn's Mine"


@pytest.mark.parametrize(("told", "over"), [
    ("Jarek reads Aldric's receipt. “Everything checks out,” he says. “The mine's debts are now settled.”", True),
    ("“With this, the mine can return to its proper operations,” says Aldric.", True),
    ("“When the dues are settled, you may open again,” says Aldric.", False),
    ("“The dues are not settled,” says Aldric.", False),
    ("Aldric puts the ledger away.", False),
])  # fmt: skip
def test_dues_paid_in_the_story_are_paid(engine, told, over) -> None:
    from dndllm26.game.holdings import TROUBLE, settled_in_story

    with Session(engine) as session:
        cid, _hero = _rich(session, "24346 gp")
        # The same trouble as the one with the ledger: the name decides which.
        bought = {
            "key": "own:dorn-s-mine",
            "title": "Dorn's Mine",
            "price": 900,
            "who": "Emeric Voss",
        }
        for title in ("Dorn's Mine", "Dorn's Old Mine", "Dorn's Gold Mine", "Dorn's Copper Mine"):
            one = {**bought, "title": title, "key": f"own:{title}"}
            add_event(session, cid, "holding_bought", one)
            place = next(each for each, _bad in owned(session, cid) if each.title == title)
            if "ledger" in place.trouble:
                break
        assert "ledger" in place.trouble
        add_event(session, cid, TROUBLE, {"key": place.key})
        line = settled_in_story(session, cid, f"I pay the man with the ledger at {title}.", told)
        assert bool(line) is over
        assert next(bad for each, bad in owned(session, cid) if each.title == title) is not over


def test_the_lease_of_the_mint_is_a_business(engine) -> None:
    pay = "I count out 75,000 gold for the lease of the Mint, and not a coin for a partnership."
    told = "Orsolya Quill looks at the gold for a long time. Then she signs. “The lease is yours,” she says."
    with Session(engine) as session:
        cid, _hero = _rich(session, "118652 gp")
        line = bought_in_story(session, cid, pay, told, ["75,000 gold"])
        assert "The Mint is yours" in line and "3,750 gp a week" in line
        assert owned(session, cid)[0][0].price == 75000


def test_mint_in_the_tea_is_no_business(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "400 gp")
        for move in ("I pay 30 gold for a sprig of mint.", "I buy tea with mint for 25 gold."):
            assert bought_in_story(session, cid, move, "“It's yours,” she says.", ["30 gp"]) == ""


def test_an_owner_is_at_home_in_their_own_exchange(engine) -> None:
    """The Journal had nothing for sale any more, because the hero stood in The Spice Exchange."""
    from dndllm26.db.models import WorldState
    from dndllm26.game.holdings import take_over
    from dndllm26.game.progression import settled

    with Session(engine) as session:
        cid, _hero = _rich(session, "36652 gp")
        world = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        for place, before in (("The Salt Pans", False), ("The Spice Exchange", True)):
            world.current_location = place
            session.add(world)
            session.flush()
            assert settled(session, cid) is before, place
            take_over(session, cid, "salt" if "Salt" in place else "spice")
            session.flush()
            assert settled(session, cid) and holdings_view(session, cid)["for_sale"]


def test_the_lease_that_was_paid_for_is_found_again(engine) -> None:
    from dndllm26.game.holdings import found_again, sell

    move = '"Orsolya, you can take 75,000 of mine for the lease of the Mint. Deal?"'
    told = "You hand over the 75,000 gold pieces, securing the lease for the Mint. With the deal sealed, you leave."
    with Session(engine) as session:
        cid, _hero = _rich(session, "10 gp")
        add_event(session, cid, "player_action", {"content": move})
        session.add(Turn(campaign_id=cid, speaker="Player", content=move))
        session.flush()
        session.add(Turn(campaign_id=cid, speaker="DM", content=told))
        add_event(session, cid, "inventory_changed", {"gained": [], "lost": ["75000 gp"]})
        session.flush()
        assert "The Mint is yours" in found_again(session, cid) and found_again(session, cid) == ""
        session.commit()
        sell(session, cid, "own:the-mint")
        assert found_again(session, cid) == ""


def test_trade_rights_that_were_missed_are_found_a_while_later(engine) -> None:
    from dndllm26.game.holdings import found_again

    move = '"I\'ll give you 3,800 gold for the silk trade rights, in coins, right now."'
    told = "“I accept.” You hand over the coins, and he signs the contract, sealing the deal."
    with Session(engine) as session:
        cid, _hero = _rich(session, "10 gp")
        add_event(session, cid, "player_action", {"content": move})
        session.add(Turn(campaign_id=cid, speaker="Player", content=move))
        session.flush()
        session.add(Turn(campaign_id=cid, speaker="DM", content=told))
        add_event(session, cid, "inventory_changed", {"gained": [], "lost": ["3800 gp"]})
        for day in range(40):
            add_event(session, cid, "player_action", {"content": f"I look at the sky, day {day}."})
        session.flush()
        assert "The Silk Trade Rights are yours" in found_again(session, cid)
        assert found_again(session, cid) == ""


THEATER = (
    'I bow, and then I count out 21,000 gold pieces for Madame Celestine. "As agreed. The Grand Theater is '
    'mine now, and I want you to stay and run it for me." We both sign the contract.'
)
SIGNED = (
    "Madame Celestine’s eyes widen with pleasure as you hand over the 21,000 gold pieces. She places the key "
    "around your neck. “The Grand Theater will flourish under your guidance.”\n\nWith the contract signed and "
    "the theater now yours, Madame Celestine leads you to her office."
)


def test_a_theater_is_bought_once(engine) -> None:
    from dndllm26.game.holdings import BOUGHT, found_again

    with Session(engine) as session:
        cid, _hero = _rich(session, "33914 gp")
        add_event(session, cid, "player_action", {"content": THEATER})
        session.add(Turn(campaign_id=cid, speaker="Player", content=THEATER))
        session.flush()
        session.add(Turn(campaign_id=cid, speaker="DM", content=SIGNED))
        assert "for 21,000 gp" in bought_in_story(session, cid, THEATER, SIGNED, ["21000 gp"])
        add_event(session, cid, "inventory_changed", {"gained": [], "lost": ["21000 gp"]})
        session.flush()
        assert found_again(session, cid) == "" and len(owned(session, cid)) == 1
        add_event(session, cid, "player_action", {"content": "I look around."})
        session.flush()
        assert found_again(session, cid) == ""
        # What version 1.28 made of it: a second one, with a name and no price on the list.
        add_event(session, cid, BOUGHT, {"key": "own:the-grand-theater", "title": "The Grand Theater",
                                         "price": 21_000, "who": "Bettany Rook"})  # fmt: skip
        session.flush()
        assert [one.key for one, _bad in owned(session, cid)] == ["theater"]


def test_a_place_in_a_story_told_on_stage_is_no_errand(engine) -> None:
    from dndllm26.game.holdings import TROUBLE, see_to_it

    with Session(engine) as session:
        cid, _hero = _rich(session, "100 gp")
        take_over(session, cid, "barges")
        add_event(session, cid, TROUBLE, {"key": "barges"})
        session.flush()
        told = "I tell my story to the crowd: the six river barges, the trouble, and the friends I made."
        assert see_to_it(session, cid, told) == ""
        assert see_to_it(session, cid, "What's the trouble with the six river barges, Tam?")


def test_trade_rights_are_a_business_too(engine) -> None:
    move = (
        "\"You need money today, and I have it with me today. I'll give you 3,800 gold for the silk trade "
        'rights, in coins, right now."'
    )
    told = (
        "Ralain Voss’s expression softens. “Very well, I accept 3,800 gold pieces for the silk trade rights,” he "
        "says. You hand over the coins, and he signs the contract, sealing the deal."
    )
    with Session(engine) as session:
        cid, _hero = _rich(session, "12414 gp")
        line = bought_in_story(session, cid, move, told, ["3800 gp"])
        assert line.startswith("The Silk Trade Rights are yours.")
        assert owned(session, cid)[0][0].price == 3_800


def test_nobody_goes_hungry_in_a_mine_of_their_own(engine) -> None:
    from dndllm26.db.models import WorldState
    from dndllm26.game.progression import in_the_wild

    with Session(engine) as session:
        cid, _hero = _rich(session, "100 gp")
        world = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        world.current_location = "The Silver Mine"
        session.add(world)
        session.flush()
        assert in_the_wild(session, cid)
        take_over(session, cid, "mine")
        session.flush()
        assert not in_the_wild(session, cid)
