"""A scene that began with what the hero says, to somebody the player had only looked at."""

from dndllm26.game.text import leave_to_player, not_your_line

LOOK = "I nod to Tilly as she leaves, then turn to Lady Philippa with a serious expression."
ANSWER = (
    "Lady Philippa sighs. “Very well. The prince is a man of habit. He leaves his left sleeve in the gravy, and "
    "has his notes read to him.” She glances at the boot under the bed."
)


def test_the_hero_s_words_are_the_player_s() -> None:
    told = f"“Lady Philippa, I need to know more about the real Prince Florian.”\n\n{ANSWER}"
    assert not_your_line(told, LOOK) == ANSWER
    assert leave_to_player(told, LOOK).startswith("Lady Philippa sighs.")


def test_what_others_say_stays() -> None:
    hers = f"“Your Highness, the gong,” says Basil.\n\n{ANSWER}"
    assert not_your_line(hers, LOOK) == hers
    his = f"“Cora, come here and look at this.”\n\n{ANSWER}"
    assert not_your_line(his, LOOK) == his
    mine = f"“Lady Philippa, I need to know more.”\n\n{ANSWER}"
    assert not_your_line(mine, "I say: “Lady Philippa, I need to know more.”") == mine
