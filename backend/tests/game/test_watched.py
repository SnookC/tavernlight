"""Every sentence looked at before the player sees it."""

from __future__ import annotations

import asyncio
import re

import pytest

from dndllm26.game.narration import bounded_narration
from dndllm26.game.telling import Manner, remember, sound_until, up_to_the_first_slip

GOOD = (
    "The ferryman spits into the river and watches it go. “Two coppers,” he says, “and you hold the rope.” "
    "Behind him a goat has got into the boat, and it's eating somebody's hat. An old woman on the pier laughs so "
    "hard that she has to sit down on her own basket of eggs."
)


class Writer:
    """Writes what it's given, one take after the other, in small pieces."""

    goes_on = True

    def __init__(self, *takes: str) -> None:
        self.takes, self.asked = list(takes), []

    async def stream_dm(
        self, system, prompt, *, narration_style, warmth=1.0, so_far="", model=None
    ):
        self.asked.append(so_far)
        for piece in re.findall(r"\s?\S{1,6}", self.takes.pop(0)):
            yield piece


def told(
    writer: Writer, action: str = "I look at the boats.", manner: Manner = Manner(watch=True), taken: list[str] | None = None,
    so_far: str = "",
) -> list[str]:  # fmt: skip
    async def run() -> list[str]:
        return [
            one async for one in bounded_narration(
                writer, "", "", narration_style="balanced", action=action, manner=manner, taken=taken, so_far=so_far)
        ]  # fmt: skip

    return asyncio.run(run())


def test_a_good_scene_comes_as_it_is() -> None:
    writer = Writer(GOOD)
    parts = told(writer)
    assert "".join(parts) == GOOD and len(parts) > 2, "and bit by bit"
    assert writer.asked == [""]


def test_the_heros_own_words_are_never_seen() -> None:
    start = "The ferryman spits into the river and watches it go."
    writer = Writer(start + " “What does it cost?” you ask, and step closer. He shrugs.", " “Two coppers,” he says.")  # fmt: skip
    parts = told(writer)
    assert "".join(parts) == start + " “Two coppers,” he says."
    assert not any("cost" in one for one in parts)
    assert writer.asked == ["", start], "it goes on from the last good sentence"


def test_it_ends_where_somebody_has_just_spoken_to_the_hero() -> None:
    scene = GOOD + " “Well?” says the ferryman. “Are you coming or not?”"
    writer = Writer(scene + " You decide to pay him and get in. The goat bleats.")
    assert "".join(told(writer)) == scene
    assert writer.asked == [""]


def test_and_goes_on_where_nobody_has() -> None:
    writer = Writer(GOOD + " You decide to pay him and get in.", " “Well?” says the ferryman.")
    assert "".join(told(writer)) == GOOD + " “Well?” says the ferryman."
    assert writer.asked == ["", GOOD]


def test_an_ending_on_nothing_is_gone() -> None:
    end = " The air is charged with anticipation, as if something is about to happen."
    assert "".join(told(Writer(GOOD + end, " The goat sneezes."))) == GOOD + " The goat sneezes."
    full = GOOD + " " + GOOD.replace("goat", "gull")
    writer = Writer(full + end)
    assert "".join(told(writer)) == full and writer.asked == [""]


def test_the_second_worn_phrase_is_taken_back() -> None:
    start = "He looks at you with a mix of pity and hunger."
    writer = Writer(
        start + " The air is thick with smoke. He coughs.", " A dog barks at the smoke. He coughs."
    )
    assert "".join(told(writer)) == start + " A dog barks at the smoke. He coughs."


def test_it_gives_up_in_the_end_and_the_rest_is_mended_as_ever() -> None:
    bad = " “Where is he?” you ask the man. He shrugs."
    writer = Writer("Rain falls on the pier." + bad, bad, bad, bad)
    scene = "".join(told(writer))
    assert scene == "Rain falls on the pier." + bad and len(writer.asked) == 4


def test_not_even_when_its_the_very_first_sentence() -> None:
    writer = Writer(
        "“I'm looking for a boat,” you say. The ferryman spits.",
        "The ferryman spits into the river.",
    )
    assert "".join(told(writer)) == "The ferryman spits into the river."


def test_what_the_player_said_may_be_said() -> None:
    scene = (
        "“Where is the ferryman?” you ask. The old woman points at the goat. “Ask him,” she says. "
        + GOOD
    )
    assert "".join(told(Writer(scene), "I ask: “Where is the ferryman?”")) == scene


