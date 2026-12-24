"""Every monster and class has a picture for the battle map, and every picture is there."""

from __future__ import annotations

import re
from pathlib import Path

from dndllm26.game.catalog import CLASSES, ENEMIES

FRONTEND = Path(__file__).resolve().parents[3] / "frontend"


def test_every_monster_has_a_picture() -> None:
    source = (FRONTEND / "src" / "lib" / "tokenArt.ts").read_text(encoding="utf-8")
    rows = dict(re.findall(r'^  (\w+): \["([\w-]+)"', source, re.M))
    assert not set(ENEMIES) - set(rows) and not set(CLASSES) - set(rows)
    for icon in set(rows.values()):
        assert (FRONTEND / "public" / "icons" / "tokens" / f"{icon}.svg").is_file(), icon


def test_the_fight_says_what_kind_each_foe_is(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.combat import encounter_detail, start_encounter
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        start_encounter(session, campaign_id, ["goblin"], ["Snag"], picked=True)
        session.commit()
        kinds = {c["name"]: c["kind"] for c in encounter_detail(session, campaign_id)["combatants"]}
    assert kinds == {"Snag": "goblin", "Ash": None}
