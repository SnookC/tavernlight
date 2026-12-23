"""The dice log: every roll laid open, so the player can see the dice are fair."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.db.models import Campaign, DiceRoll
from dndllm26.game.dice_log import dice_log


def test_the_log_lists_the_newest_rolls_first_with_their_details(engine) -> None:
    with Session(engine) as session:
        campaign = Campaign(title="Dice", setting="A road.", tone="grim")
        session.add(campaign)
        session.flush()
        cid = campaign.id
        for faces, total, dc, outcome, reason in [
            ("[12]", 15, 15, "success", "Stealth: Sneak past"),
            ("[1]", 3, 10, "failure", "Athletics: Climb the wall"),
            ("[4, 17]", 21, 15, "success", "Resolve weapon attack."),
        ]:
            session.add(
                DiceRoll(
                    campaign_id=cid, formula="1d20+3" if faces != "[4, 17]" else "2d20kh1+4",
                    rolls_json=faces, modifier=3, total=total, dc=dc, outcome=outcome,
                    reason=reason,
                )
            )  # fmt: skip
        session.add(DiceRoll(campaign_id=cid, formula="2d6", rolls_json="[3, 5]", total=8))
        # Automatic moves (DC 1): a dodge's d20 is left out; a potion's healing roll stays.
        session.add(
            DiceRoll(campaign_id=cid, formula="1d20", rolls_json="[11]", total=11, dc=1,
                     outcome="success", reason="Resolve dodge.")
        )  # fmt: skip
        session.add(
            DiceRoll(campaign_id=cid, formula="2d4+2", rolls_json="[2, 2]", modifier=2, total=6,
                     dc=1, outcome="success", reason="Resolve drink potion.")
        )  # fmt: skip
        session.commit()
        log = dice_log(session, cid)
    rolls = log["rolls"]
    assert [r["what"] for r in rolls] == [
        "Drink potion",
        "2d6",
        "Weapon attack",
        "Athletics: Climb the wall",
        "Stealth: Sneak past",
    ]
    assert rolls[0]["dc"] is None and rolls[0]["outcome"] == "rolled"
    rolls = rolls[1:]
    attack = rolls[1]
    assert attack["natural"] == 17 and attack["faces"] == [4, 17] and attack["outcome"] == "success"
    assert rolls[2]["natural"] == 1 and rolls[2]["dc"] == 10
    assert log["d20_count"] == 3
    assert log["d20_average"] == round((12 + 1 + 17) / 3, 1)


def test_an_empty_campaign_has_an_empty_log(engine) -> None:
    with Session(engine) as session:
        campaign = Campaign(title="Dice", setting="A road.", tone="grim")
        session.add(campaign)
        session.commit()
        assert dice_log(session, campaign.id) == {"rolls": [], "d20_count": 0, "d20_average": None}
