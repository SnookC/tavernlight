"""Nobody new is called Elara."""

from __future__ import annotations

import asyncio
from pathlib import Path
import re

import pytest
from sqlmodel import Session

import dndllm26.game
from dndllm26.db.models import Campaign, NpcMemory, Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.fresh_names import POOLS, WORN, FreshNames, names_in
from dndllm26.game.narration import bounded_narration


def test_somebody_new_gets_a_name_of_their_own() -> None:
    names = FreshNames("The hero is at the harbor.")
    told = names.all_in("A woman named Elara waves. “I’m Elara,” she says. Elara’s brother is Arlo Voss.")  # fmt: skip
    assert "Elara" not in told and "Arlo" not in told
    her = re.search(r"named (\w+)", told)[1]
    assert her in POOLS["woman"] and told.count(her) == 3
    assert re.search(r"(\w+) Voss", told)[1] in POOLS["man"]


def test_a_house_has_its_own_names() -> None:
    told = FreshNames("x").all_in("Captain Thorne nods. Thorne is old, and a thorn in the side.")
    assert re.fullmatch(r"Captain (\w+) nods. \1 is old, and a thorn in the side.", told)
    assert told.split()[1] in POOLS["house"]


def test_whoever_is_known_keeps_their_name() -> None:
    names = FreshNames("People the hero knows: Elara, an innkeeper.")
    assert names.all_in("Elara pours. Arlo drinks.").startswith("Elara pours. ")
    assert "Arlo" not in names.all_in("Arlo drinks.")


def test_a_fresh_name_isnt_somebody_elses() -> None:
    taken = " ".join(one for one in POOLS["woman"] if one != "Yrsa")
    assert FreshNames(taken).all_in("Elara nods.") == "Yrsa nods."
    assert FreshNames(f"{taken} Yrsa").all_in("Elara nods.") == "Elara nods."


@pytest.mark.parametrize("size", [1, 2, 3, 5, 200])
def test_it_comes_in_pieces(size) -> None:
    told = "A woman named Elara waves. “I’m Elara,” she says to Garth, and Lark's dog barks. Elara"
    whole = FreshNames("x").all_in(told)
    names = FreshNames("x")
    shown = [names.feed(told[at : at + size]) for at in range(0, len(told), size)]
    assert "".join([*shown, names.rest()]) == whole
    assert not any("Elar" in one for one in shown)


def test_the_lists_dont_get_in_the_way_of_what_is_written_already() -> None:
    fresh = [one for pool in POOLS.values() for one in pool]
    assert len(fresh) == len(set(fresh)) and not set(fresh) & set(WORN)
    game = Path(dndllm26.game.__file__).parent
    ours = [*game.glob("stories/*.py"), *game.glob("realm/*.py"), *game.glob("evening/*.py"), *game.glob("ships/*.py"), *game.glob("crime/*.py"), game / "job_list.py", game / "nemesis.py", game / "townmap.py", game / "holdings.py", game / "ventures.py"]  # fmt: skip
    used = {word for one in ours for word in re.findall(r"[A-Z][a-z]+", one.read_text("utf-8"))}
    assert not used & set(fresh)
    assert used & set(WORN) <= {"Elara", "Jarek", "Thorne"}, used & set(WORN)


class _Teller:
    goes_on = False

    def __init__(self, text: str) -> None:
        self.text = text

    async def stream_dm(self, system, prompt, **_):
        for at in range(0, len(self.text), 4):
            yield self.text[at : at + 4]


def _read(teller: _Teller, **more: str) -> str:
    async def run() -> str:
        return "".join([one async for one in bounded_narration(teller, "s", "p", narration_style="full", **more)])  # type: ignore[arg-type]  # fmt: skip

    return asyncio.run(run())


def test_the_scene_is_read_with_the_new_names() -> None:
    teller = _Teller("Elara looks up. “I’m Elara, and that’s Garth,” she says.")
    told = _read(teller)
    assert "Elara" not in told and "Garth" not in told and told.endswith(",” she says.")
    told = _read(teller, named="Elara")
    assert told.startswith("Elara looks up.") and "Garth" not in told


def test_a_campaign_remembers_whom_it_has_named(engine) -> None:
    with Session(engine) as session:
        campaign = Campaign(title="Names", setting="A town", tone="calm")
        session.add(campaign)
        session.commit()
        for number in range(40):
            session.add(Turn(campaign_id=campaign.id, speaker="DM", content="Elara waves." if not number else "Rain."))  # fmt: skip
        session.add(NpcMemory(campaign_id=campaign.id, name="Yrsa", attitude="neutral"))
        session.commit()
        assert build_campaign_context(session, campaign.id, turn_limit=5).named == "Elara Yrsa"


def test_only_these_names_are_looked_for() -> None:
    assert names_in(["Elara and Odo Finch", "Yrsa is here"]) == "Elara Yrsa"
