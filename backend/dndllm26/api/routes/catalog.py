from __future__ import annotations

from fastapi import APIRouter

from dndllm26.game.rule_words import all_of_them
from dndllm26.game.action_help import all_action_help
from dndllm26.game.feats import FEATS
from dndllm26.game.fighting_styles import ONLY_FOR, STYLES
from dndllm26.game.subclasses import SUBCLASSES

router = APIRouter(tags=["catalog"])


@router.get("/actions")
def actions() -> dict[str, dict[str, str]]:
    """Plain-words help for every action and spell, for tooltips on the character sheet."""
    return all_action_help()


@router.get("/rules")
def rules() -> list[dict[str, str]]:
    """The rules in plain words, for the guide's search."""
    return all_of_them()


@router.get("/subclasses")
def subclasses() -> dict[str, list[dict[str, object]]]:
    """The paths each class can take at level 3, companions' default first."""
    return {
        klass: [{"key": key, **info} for key, info in paths.items()]
        for klass, paths in SUBCLASSES.items()
    }


@router.get("/feats")
def feats() -> list[dict[str, object]]:
    """Every feat: origin feats from level 1, general feats from level 4, epic boons from 19."""
    return [
        {
            "key": key,
            "name": feat.name,
            "summary": feat.summary,
            "kind": feat.kind,
            "abilities": list(feat.raises),
        }
        for key, feat in FEATS.items()
    ]


@router.get("/fighting-styles")
def fighting_styles() -> list[dict[str, object]]:
    """Fighting styles, and the level each class that has them chooses one."""
    return [{"key": key, **info, "only_for": ONLY_FOR.get(key, "")} for key, info in STYLES.items()]
