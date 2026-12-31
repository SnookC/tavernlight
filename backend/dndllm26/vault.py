"""Keep an Obsidian vault in step with the game.

The vault is plain Markdown, so Obsidian (or any editor) can open it. For each
campaign it writes an overview, one note per party member, NPC and place, and
one session log per day of play. Notes link to each other with [[wiki links]].

Every generated note ends with a "## My notes" heading. Anything written from
that heading down is the player's and is kept when the note is regenerated.
Notes for NPCs and places that drop out of the game's short-term memory are
never deleted.
"""

from __future__ import annotations

import asyncio
import uuid
from collections import OrderedDict
from contextlib import suppress
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
from typing import Iterable

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from dndllm26.game.spellcasting import known_spells
from dndllm26.db.models import (
    Campaign,
    Character,
    FallenHero,
    NpcMemory,
    GameEvent,
    Quest,
    Turn,
    WorldState,
)

logger = logging.getLogger(__name__)

MY_NOTES = "## My notes"
MY_NOTES_STUB = (
    f"{MY_NOTES}\n\n_Write anything here. The game keeps this section when it updates the note._\n"
)
_BAD_CHARS = re.compile(r'[<>:"/\\|?*#^\[\]\x00-\x1f]')
_SPEAKERS = {"Player": "You", "DM": "Game Master", "Roll": "Dice", "System": "Game"}


_TALLY_ROWS = (
    ("moves", "Moves made"),
    ("fights_won", "Fights won"),
    ("fights_fled", "Fights fled"),
    ("foes_defeated", "Foes defeated"),
    ("natural_20s", "Natural 20s"),
    ("natural_1s", "Natural 1s"),
    ("gold_found", "Coin found (gp)"),
)


def hero_choices(resources_json: str) -> dict[str, str]:
    """A hero's path, fighting style and feats, by name, for their note."""
    from dndllm26.game.feats import feat_names
    from dndllm26.game.fighting_styles import STYLES, style_of
    from dndllm26.game.subclasses import subclass_name, subclass_of

    style = style_of(resources_json)
    return {
        "path": subclass_name(subclass_of(resources_json)),
        "style": STYLES[style]["name"] if style in STYLES else "",
        "feats": ", ".join(feat_names(resources_json)),
    }


def _groups_section(session, campaign_id: int) -> str:
    from dndllm26.game.factions import faction_journal

    groups = faction_journal(session, campaign_id)
    if not groups:
        return ""
    return "\n## Groups\n\n" + "".join(
        f"- **{g['name']}**: {g['attitude']}"
        + (f" ({g['notes'][-1]})" if g["notes"] else "")
        + "\n"
        for g in groups
    )


def _deeds_section(session, campaign_id: int) -> str:
    from dndllm26.game.deeds import campaign_deeds

    earned = [deed for deed in campaign_deeds(session, campaign_id) if deed["earned"]]
    if not earned:
        return ""
    return "\n## Deeds\n\n" + "".join(f"- 🏅 **{d['title']}**: {d['how']}\n" for d in earned)


def _night_section(tally: dict) -> str:
    """'Tonight at the table' for a session note, from a Call it a night tally."""
    counts = [f"{tally.get('moves', 0)} moves", f"{tally.get('fights_won', 0)} fights won"]
    if tally.get("fights_other"):
        counts.append(f"{tally['fights_other']} other fights")
    parts = [f"## Tonight at the table\n\n{' · '.join(counts)}"]
    for title, key in (
        ("Levels", "levels"),
        ("Quests finished", "quests_done"),
        ("New quests", "quests_new"),
        ("Deeds", "deeds"),
        ("Found", "loot"),
    ):
        if tally.get(key):
            parts.append(f"**{title}:** " + ", ".join(str(item) for item in tally[key]))
    return "\n\n".join(parts)


def _tally_table(tally: dict[str, int]) -> str:
    rows = "".join(f"| {label} | {tally.get(key, 0)} |\n" for key, label in _TALLY_ROWS)
    return "\n## Adventure so far\n\n| | |\n|---|---|\n" + rows


def safe_name(value: str, fallback: str = "Untitled") -> str:
    """A Windows- and Obsidian-safe note name."""
    cleaned = _BAD_CHARS.sub(" ", value)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().rstrip(". ")
    if cleaned.upper() in {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }:
        cleaned = f"{cleaned} note"
    return cleaned[:80].rstrip(". ") or fallback


