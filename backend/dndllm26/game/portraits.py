"""Portraits: a picture the player chooses for a party member, kept beside the uploads."""

from __future__ import annotations

from pathlib import Path

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character

MAX_PORTRAIT_BYTES = 5 * 1024 * 1024
_KINDS = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


def _kind(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _folder(upload_dir: Path) -> Path:
    folder = upload_dir / "portraits"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _member(session: Session, campaign_id: int, character_id: int) -> Character:
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    return character


def portrait_file(upload_dir: Path, campaign_id: int, character_id: int) -> tuple[Path, str] | None:
    for ext, media in _KINDS.items():
        path = _folder(upload_dir) / f"{campaign_id}-{character_id}.{ext}"
        if path.is_file():
            return path, media
    return None


def remove_portrait(upload_dir: Path, campaign_id: int, character_id: int) -> None:
    for ext in _KINDS:
        (_folder(upload_dir) / f"{campaign_id}-{character_id}.{ext}").unlink(missing_ok=True)


def save_portrait(
    session: Session, upload_dir: Path, campaign_id: int, character_id: int, data: bytes
) -> None:
    _member(session, campaign_id, character_id)
    if len(data) > MAX_PORTRAIT_BYTES:
        raise ValidationError("That picture is bigger than the 5 MB limit.")
    kind = _kind(data)
    if kind is None:
        raise ValidationError("Choose a PNG, JPEG or WebP picture.")
    remove_portrait(upload_dir, campaign_id, character_id)
    target = _folder(upload_dir) / f"{campaign_id}-{character_id}.{kind}"
    partial = target.with_suffix(target.suffix + ".part")
    partial.write_bytes(data)
    partial.replace(target)
    from dndllm26.db.models import Campaign, now_utc

    campaign = session.get(Campaign, campaign_id)
    if campaign is not None:
        campaign.updated_at = now_utc()  # so the Obsidian vault picks up the new picture
        session.add(campaign)
        session.commit()


def campaign_portraits(session: Session, upload_dir: Path, campaign_id: int) -> dict[str, int]:
    """{character id: version} for each party member with a portrait (version changes on upload)."""
    found: dict[str, int] = {}
    for character_id in session.exec(
        select(Character.id).where(Character.campaign_id == campaign_id)
    ).all():
        hit = portrait_file(upload_dir, campaign_id, int(character_id or 0))
        if hit:
            found[str(character_id)] = int(hit[0].stat().st_mtime)
    return found
