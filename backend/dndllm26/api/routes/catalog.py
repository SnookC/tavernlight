from __future__ import annotations

from fastapi import APIRouter

from dndllm26.game.action_help import all_action_help

router = APIRouter(tags=["catalog"])


@router.get("/actions")
def actions() -> dict[str, dict[str, str]]:
    """Plain-words help for every action and spell, for tooltips on the character sheet."""
    return all_action_help()