def npc_name(description: str) -> str:
    """'Mara, a nervous scribe' -> 'Mara'."""
    return re.split(r"\s+[-–—]\s+|[,:(]", description, maxsplit=1)[0].strip()[:80]


def _as_local(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone()


def _yaml(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def _frontmatter(fields: dict[str, object]) -> str:
    lines = ["---"]
    for key, value in fields.items():
        if isinstance(value, list):
            lines.append(f"{key}:")
            lines.extend(f"  - {_yaml(item)}" for item in value)
        else:
            lines.append(f"{key}: {_yaml(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def write_note(path: Path, generated: str) -> bool:
    """Write the generated part, keeping the player's own section. Returns True if changed."""
    kept = MY_NOTES_STUB
    if path.exists():
        existing = path.read_text(encoding="utf-8")
        index = existing.find(MY_NOTES)
        if index >= 0:
            kept = existing[index:]
        new = generated.rstrip() + "\n\n" + kept
        if new == existing:
            return False
    else:
        new = generated.rstrip() + "\n\n" + kept
    path.parent.mkdir(parents=True, exist_ok=True)
    # A name of its own: as the app restarts, the old one's last sync and the new one's first may meet here.
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_text(new, encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return True


def _bullets(items: Iterable[str], empty: str = "_None yet._") -> str:
    lines = [f"- {item}" for item in items if item]
    return "\n".join(lines) if lines else empty


class CampaignVault:
    def __init__(self, root: Path, portraits_dir: Path | None = None) -> None:
        self.root = root
        self.portraits_dir = portraits_dir

    def _portrait(self, base: Path, campaign_id: int, character: Character) -> str:
        """Copy the hero's portrait into the campaign folder; the embed line for their note."""
        if self.portraits_dir is None or character.id is None:
            return ""
        from dndllm26.game.portraits import portrait_file

        found = portrait_file(self.portraits_dir, campaign_id, character.id)
        if found is None:
            return ""
        ext = found[0].suffix
        target = base / "Portraits" / f"{safe_name(character.name)}{ext}"
        data = found[0].read_bytes()
        if not target.exists() or target.read_bytes() != data:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        return f"![[Portraits/{target.name}|240]]\n\n"

    def folder_names(self, campaigns: list[Campaign]) -> dict[int, str]:
        names: dict[int, str] = {}
        counts: dict[str, int] = {}
        for campaign in campaigns:
            key = safe_name(campaign.title).casefold()
            counts[key] = counts.get(key, 0) + 1
        for campaign in campaigns:
            base = safe_name(campaign.title)
            names[campaign.id] = base if counts[base.casefold()] == 1 else f"{base} {campaign.id}"
        return names

    def write_home(self, campaigns: list[Campaign], folders: dict[int, str]) -> None:
        active = [c for c in campaigns if c.archived_at is None]
        body = (
            "# Tavernlight Vault\n\n"
            "Tavernlight writes your adventures here as you play: an overview for each campaign, "
            "your party, the people you meet, the places you go and a log of every session.\n\n"
            "Each note has a **My notes** section at the bottom. Write there freely; "
            "the game never overwrites it.\n\n"
            "## Campaigns\n\n"
            + _bullets(f"[[{folders[c.id]}]] · {c.setting[:120]}" for c in active)
            + "\n"
        )
        write_note(self.root / "Home.md", body)

    def sync(self, session: Session, campaign: Campaign, folder_name: str) -> int:
        base = self.root / "Campaigns" / folder_name
        changed = 0
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign.id)
        ).first()
        characters = session.exec(
            select(Character).where(Character.campaign_id == campaign.id).order_by(Character.id)
        ).all()
        quests = session.exec(
            select(Quest).where(Quest.campaign_id == campaign.id).order_by(Quest.id)
        ).all()
        turns = session.exec(
            select(Turn).where(Turn.campaign_id == campaign.id).order_by(Turn.created_at, Turn.id)
        ).all()
        fallen = session.exec(
            select(FallenHero)
            .where(FallenHero.campaign_id == campaign.id)
            .order_by(FallenHero.died_at, FallenHero.id)
        ).all()
        place_events = session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign.id, GameEvent.event_type == "choices_updated")
            .order_by(GameEvent.created_at, GameEvent.id)
        ).all()

        location = state.current_location if state else "Unknown"
        npcs = json.loads(state.npcs_json) if state else []
        facts = json.loads(state.facts_json) if state else []

        # Places: every location the story has reported, with what happened there.
        places: OrderedDict[str, dict[str, object]] = OrderedDict()
        for event in place_events:
            payload = json.loads(event.payload_json or "{}")
            place = str(payload.get("location") or "").strip()
            if not place or place.casefold() == "unknown":
                continue
            entry = places.setdefault(place, {"first": event.created_at, "summaries": []})
            entry["last"] = event.created_at
            summary = str(payload.get("summary") or "").strip()
            summaries: list[str] = entry["summaries"]  # type: ignore[assignment]
            if summary and summary not in summaries:
                summaries.append(summary)
        if location and location.casefold() != "unknown" and location not in places:
            places[location] = {
                "first": campaign.updated_at,
                "last": campaign.updated_at,
                "summaries": [],
            }

        # Sessions: one note per local calendar day of play.
        days: OrderedDict[str, list[Turn]] = OrderedDict()
        for turn in turns:
            days.setdefault(_as_local(turn.created_at).strftime("%Y-%m-%d"), []).append(turn)

        party_links = [f"[[{safe_name(c.name)}]]" for c in characters]
        npc_links = [f"[[{safe_name(npc_name(n))}]]" for n in npcs if npc_name(n)]
        place_links = [f"[[{safe_name(p)}]]" for p in places]

        from dndllm26.game.chronicle import chronicle_entries
        from dndllm26.game.tally import campaign_tally

        story = chronicle_entries(session, campaign.id or 0)
        overview = (
            _frontmatter(
                {
                    "type": "campaign",
                    "tone": campaign.tone,
                    "location": location,
                    "updated": _as_local(campaign.updated_at).isoformat(timespec="minutes"),
                }
            )
            + f"\n# {campaign.title}\n\n> {campaign.setting}\n\n"
            + "## Right now\n\n"
            + f"- **Where:** {f'[[{safe_name(location)}]]' if location in places else location}\n"
            + f"- **Goal:** {state.active_objective if state else 'Find an adventure.'}\n"
            + (f"- **Scene:** {state.scene_summary}\n" if state and state.scene_summary else "")
            + ("\n## Story so far\n\n" + "\n\n".join(story) + "\n" if story else "")
            + _tally_table(campaign_tally(session, campaign.id or 0))
            + _deeds_section(session, campaign.id or 0)
            + _groups_section(session, campaign.id or 0)
            + "\n## Party\n\n"
            + _bullets(party_links)
            + (
                "\n\n## Fallen heroes\n\n"
                + _bullets(f"[[{safe_name(hero.name)} (fallen)]]: {hero.cause}" for hero in fallen)
                if fallen
                else ""
            )
            + "\n\n## Quests\n\n"
            + _bullets(
                f"{'✅' if q.status == 'complete' else '❌' if q.status == 'failed' else '⏳'} "
                f"**{q.title}**: {q.objective}"
                for q in quests
            )
            + "\n\n## People met\n\n"
            + _bullets(npc_links)
            + "\n\n## Places\n\n"
            + _bullets(place_links)
            + "\n\n## Things we know\n\n"
            + _bullets(facts)
            + "\n\n## Sessions\n\n"
            + _bullets(f"[[{day} {folder_name}|{day}]]" for day in days)
            + "\n"
        )
        changed += write_note(base / f"{folder_name}.md", overview)

        for character in characters:
            inventory = json.loads(character.inventory_json or "[]")
            spells = [name for name, _level in known_spells(character)]
            conditions = json.loads(character.conditions_json or "[]")
            scores = {
                k: getattr(character, k)
                for k in (
                    "strength",
                    "dexterity",
                    "constitution",
                    "intelligence",
                    "wisdom",
                    "charisma",
                )
            }
            choices = hero_choices(character.resources_json)
            from dndllm26.game.armor import speed_for

            sheet = (
                _frontmatter(
                    {
                        "type": "character",
                        "campaign": campaign.title,
                        "role": character.role,
                        "class": character.character_class,
                        "ancestry": character.ancestry,
                        "level": character.level,
                        "hp": character.current_hp,
                        "max_hp": character.max_hp,
                        "ac": character.armor_class,
                        **({"path": choices["path"]} if choices["path"] else {}),
                    }
                )
                + f"\n# {character.name}\n\n"
                + self._portrait(base, campaign.id or 0, character)
                + f"Level {character.level} {character.ancestry} {character.character_class}"
                + (" · **you**" if character.role == "protagonist" else " · companion")
                + f" in [[{folder_name}]]\n\n"
                + f"**HP** {character.current_hp}/{character.max_hp} · **AC** {character.armor_class}"
                + f" · **Speed** {speed_for(character)} ft\n\n"
                + "".join(
                    f"**{label}** {value}  \n"
                    for label, value in (
                        ("Path", choices["path"]),
                        ("Fighting style", choices["style"]),
                        ("Feats", choices["feats"]),
                    )
                    if value
                )
                + ("\n" if any(choices.values()) else "")
                + "| STR | DEX | CON | INT | WIS | CHA |\n|---|---|---|---|---|---|\n|"
                + "|".join(f" {v} " for v in scores.values())
                + "|\n\n"
                + (f"**Conditions:** {', '.join(map(str, conditions))}\n\n" if conditions else "")
                + "## Gear\n\n"
                + _bullets(map(str, inventory))
                + ("\n\n## Spells\n\n" + _bullets(map(str, spells)) if spells else "")
                + "\n\n## Backstory\n\n"
                + (character.backstory or "_None written._")
                + "\n"
            )
            changed += write_note(base / "Party" / f"{safe_name(character.name)}.md", sheet)

        for hero in fallen:
            sheet = json.loads(hero.sheet_json or "{}")
            note = (
                _frontmatter(
                    {
                        "type": "fallen",
                        "campaign": campaign.title,
                        "class": hero.character_class,
                        "level": hero.level,
                        "place": hero.place,
                        "died": _as_local(hero.died_at).strftime("%Y-%m-%d"),
                    }
                )
                + f"\n# {hero.name} (fallen)\n\n"
                + f"Level {hero.level} {hero.ancestry} {hero.character_class} of [[{folder_name}]]"
                + (" · **was you**" if hero.role == "protagonist" else " · companion")
                + "\n\n"
                + f"**{hero.cause}** At {hero.place}, "
                + _as_local(hero.died_at).strftime("%d %B %Y")
                + ".\n\n"
                + "## Their last gear\n\n"
                + _bullets(map(str, sheet.get("inventory") or []))
                + "\n\n## Their story\n\n"
                + (hero.backstory or "_Untold._")
                + "\n"
            )
            changed += write_note(base / "Fallen" / f"{safe_name(hero.name)} (fallen).md", note)

        feelings = {
            memory.name.casefold(): memory
            for memory in session.exec(
                select(NpcMemory).where(NpcMemory.campaign_id == campaign.id)
            ).all()
        }
        described = {npc_name(d).casefold(): d for d in npcs if npc_name(d)}
        for memory in feelings.values():
            described.setdefault(memory.name.casefold(), memory.name)
        for key, description in described.items():
            name = npc_name(description) or description
            memory = feelings.get(key)
            fields: dict[str, object] = {
                "type": "npc",
                "campaign": campaign.title,
                "last_seen": location,
            }
            feeling = ""
            if memory is not None:
                fields["attitude"] = memory.attitude
                reasons = json.loads(memory.notes_json)
                feeling = (
                    f"**Feels about you:** {memory.attitude}"
                    + ("\n\n" + _bullets(reasons) if reasons else "")
                    + "\n\n"
                )
            note = (
                _frontmatter(fields)
                + f"\n# {name}\n\n"
                + (f"{description}\n\n" if description != name else "")
                + feeling
                + f"Met in [[{folder_name}]]. Last seen around "
                + (f"[[{safe_name(location)}]]" if location in places else location)
                + ".\n"
            )
            changed += write_note(base / "NPCs" / f"{safe_name(name)}.md", note)

        from dndllm26.game.places import place_key, travel_map

        journey = travel_map(session, campaign.id or 0, limit=1000)
        names = [str(item["name"]) for item in journey["places"]]  # type: ignore[index]
        roads: dict[str, list[str]] = {}
        for a, b in journey["routes"]:  # type: ignore[misc]
            roads.setdefault(place_key(names[a]), []).append(names[b])
            roads.setdefault(place_key(names[b]), []).append(names[a])
        for place, info in places.items():
            summaries: list[str] = info["summaries"]  # type: ignore[assignment]
            neighbours = sorted(set(roads.get(place_key(place), [])))
            note = (
                _frontmatter(
                    {
                        "type": "place",
                        "campaign": campaign.title,
                        "first_visit": _as_local(info["first"]).strftime("%Y-%m-%d"),  # type: ignore[arg-type]
                        "last_visit": _as_local(info["last"]).strftime("%Y-%m-%d"),
                    }
                )  # type: ignore[arg-type]
                + f"\n# {place}\n\nA place in [[{folder_name}]]"
                + (" · **the party is here now**" if place == location else "")
                + ".\n\n"
                + "## What happened here\n\n"
                + _bullets(summaries[-12:])
                + (
                    "\n\n## Roads from here\n\n"
                    + _bullets(f"[[{safe_name(other)}]]" for other in neighbours)
                    if neighbours
                    else ""
                )
                + "\n"
            )
            changed += write_note(base / "Places" / f"{safe_name(place)}.md", note)

        nights: dict[str, list[str]] = {}
        for event in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign.id, GameEvent.event_type == "session_end")
            .order_by(GameEvent.created_at, GameEvent.id)
        ).all():
            day = _as_local(event.created_at).strftime("%Y-%m-%d")
            nights.setdefault(day, []).append(
                _night_section(json.loads(event.payload_json or "{}"))
            )
        for day, day_turns in days.items():
            lines = []
            for turn in day_turns:
                who = _SPEAKERS.get(turn.speaker, turn.speaker)
                when = _as_local(turn.created_at).strftime("%H:%M")
                text = turn.content.strip()
                if turn.speaker == "DM":
                    lines.append(f"**{who}** · {when}\n\n{text}")
                elif turn.speaker == "Player":
                    lines.append(f"> **{who}** · {when}: {text}")
                else:
                    lines.append(f"*{who} · {when}: {text}*")
            note = (
                _frontmatter({"type": "session", "campaign": campaign.title, "date": day})
                + f"\n# {campaign.title} · {day}\n\nBack to [[{folder_name}]]\n\n"
                + "".join(f"{night}\n\n" for night in nights.get(day, []))
                + "\n\n".join(lines)
                + "\n"
            )
            changed += write_note(base / "Sessions" / f"{day} {folder_name}.md", note)
        return changed


