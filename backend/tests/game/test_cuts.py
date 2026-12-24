"""Scenes that lose much of their text leave a note."""

from sqlmodel import Session

from dndllm26.game.cuts import cuts, note_cut
from tests.game.test_gm_quests import _ready


def test_only_heavy_cuts_are_noted(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        note_cut(session, cid, "One two three four five six seven.", "One two three four five six.")
        assert cuts(session, cid) == []
        note_cut(session, cid, "The whole scene, from its first word to its last.", "last.")
        session.commit()
        assert cuts(session, cid) == [
            {"written": "The whole scene, from its first word to its last.", "kept": "last."}
        ]
