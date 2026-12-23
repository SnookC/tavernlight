from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from dndllm26.api.deps import get_resources
from dndllm26.core.errors import ValidationError
from dndllm26.core.resources import AppResources
from dndllm26.db.session import backup_now, list_backups, request_restore

router = APIRouter(prefix="/backups", tags=["backups"])


class BackupOut(BaseModel):
    name: str
    size: int
    modified: float


class RestoreRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)


@router.get("", response_model=list[BackupOut])
def backups(resources: AppResources = Depends(get_resources)) -> list[dict[str, object]]:
    return list_backups(resources.settings.database_path)


@router.post("", status_code=201)
def make_backup(resources: AppResources = Depends(get_resources)) -> dict[str, str]:
    """Keep a copy of the save right now."""
    path = resources.settings.database_path
    if path is None or not path.exists():
        raise ValidationError("This save cannot be backed up.")
    return {"name": backup_now(path).name}


@router.post("/restore")
def restore(
    body: RestoreRequest, resources: AppResources = Depends(get_resources)
) -> dict[str, str]:
    path = resources.settings.database_path
    if path is None:
        raise ValidationError("This save cannot be restored.")
    try:
        request_restore(path, body.name)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return {
        "message": "Chosen. Close Tavernlight and open it again to restart with this backup. "
        "Your current save is kept in the backups folder first."
    }