def sync_all(
    engine: Engine,
    root: Path,
    since: dict[int, datetime] | None = None,
    *,
    portraits_dir: Path | None = None,
) -> int:
    """Sync every campaign changed since its last sync. Mutates ``since``."""
    since = {} if since is None else since
    vault = CampaignVault(root, portraits_dir)
    changed = 0
    with Session(engine) as session:
        campaigns = list(session.exec(select(Campaign).order_by(Campaign.id)).all())
        folders = vault.folder_names(campaigns)
        vault.write_home(campaigns, folders)
        for campaign in campaigns:
            stamp = campaign.updated_at
            if since.get(campaign.id) == stamp:
                continue
            try:
                changed += vault.sync(session, campaign, folders[campaign.id])
                since[campaign.id] = stamp
            except Exception:  # A vault problem must never stop the game.
                logger.exception("Vault sync failed", extra={"campaign_id": campaign.id})
    return changed


class VaultWorker:
    def __init__(
        self, engine: Engine, root: Path, interval: float, portraits_dir: Path | None = None
    ) -> None:
        self.engine = engine
        self.root = root
        self.portraits_dir = portraits_dir
        self.interval = interval
        self._since: dict[int, datetime] = {}
        self._task: asyncio.Task[None] | None = None

    def _sync(self) -> int:
        return sync_all(self.engine, self.root, self._since, portraits_dir=self.portraits_dir)

    async def start(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self._task = asyncio.create_task(self._run(), name="vault-sync")

    async def _run(self) -> None:
        while True:
            try:
                await asyncio.to_thread(self._sync)
            except Exception:
                logger.exception("Vault sync pass failed")
            await asyncio.sleep(self.interval)

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
        # Final pass so the last turn is always written.
        with suppress(Exception):
            await asyncio.to_thread(self._sync)
