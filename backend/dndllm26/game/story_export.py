"""The campaign as a readable book: party, the story so far, then every turn in order."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Campaign, Character, Turn
from dndllm26.game.chronicle import chronicle_entries


def _party_line(character: Character) -> str:
    line = (
        f"- {character.name} - {character.ancestry} {character.character_class}, "
        f"level {character.level}"
    )
    return f"{line} (hero)" if character.role == "protagonist" else line


def story_markdown(session: Session, campaign_id: int) -> str:
    campaign = session.get(Campaign, campaign_id)
    if campaign is None:
        raise ValueError("Campaign not found.")
    characters = session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
    ).all()
    hero = next((c.name for c in characters if c.role == "protagonist"), "You")
    parts = [f"# {campaign.title}", "", f"*{campaign.setting.strip()}*", ""]
    if characters:
        parts += ["## The party", "", *(_party_line(c) for c in characters), ""]
    entries = [entry.strip() for entry in chronicle_entries(session, campaign_id) if entry.strip()]
    if entries:
        parts += ["## Story so far", "", "\n\n".join(entries), ""]
    parts += ["## The full tale", ""]
    turns = session.exec(
        select(Turn).where(Turn.campaign_id == campaign_id).order_by(Turn.id)  # type: ignore[arg-type]
    ).all()
    if not turns:
        parts += ["The tale has not begun yet.", ""]
    for turn in turns:
        content = turn.content.strip()
        if not content:
            continue
        if turn.speaker == "Player":
            quoted = "\n> ".join(content.splitlines())
            parts += [f"> **{hero}:** {quoted}", ""]
        elif turn.speaker == "Roll":
            parts += [f"*Roll - {' '.join(content.split())}*", ""]
        elif turn.speaker == "System":
            parts += [f"*{' '.join(content.split())}*", ""]
        else:
            parts += [content, ""]
    return "\n".join(parts).rstrip() + "\n"
