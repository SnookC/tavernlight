"""The campaign as a book to keep: one HTML file with a title page, the cast (portraits and all), chapters, the
people, the deeds and the last page. It opens in any browser, needs nothing else, and prints well.

The rolls and the game's own notes are there, but folded away: a box at the top shows them."""

from __future__ import annotations

import base64
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

from sqlmodel import Session, col, select

from dndllm26.db.models import (
    Campaign,
    Character,
    FallenHero,
    GameEvent,
    NpcMemory,
    Quest,
    Turn,
)

SCENES = 14  # a chapter has at least so many scenes before the next place may begin another
MOST_SCENES = 40  # and never more than this
_NUMBERS = (
    "One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen Seventeen "
    "Eighteen Nineteen Twenty"
).split()
_NOT_A_PLACE = {"campaign opening", "", "unknown"}


@dataclass
class Chapter:
    turns: list[Turn] = field(default_factory=list)
    places: Counter = field(default_factory=Counter)
    days: list[int] = field(default_factory=list)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _timeline(session: Session, campaign_id: int) -> list[tuple[datetime, str, str]]:
    """When the hero came to a place, and when a day began, in the order it happened."""
    found = []
    for event in session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id,
               col(GameEvent.event_type).in_(["choices_updated", "clock"]))
        .order_by(col(GameEvent.id))
    ):  # fmt: skip
        facts = json.loads(event.payload_json or "{}")
        if event.event_type == "clock":
            found.append((_aware(event.created_at), "day", str(facts.get("day", ""))))
        elif place := str(facts.get("location", "")).strip():
            found.append((_aware(event.created_at), "place", place))
    return found


def chapters(session: Session, campaign_id: int) -> list[Chapter]:
    """The tale cut where the hero moves on, or where the player went to bed."""
    turns = session.exec(
        select(Turn).where(Turn.campaign_id == campaign_id).order_by(col(Turn.id))
    ).all()
    marks = _timeline(session, campaign_id)
    done: list[Chapter] = []
    now, at, place, day = Chapter(), 0, "", 1
    scenes, last = 0, None
    for turn in turns:
        if turn.speaker == "System" and turn.content.startswith("Campaign created."):
            continue
        when = _aware(turn.created_at)
        moved = False
        # A scene's place is written down just after the scene: look a moment ahead.
        while at < len(marks) and marks[at][0] <= when + timedelta(seconds=2):
            _then, kind, value = marks[at]
            if kind == "day" and value.isdigit():
                day = int(value)
            elif kind == "place":
                moved = moved or value.casefold() != place.casefold()
                place = value
            at += 1
        slept = last is not None and when - last >= timedelta(hours=2)
        starts = turn.speaker == "Player" or not now.turns
        if starts and scenes and (
            (scenes >= SCENES and (moved or slept)) or scenes >= MOST_SCENES
        ):  # fmt: skip
            done.append(now)
            now, scenes = Chapter(), 0
        now.turns.append(turn)
        if turn.speaker == "DM":
            scenes += 1
            if place.casefold() not in _NOT_A_PLACE:
                now.places[place] += 1
        now.days.append(day)
        last = when
    if now.turns:
        done.append(now)
    return done


def _quotes(text: str) -> str:
    """Printer's quotation marks: \u201cthis\u201d and it\u2019s."""
    text = re.sub(r'(^|[\s(\[\u2014-])"', "\\1\u201c", text).replace('"', "\u201d")
    return re.sub(r"(^|[\s(\[\u201c])'(?=\w)", "\\1\u2018", text).replace("'", "\u2019")


def _paragraphs(text: str) -> str:
    parts = [part for part in re.split(r"\n\s*\n", text.strip()) if part.strip()]
    return "".join(f"<p>{escape(_quotes(' '.join(part.split())))}</p>" for part in parts)


_ROMAN = ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))