def test_it_goes_on_with_a_space() -> None:
    start = "The ferryman spits into the river and watches it go."
    writer = Writer(start + " You nod. He waits.", "He holds out his hand. A goat bleats.")
    assert "".join(told(writer)) == start + " He holds out his hand. A goat bleats."


def test_another_ai_is_told_as_ever() -> None:
    writer = Writer(GOOD)
    writer.goes_on = False
    assert "".join(told(writer)) == GOOD


def test_it_never_stops_within_something_said() -> None:
    text = "He waves. “Come in. You nod, I see. Sit down.” You decide to sit. He pours."
    until = sound_until(text, "I look at the boats.")
    assert text[:until] == "He waves. “Come in. You nod, I see. Sit down.”"


@pytest.mark.parametrize("letters,rows", [(0, 5), (90, 3), (5, 2), (5000, 5)])
def test_it_reads_only_the_newest_again(letters: int, rows: int) -> None:
    turns = [f"DM: scene {n} of this old story" for n in range(5)]  # 29 letters each
    prompt = "Facts.\nRecent turns:\n" + "\n".join(turns) + "\n\nPlayer action:\nI wait.\n"
    short = remember(prompt, letters)
    assert short.count("DM:") == rows and "scene 4" in short
    assert short.startswith("Facts.\nRecent turns:\nDM:") and short.endswith(
        "\n\nPlayer action:\nI wait.\n"
    )


def test_the_storyteller_is_asked_to_go_on_from_there() -> None:
    import json

    import httpx2 as httpx

    from dndllm26.core.settings import Settings
    from dndllm26.llm.client import ModelService

    asked = []

    def ollama(request: httpx.Request) -> httpx.Response:
        asked.append(json.loads(request.content))
        line = {"message": {"content": " He shrugs."}, "done": True}
        return httpx.Response(200, text=json.dumps(line) + "\n")

    async def run() -> None:
        models = ModelService(Settings(_env_file=None, ollama_chat_model="a:7b"), transport=httpx.MockTransport(ollama))  # fmt: skip
        for so_far in ("", "Rain falls. " * 40):
            told = [one async for one in models.stream_dm("S", "P", warmth=0.8, so_far=so_far)]
            assert told == [" He shrugs."]

    asyncio.run(run())
    first, then = asked
    assert [one["role"] for one in first["messages"]] == ["system", "user"]
    assert then["messages"][-1] == {"role": "assistant", "content": "Rain falls. " * 40}
    assert first["options"]["temperature"] == 0.6
    assert then["options"]["num_predict"] == first["options"]["num_predict"] - 120


def test_what_somebody_else_does_in_a_bad_sentence_stays() -> None:
    start = "The ferryman spits into the river and watches it go."
    writer = Writer(start + " You decide to buy the goat, and the old woman laughs until she has to sit down. He", " He shrugs.")  # fmt: skip
    scene = "".join(told(writer))
    assert "decide" not in scene
    assert scene.startswith(start) and scene.endswith("He shrugs.")


def test_what_was_taken_back_is_noted() -> None:
    start, taken = "The ferryman spits into the river and watches it go.", []
    writer = Writer(start + " “What does it cost?” you ask, and step closer. He shrugs.", " “Two coppers,” he says.")  # fmt: skip
    told(writer, taken=taken)
    assert len(taken) == 1 and "What does it cost?" in taken[0]
    told(Writer(GOOD), taken=taken)
    assert len(taken) == 1, "nothing was taken back from this one"


def test_a_finished_draft_is_gone_over_from_the_first_slip() -> None:
    start = "The ferryman spits into the river and watches it go."
    draft = (
        start + " “What does it cost?” you ask, and step closer. He shrugs. You decide to pay him."
    )
    good, bad = up_to_the_first_slip(draft, "I look at the boats.")
    assert (good, bad) == (start, "“What does it cost?” you ask, and step closer.")
    assert up_to_the_first_slip(GOOD, "I look at the boats.") == (GOOD, "")


def test_it_can_begin_in_the_middle() -> None:
    start = "The ferryman spits into the river and watches it go."
    writer = Writer(" “Two coppers,” he says.")
    assert "".join(told(writer, so_far=start)) == " “Two coppers,” he says."
    assert writer.asked == [start]
    enough = GOOD + " “Well?” says the ferryman. “Are you coming or not?”"
    assert told(Writer(), so_far=enough) == [], "it's the hero's turn there already"
