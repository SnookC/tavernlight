from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlmodel import Session

from dndllm26.api.deps import get_session
from dndllm26.game.adventure_store import shelf

router = APIRouter(prefix="/stories", tags=["stories"])


@router.get("")
def list_stories(session: Session = Depends(get_session)) -> list[dict[str, object]]:
    """The ready-made adventures, with nothing in it that would spoil one."""
    return shelf(session)