def _roman(number: int) -> str:
    said = ""
    for value, sign in _ROMAN:
        said += sign * (number // value)
        number %= value
    return said


def _title(chapter: Chapter, used: Counter) -> str:
    """The place it mostly happens in, or else another place in it that hasn't had a chapter yet."""
    if not chapter.places:
        return "On the way"
    names = [name.split(",")[0].strip() for name, _count in chapter.places.most_common()]
    name = next((one for one in names if not used[one.casefold()]), names[0])
    used[name.casefold()] += 1
    times = used[name.casefold()]
    name = name[:1].upper() + name[1:]
    return name if times == 1 else f"{name} {_roman(times)}"


def _when(days: list[int]) -> str:
    first, last = min(days), max(days)
    return f"Day {first}" if first == last else f"Days {first} to {last}"


def _turn(turn: Turn, hero: str, opens: bool = False) -> str:
    text = turn.content.strip()
    if not text:
        return ""
    if turn.speaker == "Player":
        return f'<div class="move" aria-label="{escape(hero)}">{_paragraphs(text)}</div>'
    if turn.speaker in {"Roll", "System"}:
        return f'<p class="dice">{escape(" ".join(text.split()))}</p>'
    if text.startswith("Epilogue\n"):
        return f'<section class="last"><h2>Epilogue</h2>{_paragraphs(text[len("Epilogue") :])}</section>'
    return f'<div class="scene{" opens" if opens else ""}">{_paragraphs(text)}</div>'


def _portrait(upload_dir: Path | None, campaign_id: int, character: Character) -> str:
    from dndllm26.game.portraits import portrait_file

    hit = portrait_file(upload_dir, campaign_id, character.id or 0) if upload_dir else None
    if not hit:
        letter = escape(character.name[:1].upper())
        return f'<span class="face" aria-hidden="true">{letter}</span>'
    data = base64.b64encode(hit[0].read_bytes()).decode("ascii")
    return f'<img class="face" alt="" src="data:{hit[1]};base64,{data}">'


def _cast(session: Session, campaign: Campaign, upload_dir: Path | None) -> str:
    cid = campaign.id or 0
    party = session.exec(
        select(Character).where(Character.campaign_id == cid).order_by(col(Character.id))
    ).all()
    rows = [
        f"<li>{_portrait(upload_dir, cid, one)}<div><b>{escape(one.name)}</b> "
        f"<i>{escape(one.ancestry)} {escape(one.character_class)}, level {one.level}</i>"
        f"<p>{escape(' '.join(one.backstory.split())[:420])}</p></div></li>"
        for one in party
    ]
    dead = session.exec(select(FallenHero).where(FallenHero.campaign_id == cid)).all()
    if dead:
        names = ", ".join(escape(one.name) for one in dead)
        rows.append(f'<li class="dead"><div>In memory of {names}.</div></li>')
    return f'<ul class="cast">{"".join(rows)}</ul>'


def _people(session: Session, campaign_id: int) -> str:
    rows = session.exec(
        select(NpcMemory).where(NpcMemory.campaign_id == campaign_id).order_by(NpcMemory.name)
    ).all()
    told = []
    for one in rows[:80]:
        notes = [str(note) for note in json.loads(one.notes_json or "[]")]
        about = f": {escape(notes[-1])}" if notes else ""
        told.append(f"<dt>{escape(one.name)}</dt><dd>{escape(one.attitude)}{about}</dd>")
    return (
        f'<section><h2>The people</h2><dl class="people">{"".join(told)}</dl></section>'
        if told
        else ""
    )


def _deeds(session: Session, campaign_id: int) -> str:
    from dndllm26.game.deeds import campaign_deeds

    done = session.exec(
        select(Quest.title).where(Quest.campaign_id == campaign_id, Quest.status == "complete")
        .order_by(col(Quest.id))
    ).all()  # fmt: skip
    deeds = [str(one["title"]) for one in campaign_deeds(session, campaign_id) if one["earned"]]
    rows = [f"<li>{escape(one)}</li>" for one in [*done, *deeds] if one]
    return (
        f'<section><h2>What was done</h2><ul class="deeds">{"".join(rows)}</ul></section>'
        if rows
        else ""
    )


_STYLE = """
:root{--paper:#f7f1e3;--ink:#2a221a;--soft:#6f6252;--rule:#c9b896;--red:#8a2f22}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:18px/1.65 Georgia,"Iowan Old Style","Palatino Linotype",serif}
main{max-width:38em;margin:0 auto;padding:0 1.4em 6em}
header{min-height:92vh;display:grid;place-content:center;text-align:center;padding:2em 1.4em}
header h1{font-size:clamp(2.2em,8vw,3.8em);line-height:1.1;font-weight:400;margin:0 0 .4em;text-wrap:balance}
header p{max-width:30em;margin:0 auto;color:var(--soft);font-style:italic}
header small{display:block;margin-top:2.4em;color:var(--soft)}
#dice{position:absolute;opacity:0}#dice:focus-visible~.show label{outline:2px solid var(--red);outline-offset:4px}
.show{position:sticky;top:0;z-index:1;background:var(--paper);border-bottom:1px solid var(--rule);padding:.5em 1em;font-size:.8em;text-align:center}
h2{font-weight:400;font-size:1.7em;text-align:center;margin:3.4em 0 .2em;line-height:1.25;text-wrap:balance}
.show label{cursor:pointer;text-decoration:underline;text-decoration-color:var(--rule);text-underline-offset:3px}
.number{display:block;font-size:.5em;letter-spacing:.14em;color:var(--red);margin-bottom:.5em}
.when{text-align:center;color:var(--soft);font-style:italic;margin:0 0 1.8em}
p{margin:0 0 .9em}
.scene p{text-align:justify;hyphens:auto}
section{scroll-margin-top:3em}
.opens p:first-child::first-letter{float:left;font-size:3.3em;line-height:.86;padding:.05em .1em 0 0;color:var(--red)}
.move{margin:1.2em 0;padding-left:1em;border-left:2px solid var(--rule);font-style:italic;color:#4b3f31}
.dice{display:none;font:.72em/1.5 ui-monospace,Consolas,monospace;color:var(--soft);margin:.4em 0}
#dice:checked~main .dice{display:block}
.contents{list-style:none;padding:0;margin:1em 0}.contents li{display:flex;gap:.6em;align-items:baseline;border-bottom:1px dotted var(--rule);padding:.25em 0}
.contents a{color:inherit;text-decoration:none;flex:1}.contents a:hover{color:var(--red)}.contents span{color:var(--soft);font-size:.8em}
.cast{list-style:none;padding:0}.cast li{display:flex;gap:1em;margin:0 0 1.4em}.cast p{margin:.2em 0 0;font-size:.88em;color:var(--soft)}
.face{flex:none;width:84px;height:84px;border-radius:50%;object-fit:cover;border:1px solid var(--rule);display:grid;place-content:center;font-size:2em;color:var(--red)}
.dead{font-style:italic;justify-content:center;color:var(--soft)}
.people dt{font-weight:700}.people dd{margin:0 0 .7em;color:var(--soft);font-size:.9em}
.last{border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);margin:4em 0;padding:0 0 2em}
@media print{body{font-size:11.5pt;background:#fff}.show{display:none}header{min-height:auto;height:85vh}h2{break-before:page}.contents h2,.last h2{break-before:auto}.move,.dice{break-inside:avoid}}
@media (max-width:480px){body{font-size:16.5px}.scene p{text-align:left}}
"""


def story_book(session: Session, campaign_id: int, upload_dir: Path | None = None) -> str:
    """The whole book, as one page of HTML."""
    campaign = session.get(Campaign, campaign_id)
    if campaign is None:
        raise ValueError("Campaign not found.")
    hero = (
        session.exec(
            select(Character.name).where(
                Character.campaign_id == campaign_id, Character.role == "protagonist"
            )
        ).first()
        or "The hero"
    )
    used: Counter = Counter()
    contents, told = [], []
    for number, chapter in enumerate(chapters(session, campaign_id), start=1):
        name, when = _title(chapter, used), _when(chapter.days)
        count = _NUMBERS[number - 1] if number <= len(_NUMBERS) else str(number)
        contents.append(f'<li><a href="#c{number}">{escape(name)}</a><span>{when}</span></li>')
        first = next((one for one in chapter.turns if one.speaker == "DM"), None)
        told.append(
            f'<section class="chapter" id="c{number}"><h2><span class="number">Chapter {count}</span>{escape(name)}</h2>'
            f'<p class="when">{when}</p>{"".join(_turn(turn, hero, turn is first) for turn in chapter.turns)}</section>'
        )
    title = escape(campaign.title)
    last = max((max(one.days) for one in chapters(session, campaign_id)), default=1)
    body = "".join(told) or "<p>The tale has not begun yet.</p>"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{_STYLE}</style></head><body>
<header><h1>{title}</h1><p>{escape(" ".join(campaign.setting.split()))}</p><small>The tale of {escape(hero)}, told over {last} day{"" if last == 1 else "s"}</small></header>
<input type="checkbox" id="dice"><div class="show"><label for="dice">Show or hide the dice</label></div>
<main><section><h2>The company</h2>{_cast(session, campaign, upload_dir)}</section>
<section class="contents"><h2>Contents</h2><ul class="contents">{"".join(contents)}</ul></section>
{body}
{_deeds(session, campaign_id)}{_people(session, campaign_id)}</main></body></html>
"""
