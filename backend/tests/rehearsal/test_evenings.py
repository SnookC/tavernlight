"""What the bot has played can be read."""

from __future__ import annotations

from dndllm26.rehearsal.evenings import SHELF, Evenings


def turns(number: int = 1) -> list[dict[str, object]]:
    return [
        {"id": 1, "speaker": "DM", "content": f"The ferry is late. ({number})"},
        {"id": 2, "speaker": "Player", "content": " I wait. "},
        {"id": 3, "speaker": "Roll", "content": "Perception: 14"},
        {"id": 4, "speaker": "System", "content": ""},
        {"id": 5, "speaker": "DM", "content": "It comes."},
    ]


def test_an_evening_goes_on_the_shelf(tmp_path) -> None:
    shelf = Evenings(tmp_path / "evenings.json")
    shelf.add("The Late Ferry", "Bram, Orc Barbarian", "fighter", turns())
    (one,) = shelf.shelf()
    assert one == {"number": 1, "title": "The Late Ferry", "hero": "Bram, Orc Barbarian", "by": "fighter", "moves": 1}  # fmt: skip
    told = Evenings(tmp_path / "evenings.json").read(1)
    assert told and told["lines"] == [
        {"who": "gm", "text": "The ferry is late. (1)"},
        {"who": "player", "text": "I wait."},
        {"who": "roll", "text": "Perception: 14"},
        {"who": "gm", "text": "It comes."},
    ]
    assert shelf.read(2) is None


def test_nobody_said_anything(tmp_path) -> None:
    shelf = Evenings(tmp_path / "evenings.json")
    shelf.add("The Late Ferry", "Bram", "fighter", turns()[:1])
    assert shelf.all == [] and not (tmp_path / "evenings.json").exists()


def test_the_oldest_make_room(tmp_path) -> None:
    shelf = Evenings(tmp_path / "evenings.json")
    for number in range(SHELF + 3):
        shelf.add(f"Evening {number}", "Bram", "fighter", turns(number))
    assert len(shelf.all) == SHELF
    assert shelf.shelf()[0]["title"] == f"Evening {SHELF + 2}", "the newest comes first"
    assert shelf.read(1) is None and shelf.read(SHELF + 3)


def test_a_broken_file_is_an_empty_shelf(tmp_path) -> None:
    for told in ("{", "[1]", '[{"number": 1}]', "null", "[3]"):
        (tmp_path / "evenings.json").write_text(told)
        assert Evenings(tmp_path / "evenings.json").all == []


def test_how_the_hero_is_at_the_end(tmp_path) -> None:
    detail = {"characters": [
        {"role": "companion", "level": 9},
        {"role": "protagonist", "level": 1, "current_hp": 7, "max_hp": 9, "conditions_json": '["poisoned"]', "inventory_json": '["dagger", "15 gp"]'},
    ]}  # fmt: skip
    end = Evenings.how_they_are(detail)
    assert end == "Level 1, 7 of 9 HP (poisoned). In the pack: dagger, 15 gp."
    assert Evenings.how_they_are({}) == ""
    shelf = Evenings(tmp_path / "evenings.json")
    shelf.add("The Late Ferry", "Bram", "a fighter", turns(), end)
    assert Evenings(tmp_path / "evenings.json").read(1)["end"] == end  # type: ignore[index]


def test_a_move_stays_in_one_language() -> None:
    from dndllm26.rehearsal.player import _plain

    assert _plain("I sneak off the deck, heading towards the lamplighters' district to打听关于Josune的线索。") == (
        "I sneak off the deck, heading towards the lamplighters' district."
    )  # fmt: skip
    assert _plain("Move: I ask for “more light”.") == "I ask for “more light”."
