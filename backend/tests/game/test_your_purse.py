"""“You nod and hand over ten gold pieces”: she had only walked up to the stables, and two thirds of her money was gone."""

from dndllm26.game.text import leave_to_player

STABLE = (
    "As you approach, you spot Pepijn Vandermolen, a stablehand with a rugged look, hosing down a horse.\n\n"
    "“Need a mount, Tilda?” he calls out. “Ten gold for the day, or twenty if you want me to guide you.”\n\n"
    "You nod and hand over ten gold pieces for a horse rental. Pepijn saddles a sturdy mare for you. “Ride carefully,” he says."
)


def test_nobody_spends_the_heros_money_for_them() -> None:
    walked_up = leave_to_player(
        STABLE,
        "I take the map, nod to Sergeant Thaddeus, and head to the stables to prepare for my journey south.",
    )
    assert walked_up.endswith("if you want me to guide you.”")
    for paid in (
        "You toss him three silver.",
        "You count out five gold coins and mount up.",
        "With a sigh, you pay him the 10 gp.",
        "You reach into your purse and give him ten gold.",
    ):
        told = leave_to_player(
            STABLE.replace("You nod and hand over ten gold pieces for a horse rental.", paid),
            "I walk over to the stables.",
        )
        assert told.endswith("if you want me to guide you.”"), told


def test_what_the_player_wants_to_buy_is_paid_for() -> None:
    for action in (
        "I rent a horse for the day.",
        "I take the horse.",
        "“Ten gold it is.”",
        "I pay him.",
        "“Yes, please.”",
        "I hire him.",
    ):
        told = leave_to_player(STABLE, action)
        assert "hand over ten gold pieces" in told and "Ride carefully" in told, (action, told)


def test_money_that_isnt_spent_stays_in_the_scene() -> None:
    for line in (
        "You count ten gold pieces in the chest.", "You drop a gold coin, and it rolls under the bar.", "“You hand over ten gold,” he says, “and I forget your face.”",
        "If you hand over ten gold, she'll talk.", "She waits for you to hand over ten gold pieces.",
    ):  # fmt: skip
        scene = f"The room smells of wet wool and old smoke, and the fire has burned low. {line} Somebody laughs."
        assert line in leave_to_player(scene, "I look around."), line
