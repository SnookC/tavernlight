"""The room asked of Ollama starts small and grows when it must."""

from __future__ import annotations

from dndllm26.llm.window import Window


def test_it_starts_small_and_stays_there_while_things_fit() -> None:
    window = Window(12288)
    assert window.room_for(20_000, 400) == (8192, 400)
    assert window.room_for(28_000, 400) == (8192, 400)


def test_it_grows_in_steps_and_never_past_the_most_or_back() -> None:
    window = Window(12288)
    assert window.room_for(36_000, 500)[0] == 10240
    assert window.room_for(900_000, 500)[0] == 12288
    assert window.room_for(100, 100) == (12288, 100)
    assert Window(4096).room_for(100, 100)[0] == 4096


def test_a_shorter_answer_comes_before_a_bigger_window() -> None:
    window = Window(12288)
    # 28,000 letters are 7,000 tokens: 1,000 are left of the 1,200 it might want.
    assert window.room_for(28_000, 1200, 720) == (8192, 1000)
    assert window.room_for(30_000, 1200, 720) == (10240, 1200)


def _wrote(speed: float) -> dict[str, int]:
    return {"prompt_eval_count": 7000, "eval_count": 100, "eval_duration": int(100 / speed * 1e9)}


def test_more_room_that_makes_it_crawl_is_given_back(tmp_path) -> None:
    store = tmp_path / "model_window.json"
    window = Window(12288, store)
    window.learn(28_000, _wrote(24))
    window.room_for(34_000, 1200)
    assert window.size == 10240
    window.learn(28_000, _wrote(7))
    assert window.size == 10240  # once is no proof
    window.learn(28_000, _wrote(7))
    assert window.size == window.good == 8192
    assert Window(12288, store).good == 8192
    # A prompt that can't do without gets it, for as long as it lasts.
    assert window.room_for(34_000, 460)[0] == 10240
    assert Window(12288, store).size == 8192
    assert window.room_for(20_000, 460)[0] == 8192


def test_a_card_with_room_to_spare_keeps_it() -> None:
    window = Window(12288)
    window.learn(28_000, _wrote(40))
    window.room_for(34_000, 1200)
    for _ in range(4):
        window.learn(28_000, _wrote(36))
    assert window.size == 10240 and window.good == 12288


def test_it_learns_how_long_our_words_are() -> None:
    window = Window(12288)
    window.learn(20_000, {"prompt_eval_count": 7000, "eval_count": 100})
    assert window.rate == 0.35 and window.room_for(24_000, 400)[0] == 10240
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
    store.write_text('{"size": 10240, "rate": 0.25}')  # from before the speed was watched
    assert Window(12288, store).size == 8192
    store.write_text("nonsense")
    assert Window(12288, store).size == 8192


def test_a_slow_card_is_said_out_loud() -> None:
    from dndllm26.llm.client import _speed_note

    second = 1_000_000_000
    assert "short of memory" in (_speed_note({"eval_count": 60, "eval_duration": 8 * second}) or "")
    quick = _speed_note({"eval_count": 200, "eval_duration": 8 * second})
    assert quick == "Writes about 19 words a second."


def test_sizes_and_seconds_are_kept_and_no_words() -> None:
    from dndllm26.core.settings import Settings
    from dndllm26.llm.client import ModelService

    models = ModelService(Settings())
    models._count("facts", 28_000, 8192, _wrote(20))
    (call,) = models.calls
    assert call["write_s"] == 5.0 and call["read"] == 7000 and call["room"] == 8192
    assert models.window.speeds == {8192: 20.0}
