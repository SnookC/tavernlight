"""The room asked of Ollama starts small and grows when it must."""

from __future__ import annotations

from dndllm26.llm.window import Window


def test_it_starts_small_and_stays_there_while_things_fit() -> None:
    window = Window(12288)
    assert window.room_for(20_000, 400) == 8192
    assert window.room_for(28_000, 400) == 8192


def test_it_grows_in_steps_and_never_past_the_most_or_back() -> None:
    window = Window(12288)
    assert window.room_for(36_000, 500) == 10240
    assert window.room_for(900_000, 500) == 12288
    assert window.room_for(100, 100) == 12288
    assert Window(4096).room_for(100, 100) == 4096


def test_it_learns_how_long_our_words_are() -> None:
    window = Window(12288)
    window.learn(20_000, {"prompt_eval_count": 7000, "eval_count": 100})
    assert window.rate == 0.35 and window.room_for(24_000, 400) == 10240
    for _ in range(40):
        window.learn(20_000, {"prompt_eval_count": 4400, "eval_count": 100})
    assert 0.219 < window.rate < 0.222
    window.learn(500, {"prompt_eval_count": 499})  # too short to say anything
    assert window.rate < 0.222


def test_a_prompt_that_was_cut_gets_more_room_next_time() -> None:
    window = Window(12288)
    window.learn(40_000, {"prompt_eval_count": 8190, "eval_count": 2})
    assert window.size == 10240


def test_it_is_remembered(tmp_path) -> None:
    store = tmp_path / "app" / "model_window.json"
    Window(12288, store).room_for(36_000, 500)
    assert Window(12288, store).size == 10240
    assert Window(8192, store).size == 8192
    store.write_text("nonsense")
    assert Window(12288, store).size == 8192


def test_a_slow_card_is_said_out_loud() -> None:
    from dndllm26.llm.client import _speed_note

    second = 1_000_000_000
    assert "short of memory" in (_speed_note({"eval_count": 60, "eval_duration": 8 * second}) or "")
    quick = _speed_note({"eval_count": 200, "eval_duration": 8 * second})
    assert quick == "Writes about 19 words a second."
