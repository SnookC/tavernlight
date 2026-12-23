from __future__ import annotations

from fastapi import APIRouter

from dndllm26.game.action_help import all_action_help
from dndllm26.game.feats import FEATS
from dndllm26.game.fighting_styles import STYLES
from dndllm26.game.subclasses import SUBCLASSES

router = APIRouter(tags=["catalog"])


@router.get("/actions")
def actions() -> dict[str, dict[str, str]]:
    """Plain-words help for every action and spell, for tooltips on the character sheet."""
    return all_action_help()


@router.get("/subclasses")
def subclasses() -> dict[str, list[dict[str, str]]]:
    """The two paths each class can take at level 3, companions' default first."""
    return {
        klass: [{"key": key, **info} for key, info in paths.items()]
        for klass, paths in SUBCLASSES.items()
    }


@router.get("/feats")
def feats() -> list[dict[str, str]]:
    """Feats a hero may take instead of two ability points (levels 4 and 8, and more for some)."""
    return [{"key": key, **info} for key, info in FEATS.items()]


@router.get("/fighting-styles")
def fighting_styles() -> list[dict[str, object]]:
    """Fighting styles, and the level each class that has them chooses one."""
    return [{"key": key, **info} for key, info in STYLES.items()]
