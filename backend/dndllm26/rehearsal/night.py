"""A rehearsal from beginning to end: plays evenings on a copy of the game, looks at what keeps going wrong, tries a
lesson against it on the same scenes, and keeps those that help. Steps aside whenever somebody plays for real."""

from __future__ import annotations

import asyncio
from copy import copy
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime
import json
import logging
from pathlib import Path
import random
import shutil
import sys
from time import monotonic
from typing import Any


from dndllm26 import desktop
from dndllm26.core.errors import AppError, ConflictError, NotFoundError
from dndllm26.game.narration import bounded_narration
from dndllm26.game.telling import Manner, named, up_to_the_first_slip
from dndllm26.game.text import leave_to_player, trim_dm_text, without_stock_endings
from dndllm26.llm.client import ModelService
from dndllm26.rehearsal.lessons import (
    LUCK,
    SURE,
    SURE_TWICE,
    Lesson,
    LessonBook,
    Tally,
    better,
    better_way,
    says_the_same,
    tidy,
)
from dndllm26.rehearsal.notebook import Notebook
from dndllm26.rehearsal.player import PERSONAS, Persona, Player, fight_move
from dndllm26.rehearsal.slips import KIND, KINDS, Scene, slips_in, taken_out
from dndllm26.rehearsal.audition import (
    EVENINGS, SCENES, TO_READ as TO_COMPARE, Auditions, different_scenes, outcome,
)  # fmt: skip
from dndllm26.rehearsal.books import Books
from dndllm26.rehearsal.card import another_full_screen
from dndllm26.rehearsal.evenings import Evenings
from dndllm26.rehearsal.pairs import Choice, Pairs
from dndllm26.rehearsal.regular import EVERY, LEVELS, LONG, Regular
from dndllm26.rehearsal.stage import Began, Stage
from dndllm26.rehearsal.ways import NAME, WAY, WAYS

logger = logging.getLogger(__name__)

MOVES = 14  # in an evening
AUDITION = "Told by "  # and the name: how a pair from an audition is called
STUCK = 18  # moves at the place of a job, and it still isn't done
PATIENCE = 75.0  # seconds after the player's last move before the rehearsal goes on
SLOW = 90.0  # seconds for one turn: that's worth a line in the report
ENOUGH = 5  # scenes with the same mistake before a lesson is tried against it
WRONG_ONES, FINE_ONES = 8, 4  # scenes that a lesson is tried on
WAY_WRONG, WAY_FINE = (
    10,
    8,
)  # and that another way of telling is tried on: it has to do with every mistake
GLANCE = 20.0  # seconds between two looks whether the other program is still there
PAUSE = (
    300.0  # how long the graphics card is left alone when it's in use, and the longest that gets
)
LONGEST_PAUSE = 1800.0
TO_READ = 8  # pairs of scenes that wait for the player, at most, before no more are made
OWN_IDEAS = 3  # of the storyteller's own, against one mistake in one night
WEIGHTS = {one.key: one.weight for one in KINDS}
CLASSES = ("Fighter", "Wizard", "Rogue", "Cleric", "Bard", "Druid", "Ranger", "Paladin", "Barbarian", "Monk", "Sorcerer", "Warlock")  # fmt: skip
FOLK = ("Human", "Elf", "Dwarf", "Halfling", "Gnome", "Tiefling", "Orc", "Dragonborn", "Goliath")
NAMES = ("Ansel Birk", "Tilda Rook", "Corin Vale", "Maeve Ashdown", "Odo Finch", "Sable Wren", "Ivo Marsh", "Nell Harrow", "Bram Sedge", "Una Thorne")  # fmt: skip


@dataclass(slots=True)
class Finding:
    """Something that a lesson can't mend: it's for whoever builds the game."""

    what: str
    where: str
    told: str
    times: int = 1


@dataclass(slots=True)
class Night:
    began: str = ""
    until: float = 0.0
    minutes: int = 0
    doing: str = ""
    evenings: int = 0
    turns: int = 0
    scenes: int = 0
    wrong: Counter[str] = field(default_factory=Counter)
    learned: list[str] = field(default_factory=list)
    tried: list[str] = field(default_factory=list)
    hopeful: list[str] = field(default_factory=list)  # helped once: that can be luck
    told: dict[str, int] = field(default_factory=lambda: {"of": 0, "without": 0, "with": 0})
    against: Counter[str] = field(default_factory=Counter)  # lessons tried against each mistake
    ideas: Counter[str] = field(default_factory=Counter)  # of its own, against each
    trials: int = 0
    unlearned: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    examples: dict[str, list[str]] = field(default_factory=dict)  # of each mistake, for the report
    log: list[str] = field(default_factory=list)
    ended: str = ""
    seconds: float = 0.0  # spent on turns
    jobs: list[tuple[str, int]] = field(default_factory=list)  # seen through, and in how many moves
    jobs_taken: int = 0
    jobs_failed: list[str] = field(default_factory=list)
    audition: str = ""  # another storyteller, who is being listened to


class Rehearsals:
    def __init__(
        self, home: Path, settings: Any, models: ModelService, book: LessonBook, notebook: Notebook
    ) -> None:
        self.home, self._settings, self._models = home, settings, models
        self.book, self._notebook = book, notebook
        self.night = Night()
        self._task: asyncio.Task[None] | None = None
        self._chance = random.Random()
        self._last = self._read_last()
        self._seen: dict[str, set[int]] = {}  # which scenes each lesson has been tried on
        self._undecided: set[str] = set()  # ways whose second trial said neither yes nor no
        self._read: set[int] = set()  # and which have been told both ways for the player
        self.pairs = Pairs(home / "pairs.json", self._chance)
        self.evenings = Evenings(home / "evenings.json")
        self.auditions = Auditions(home / "auditions.json")
        self._end = ""  # how the hero of this evening is doing
        self._pause = PAUSE

    # --- Beginning and ending ---------------------------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self, minutes: int, audition: str = "") -> None:
        if self.running:
            raise ConflictError("It's rehearsing already.")
        if not self._models.chat_model:
            raise ConflictError("There's no storyteller yet.")
        there = set(await self._models.list_models())  # says so now if nobody's there
        if audition and audition not in there:
            raise NotFoundError("That storyteller isn't installed.")
        if audition == self._models.chat_model:
            raise ConflictError("That one tells your stories already.")
        self.night = Night(
            began=datetime.now().isoformat(timespec="minutes"), minutes=minutes, until=monotonic() + minutes * 60, doing="Setting the stage", audition=audition
        )  # fmt: skip
        self._task = asyncio.create_task(self._go())

    async def stop(self) -> None:
        task = self._task
        if task is not None and not task.done():
            self.night.ended = "Stopped."
            task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await task

    async def _go(self) -> None:
        night = self.night
        desktop.activity.begin()  # the game stays up with its window closed
        awake = asyncio.create_task(_keep_awake())
        try:
            shutil.rmtree(self.home / "stage", ignore_errors=True)
            async with Stage(self.home / "stage", self._settings, self._models, self.book) as stage:
                personas = list(PERSONAS)
                self._chance.shuffle(personas)
                if night.audition:
                    await self._audition(stage, night.audition, personas)
                while monotonic() < night.until and not night.audition:
                    await self._evening(stage, personas[night.evenings % len(personas)])
                    night.evenings += 1
                    await self._learn(stage.notebook)
                    if night.evenings % 4 == 0:
                        await self._look_again(stage.notebook)
                    await self._for_reading(stage.notebook)
            night.ended = "The audition is over." if night.audition else "The time was up."
        except asyncio.CancelledError:
            night.ended = night.ended or "Stopped."
            raise
        except Exception as problem:
            logger.exception("The rehearsal broke off")
            said = problem.message if isinstance(problem, AppError) else type(problem).__name__
            night.ended = f"It broke off: {said}"
        finally:
            awake.cancel()
            desktop.activity.end()
            night.doing = ""
            self._write_last()

    async def _audition(self, stage: Stage, other: str, personas: list[Persona]) -> None:
        """A few evenings for the scenes, and then both of them tell each of those afresh, one after the other, so that
        the graphics card doesn't have to change horses with every scene."""
        night, mine = self.night, self._models.chat_model
        while len(different_scenes(stage.notebook.scenes)) < SCENES and night.evenings < EVENINGS:
            await self._evening(stage, personas[night.evenings % len(personas)], short=True)
            night.evenings += 1
        scenes = different_scenes(stage.notebook.scenes)
        them = copy(self._models)
        them.chat_model = other
        told: dict[str, list[tuple[str, float]]] = {}
        for model, teller in ((mine, self._models), (other, them)):
            self._say(f"{model} tells {len(scenes)} scenes")
            told[model] = []
            for scene in [*scenes[:1], *scenes]:  # the first one twice: it pays for the loading
                await self._after_you()
                system, prompt, manner = self.book.taught(scene.system, scene.prompt, model)
                at = monotonic()
                draft = await self._tell(system, prompt, scene, manner, models=teller)
                told[model].append((draft, monotonic() - at))
            del told[model][0]
        await them.let_go(them.endpoint)
        ours, theirs = Tally(), Tally()
        for scene, (plain, took), (changed, took_them) in zip(scenes, told[mine], told[other], strict=True):  # fmt: skip
            if not (plain and changed):
                continue
            for tally, draft, seconds in ((ours, plain, took), (theirs, changed, took_them)):
                left = len(leave_to_player(without_stock_endings(draft), scene.action).split())
                tally.add(draft, slips_in(draft, scene), left=left, seconds=seconds, weights=WEIGHTS)  # fmt: skip
        when = datetime.now().isoformat(timespec="minutes")
        self.auditions.keep(outcome(other, mine, when, theirs, ours))
        for scene, (plain, _), (changed, _) in list(zip(scenes, told[mine], told[other], strict=True))[:TO_COMPARE]:  # fmt: skip
            self.pairs.add(f"{AUDITION}{other}", mine, scene.action, _as_shown(plain, scene), _as_shown(changed, scene), [])  # fmt: skip

    async def _after_you(self) -> None:
        """Whoever plays for real comes first, whatever they play. The night is so much longer for it."""
        night, model = self.night, self._models.chat_model
        doing, stepped_aside = night.doing, False

        async def rest(seconds: float) -> None:
            began = monotonic()
            await asyncio.sleep(seconds)
            night.until += monotonic() - began

        while True:
            if (gone := monotonic() - desktop.activity.played_at) < PATIENCE:
                night.doing = "Waiting, because you're playing"
                await rest(min(5.0, PATIENCE - gone + 0.1))
            elif another_full_screen():
                night.doing = "Waiting, because another program has the whole screen"
                if not stepped_aside:
                    await self._models.let_go(self._models.endpoint)
                    self._models.pace.forget(model)
                stepped_aside = True
                await rest(GLANCE)
            elif self._models.pace.slow(model):
                # Something else is at work on the graphics card. It gets all of it for a while, and the storyteller
                # is loaded anew afterwards: one that was loaded in a crowd stays slow.
                night.doing = "Waiting, because something else is using the graphics card"
                await self._models.let_go(self._models.endpoint)
                await rest(self._pause)
                self._pause = min(LONGEST_PAUSE, self._pause * 2)
                self._models.pace.forget(model)
            else:
                break
        if self._models.pace.steady(model):
            self._pause = PAUSE
        night.doing = doing

    def _say(self, doing: str) -> None:
        self.night.doing = doing
        self.night.log.append(f"{datetime.now():%H:%M} {doing}")
        del self.night.log[:-60]

    def _find(self, what: str, where: str, told: str) -> None:
        for one in self.night.findings:
            if one.what == what and one.where.partition(",")[0] == where.partition(",")[0]:
                one.times += 1
                return
        self.night.findings.append(Finding(what, where, told[:1500]))
        del self.night.findings[60:]

    # --- An evening on the stage ------------------------------------------------------------------------

    async def _evening(self, stage: Stage, persona: Persona, *, short: bool = False) -> None:
        night, chance = self.night, self._chance
        klass, folk, name = chance.choice(CLASSES), chance.choice(FOLK), chance.choice(NAMES)
        level = 1
        player = Player(persona, self._models, chance)
        if (
            night.evenings % EVERY == 1 and not short
        ):  # a long one, by somebody who sees a job through
            player, level = Regular(self._models, chance), chance.choice(LEVELS)
            persona = player.persona
        player.hero = f"{name}, a level {level} {folk} {klass}"
        self._say(
            f"Evening {night.evenings + 1}: {name}, {folk} {klass}, played by {persona.called}"
        )
        await self._after_you()  # an opening takes the storyteller too
        began = await stage.begin(name, folk, klass, chance, level)
        said: dict[int, dict[str, Any]] = {}
        self._end = ""
        try:
            await self._play(stage, began, player, f"{klass}, {persona.key}, {began.story}", said)
        finally:
            told = [said[one] for one in sorted(said)]
            self.evenings.add(
                began.title, f"{name}, {folk} {klass}", persona.called, told, self._end
            )

    async def _play(
        self,
        stage: Stage,
        began: Began,
        player: Player,
        where: str,
        said: dict[int, dict[str, Any]],
    ) -> None:
        """An evening's moves. What's said goes into `said`, by its number."""
        night, books = self.night, Books()
        try:
            await self._moves(stage, began, player, where, said, books)
        finally:
            night.jobs += books.done
            night.jobs_taken += len(books.done) + len(books.taken) + len(books.failed)
            night.jobs_failed += books.failed

    async def _moves(
        self,
        stage: Stage,
        began: Began,
        player: Player,
        where: str,
        said: dict[int, dict[str, Any]],
        books: Books,
    ) -> None:
        night = self.night
        same, last_place = 0, ""
        before = await stage.look(began.campaign)
        for _ in range(LONG if isinstance(player, Regular) else MOVES):
            if monotonic() >= night.until:
                return
            await self._after_you()
            at = monotonic()
            what = await self._turn(stage, began.campaign, player, where)
            took = monotonic() - at
            night.turns += 1
            night.seconds += took
            if took > SLOW:
                self._find("A turn took very long", where, f"{round(took)} seconds for: {what}")
            if what == "over":
                return
            detail = await stage.look(began.campaign)
            fresh = [turn for turn in detail.get("turns") or [] if turn["id"] not in said]
            said.update((turn["id"], turn) for turn in fresh)
            _with_the_letter(fresh, detail)
            told = [str(turn["content"]) for turn in fresh if turn["speaker"] == "DM"]
            notes = [str(turn["content"]) for turn in fresh if turn["speaker"] == "System"]
            for wrong, how in books.look(before, detail, told, notes):
                self._find(wrong, where, f"{what}\n{how}")
            books.jobs(
                detail,
                there=Regular.is_there(detail, stage.place(detail)) and not stage.fighting(detail),
            )
            before = detail
            if isinstance(player, Regular):
                self._how_it_goes(player, books, stage, detail, where)
            self._end = self.evenings.how_they_are(detail)
            self._count(stage.notebook)
            place = json.dumps([stage.place(detail), stage.choices(detail)])
            # In a fight the place stays the same, as it should.
            same = same + 1 if place == last_place and not stage.fighting(detail) else 0
            last_place = place
            if same == 5:
                self._find(
                    "Five moves changed neither the place nor the suggested actions",
                    where,
                    stage.last_words(detail),
                )
            choices = stage.choices(detail)
            if not choices and not detail.get("pending_roll") and not stage.fighting(detail):
                self._find("No suggested actions", where, stage.last_words(detail))

    def _how_it_goes(
        self, player: Regular, books: Books, stage: Stage, detail: dict[str, Any], where: str
    ) -> None:
        """A job that can't be got to, or that nothing finishes, is for whoever builds the game."""
        if player.lost:
            self._find("The place of a job couldn't be reached", where, f"{player.lost}\n{stage.last_words(detail)}")  # fmt: skip
            player.lost = ""
        for title, moves in books.there.items():
            if moves == STUCK and title in books.taken:
                self._find("A job that nothing finishes", where, f"{title}: {moves} moves at the right place.\n{stage.last_words(detail)}")  # fmt: skip

    async def _turn(self, stage: Stage, campaign: int, player: Player, where: str) -> str:
        detail = await stage.look(campaign)
        if detail.get("needs_successor") or detail.get("campaign", {}).get("archived_at"):
            return "over"
        if roll := detail.get("pending_roll"):
            return await self._post(
                stage,
                f"/campaigns/{campaign}/rolls/{roll['id']}/resolve/stream",
                {},
                where,
                "a roll",
                detail,
            )
        fight = detail.get("encounter") or {}
        if stage.fighting(detail):
            move = fight_move(fight, self._chance)
            if move is None:
                return "over"
            return await self._post(
                stage,
                f"/campaigns/{campaign}/encounters/{fight['id']}/actions/stream",
                move,
                where,
                f"in a fight: {move['action_id']}",
                detail,
            )
        scene, choices = stage.last_scene(detail), stage.choices(detail)
        if isinstance(player, Regular):
            if (pressed := player.button(detail)) and await stage.does(campaign, *pressed):
                detail = await stage.look(campaign)
            words = await player.next(detail, stage.place(detail), scene, choices)
        else:
            words = await player.move(scene, choices)
        return await self._post(
            stage, f"/campaigns/{campaign}/actions/stream", {"content": words}, where, words, detail
        )

    async def _post(
        self,
        stage: Stage,
        path: str,
        body: dict[str, Any],
        where: str,
        what: str,
        detail: dict[str, Any],
    ) -> str:
        code, text = await stage.post(path, body)
        if code >= 500 or "event: error" in text:
            self._find(
                "The game itself stumbled",
                where,
                f"{what}\n{_what_broke(text)}\n\nBefore that:\n{stage.last_words(detail)}",
            )
        return what

    def _count(self, notebook: Notebook) -> None:
        night = self.night
        if notebook.written > night.scenes and notebook.scenes:
            scene = notebook.scenes[-1]
            for key in scene.slips:
                shown = night.examples.setdefault(key, [])
                if len(shown) < 6:
                    gone = taken_out(key, scene)
                    shown.append(
                        f"> {scene.action}\n\n{' '.join(scene.draft.split())[:1200]}"
                        + (f"\n\nTaken out: {' / '.join(gone)}" if gone else "")
                    )
        night.scenes, night.wrong = notebook.written, Counter(notebook.wrong)

    # --- Learning -----------------------------------------------------------------------------------------

    def _scenes(
        self, kind: str, *books: Notebook, leave: set[int] | None = None
    ) -> tuple[list[Scene], list[Scene]]:
        wrong: list[Scene] = []
        fine: list[Scene] = []
        for book in books:
            wrong += book.with_slip(kind, WRONG_ONES - len(wrong), leave or set())
            fine += book.without_slip(kind, FINE_ONES - len(fine), self._chance, leave or set())
        return wrong, fine

    def _any_scenes(
        self, *books: Notebook, leave: set[int] | None = None
    ) -> tuple[list[Scene], list[Scene]]:
        """For another way of telling: scenes with anything wrong in them, and some without."""
        seen, wrong, fine = leave or set(), [], []
        moves: Counter[str] = Counter()
        for book in books:
            for scene in reversed(book.scenes):
                if id(scene) in seen or moves[scene.action] >= 2:
                    continue
                moves[scene.action] += 1
                (wrong if scene.slips else fine).append(scene)
        return wrong[:WAY_WRONG], self._chance.sample(fine, min(WAY_FINE, len(fine)))

    async def _learn(self, notebook: Notebook) -> None:
        """One trial after every evening: a second look at what has helped once, then a way of telling and a lesson in
        words by turns."""
        model = self._models.chat_model
        books = (notebook, self._notebook)
        for lesson in self.book.on_trial(model):  # a second time, on other scenes
            used = self._seen.get(lesson.text, set())
            if lesson.change:
                wrong, fine = self._any_scenes(*books, leave=used)
                ready = len(wrong) >= WAY_WRONG and len(fine) >= WAY_FINE
            else:
                wrong, fine = self._scenes(lesson.kind, *books, leave=used)
                ready = lesson.kind in KIND and len(wrong) >= WRONG_ONES and len(fine) >= FINE_ONES
            if ready:
                if await self._prove(lesson, wrong, fine, model) and lesson.change:
                    # It tells in another way now: what went wrong before says nothing any more.
                    for book in books:
                        book.scenes.clear()
                    self._seen.clear()
                return
        self.night.trials += 1
        first, then = self._another_way, self._a_lesson
        if self.night.trials % 2 == 0:
            first, then = then, first
        if not await first(model, books):
            await then(model, books)

    async def _another_way(self, model: str, books: tuple[Notebook, ...]) -> bool:
        wrong, fine = self._any_scenes(*books)
        if len(wrong) < WAY_WRONG or len(fine) < WAY_FINE:
            return False
        now = self.book.manner(model)
        for way in WAYS:
            if self.book.has_been_tried(model, WAY, way.text) or way.goes_on > self._models.goes_on:
                continue
            if all(getattr(now, key) == value for key, value in way.change.items()):
                continue
            lesson = Lesson(WAY, way.text, model, change=dict(way.change))
            await self._try(lesson, wrong, fine, model)
            return True
        return False

    async def _a_lesson(self, model: str, books: tuple[Notebook, ...]) -> bool:
        """Against what spoils the most, but every mistake gets its turn."""
        counts, tried = Counter[str](), self.night.against
        for book in books:
            for scene in book.scenes:
                counts.update(scene.slips)
        for kind in sorted(KINDS, key=lambda one: -counts[one.key] * one.weight / (1 + tried[one.key]) ** 2):  # fmt: skip
            wrong, fine = self._scenes(kind.key, *books)
            if len(wrong) < ENOUGH:
                continue
            lesson = await self._next_lesson(kind.key, model, wrong)
            if lesson is not None:
                tried[kind.key] += 1
                await self._try(lesson, wrong, fine, model)
                return True
        return False

    async def _next_lesson(self, kind: str, model: str, wrong: list[Scene]) -> Lesson | None:
        """One of those that came with the game, said last or among the instructions, and when they've all been tried,
        one of its own."""
        for last in (True, False):
            for text in KIND[kind].lessons:
                if not self.book.has_been_tried(model, kind, text, last=last):
                    return Lesson(kind, text, model, last=last)
        if self.night.ideas[kind] >= OWN_IDEAS:
            return None
        before = self.book.tried(model, kind)
        shown = "\n".join(f"- {' '.join(scene.draft.split())[:260]}" for scene in wrong[:3])
        vain = "\n".join(f"- {one}" for one in before[-5:])
        for _ in range(3):
            await self._after_you()
            try:
                said = await self._models.chat_text(
                    "You write instructions for the AI that tells the story in a tabletop game. Answer with ONE instruction of at "
                    "most 25 words, to it, in plain English. No names, no explanation.",
                    f"In these scenes {KIND[kind].told}:\n{shown}\n\nThese instructions didn't help, so think of something else entirely:\n{vain}\n\n"
                    "The one instruction that would have prevented it:",
                    temperature=1.0, num_predict=60,
                )  # fmt: skip
            except AppError:
                return None
            text = tidy(said.splitlines()[0] if said.strip() else "")
            last = self._chance.random() < 0.5
            if text and not says_the_same(text, before):
                self.night.ideas[kind] += 1
                return Lesson(kind, text, model, last=last, own=True)
        return None

    async def _judged(
        self, lesson: Lesson, scenes: list[Scene], model: str, sure: float
    ) -> tuple[bool, str]:
        kind = lesson.kind
        self._seen.setdefault(lesson.text, set()).update(id(scene) for scene in scenes)
        without, with_it = await self._both_ways(scenes, model, also=lesson, kind=kind)
        of = min(without.scenes, with_it.scenes)
        if lesson.change:
            lesson.count(without, with_it)
            return better_way(without, with_it, sure)
        self.night.told["of"] += of
        self.night.told["without"] += without.wrong[kind]
        self.night.told["with"] += with_it.wrong[kind]
        lesson.before, lesson.after = (
            lesson.before + without.wrong[kind],
            lesson.after + with_it.wrong[kind],
        )
        lesson.of += of
        return better(kind, without, with_it, WEIGHTS, sure)

    async def _try(self, lesson: Lesson, wrong: list[Scene], fine: list[Scene], model: str) -> None:
        self._say(f"Trying {'another way' if lesson.change else 'a lesson'}: “{lesson.text}”")
        helps, why = await self._judged(lesson, [*wrong, *fine], model, SURE)
        if helps:
            self.book.keep(lesson)
            self.night.hopeful.append(f"{lesson.text} ({why})")
            self._say("It helped. That can be luck, so it's tried again on other scenes")
        else:
            self.book.didnt_help(model, lesson.kind, lesson.text, last=lesson.last)
            self.night.tried.append(f"{lesson.text} ({why})")

    async def _prove(
        self, lesson: Lesson, wrong: list[Scene], fine: list[Scene], model: str
    ) -> bool:
        """It has helped once. Only what helps again, on scenes that it hasn't been tried on, is used."""
        self._say(f"Trying it again, on other scenes: “{lesson.text}”")
        helps, why = await self._judged(lesson, [*wrong, *fine], model, SURE_TWICE)
        if helps:
            lesson.proved = True
            self.book.keep(lesson)
            self.night.learned.append(f"{lesson.text} ({why}, the second time)")
            self._say("Learned it")
        elif lesson.change and LUCK in why and lesson.text not in self._undecided:
            # There are only a few ways of telling, and what's still open isn't refuted: once more, on other scenes.
            self._undecided.add(lesson.text)
            self._say("That's still open")
        else:
            self.book.drop(lesson.text, model)
            self.night.tried.append(f"{lesson.text} (it helped once, and the second time {why})")
        return helps

    async def _both_ways(
        self,
        scenes: list[Scene],
        model: str,
        *,
        also: Lesson | None = None,
        drop: str = "",
        kind: str = "",
    ) -> tuple[Tally, Tally]:
        """The same scenes, told twice in each way. Stops halfway when there's nothing in it."""
        without, with_it = Tally(), Tally()
        for turn in range(2):
            for scene in scenes:
                ways = [(without, self.book.taught(scene.system, scene.prompt, model, without=drop)),
                        (with_it, self.book.taught(scene.system, scene.prompt, model, also=also))]  # fmt: skip
                self._chance.shuffle(ways)
                told = []
                for tally, (system, prompt, manner) in ways:
                    await self._after_you()
                    at = monotonic()
                    draft = await self._tell(system, prompt, scene, manner)
                    told.append((tally, draft, monotonic() - at))
                if all(draft for _, draft, _ in told):  # one way without the other says nothing
                    for tally, draft, took in told:
                        left = len(
                            leave_to_player(without_stock_endings(draft), scene.action).split()
                        )
                        tally.add(draft, slips_in(draft, scene), left=left, seconds=took, weights=WEIGHTS)  # fmt: skip
            worse = (
                sum(with_it.spoilt) >= sum(without.spoilt)
                if kind == WAY
                else with_it.wrong[kind] >= without.wrong[kind]
            )
            if turn == 0 and kind and worse:
                break
        return without, with_it

    async def _tell(
        self,
        system: str,
        prompt: str,
        scene: Scene,
        manner: Manner,
        taken: list[str] | None = None,
        so_far: str = "",
        models: ModelService | None = None,
    ) -> str:
        """As the game does it, up to where it would stop."""
        parts = [so_far]
        try:
            async for part in bounded_narration(
                models or self._models, system, prompt, narration_style=scene.style, action=scene.action, manner=manner, taken=taken, so_far=so_far, named=scene.context.named,
            ):  # fmt: skip
                parts.append(part)
        except AppError:
            return ""
        return trim_dm_text("".join(parts))

    async def _for_reading(self, notebook: Notebook) -> None:
        """One scene in both ways, for the player to read. Whether a scene is good is more than what can be counted."""
        model = self._models.chat_model
        ways = [one for one in self.book.for_model(model) if one.change]
        scenes = [one for one in notebook.scenes if id(one) not in self._read]
        if not ways or not scenes or len(self.pairs.waiting(model)) >= TO_READ:
            return
        way = self._chance.choice(ways)
        self._say("Writing a scene in two ways, for you to compare")
        for scene in self._chance.sample(scenes, min(6, len(scenes))):
            self._read.add(id(scene))
            await self._after_you()
            system, prompt, manner = self.book.taught(scene.system, scene.prompt, model, without=way.text)  # fmt: skip
            plain = await self._tell(system, prompt, scene, manner)
            if not plain:
                continue
            system, prompt, manner = self.book.taught(scene.system, scene.prompt, model)
            start, taken = "", list[str]()
            if way.change.get("watch"):
                # Both begin with the same draft, and part where the check takes something back: two scenes that are
                # written afresh differ mostly by chance, and a choice between them would say nothing.
                start, bad = up_to_the_first_slip(plain, scene.action)
                if not bad:
                    continue
                taken.append(bad)
            await self._after_you()
            changed = await self._tell(system, prompt, scene, manner, taken, start)
            before = len(self.pairs.all)
            self.pairs.add(way.text, model, scene.action, _as_shown(plain, scene), _as_shown(changed, scene), taken)  # fmt: skip
            if len(self.pairs.all) > before:  # not where the game mends it to the same scene anyway
                return

    async def _look_again(self, notebook: Notebook) -> None:
        """Is the oldest lesson still worth its place?"""
        model = self._models.chat_model
        mine = self.book.for_model(model)
        if not mine:
            return
        lesson = mine[-1]
        scenes = list(notebook.scenes)
        if len(scenes) < 12 or (lesson.kind not in KIND and not lesson.change):
            return
        self._say(f"Looking again at: “{lesson.text}”")
        without, with_it = await self._both_ways(
            self._chance.sample(scenes, 12), model, drop=lesson.text
        )
        now, then = with_it.wrong[lesson.kind], without.wrong[lesson.kind]
        worse = sum(with_it.spoilt) > sum(without.spoilt)
        if now > then or (now == then and worse):  # for a way of telling, both are none
            self.book.drop(lesson.text, model)
            self.night.unlearned.append(lesson.text)
        else:
            self.book.keep(lesson)  # to the front: the next time it's another one's turn

    # --- For the screen and the report ------------------------------------------------------------------

    def view(self) -> dict[str, Any]:
        night = self.night
        model = self._models.chat_model
        played = self.book.played.get(model, {})
        return {
            "running": self.running, "doing": night.doing, "began": night.began, "ended": night.ended, "minutes": night.minutes,
            "left": max(0, round((night.until - monotonic()) / 60)) if self.running else 0,
            "evenings": night.evenings, "turns": night.turns, "scenes": night.scenes, "jobs": len(night.jobs), "jobs_taken": night.jobs_taken,
            "wrong": _named(night.wrong), "learned": night.learned, "tried": night.tried, "hopeful": night.hopeful, "unlearned": night.unlearned,
            "findings": [{"what": one.what, "where": one.where, "times": one.times} for one in night.findings],
            "log": night.log[-12:], "pairs": self.pairs.waiting(model), "judged": self.pairs.verdict(model), "stories": self.evenings.shelf(), "auditions": self.auditions.told(), "audition": night.audition, "last": self._last if not night.began else None,
            "lessons": [
                {**one, "name": KIND[one["kind"]].name if one["kind"] in KIND else NAME}
                for one in self.book.told()["lessons"] if one["model"] == model
            ],
            "yours": {"scenes": played.get("scenes", 0), "wrong": _named(Counter({k: v for k, v in played.items() if k != "scenes"}))},
        }  # fmt: skip

    def judge(self, number: int, choice: Choice) -> dict[str, Any] | None:
        """Which of two scenes the player likes better, and then which was which."""
        revealed = self.pairs.judge(number, choice)
        return revealed and {**self.view(), "revealed": revealed}

    def report(self) -> str:
        """Everything in one text, for whoever builds the game. There's nothing of the player's own in it."""
        night, model = self.night, self._models.chat_model
        lines = [
            f"# Tavernlight {desktop.app_version()}: rehearsal of {night.began or 'never'}", "",
            f"- Storyteller: {model}",
            f"- How it tells: {', '.join(named(self.book.manner(model))) or 'as it always has'}",
            f"- {night.evenings} evenings, {night.turns} turns, {night.scenes} scenes, {round(night.seconds / max(1, night.turns), 1)} seconds a turn",
            f"- Jobs: {night.jobs_taken} taken, {len(night.jobs)} done and paid for{_in_moves(night.jobs)}"
            + (f", {len(night.jobs_failed)} lost ({', '.join(night.jobs_failed)})" if night.jobs_failed else ""),
            f"- It ended: {night.ended or 'it is still going on'}", "", "## What went wrong in the scenes, before the game mended it", "",
            *([f"- {name}: {times} of {night.scenes}" for name, times in _named(night.wrong)] or ["- Nothing"]), "", "## Learned", "",
            *([f"- {one}" for one in night.learned] or ["- Nothing new"]), "", "## Helped once, which can be luck", "",
            *([f"- {one}" for one in night.hopeful] or ["- Nothing"]), "", "## All the trials together", "",
            f"- Lessons in words: without one {night.told['without']} of {night.told['of']} scenes went wrong, and with one {night.told['with']}.", "", "## Tried, and it didn't help", "",
            *([f"- {one}" for one in night.tried] or ["- Nothing"]), "", "## Forgotten again", "", *([f"- {one}" for one in night.unlearned] or ["- Nothing"]),
            "", "## For whoever builds the game", "",
        ]  # fmt: skip
        for one in night.findings:
            lines += [
                f"### {one.what} ({one.times}×)",
                f"{one.where}",
                "",
                "```",
                one.told.replace("```", "'''"),
                "```",
                "",
            ]
        if not night.findings:
            lines += ["Nothing was found that a lesson can't mend."]
        lines += ["", "## Examples of each mistake, as it was first written", ""]
        for key, shown in night.examples.items():
            lines += [f"### {KIND[key].name}", "", *(f"{one}\n" for one in shown)]
        pairs = [one for one in reversed(self.pairs.all) if one.model == model][:6]
        if pairs:
            lines += ["## The same scene, told both ways", ""]
        for pair in pairs:
            lines += [
                f"> {pair.action}", "", f"Without: {' '.join(pair.plain.split())}", "", f"With ({pair.way}): {' '.join(pair.changed.split())}", "",
                *([f"Taken back: {' / '.join(pair.taken)}", ""] if pair.taken else []),
                *([f"The player's choice: {pair.said}", ""] if pair.said else []),
            ]  # fmt: skip
        lines += [
            "",
            "## Lessons in use",
            "",
            *[f"- {one.text} ({one.in_numbers()})" for one in self.book.for_model(model)],
        ]
        return "\n".join(lines) + "\n"

    def _write_last(self) -> None:
        with suppress(OSError):
            self.home.mkdir(parents=True, exist_ok=True)
            (self.home / "report.md").write_text(self.report(), encoding="utf-8")
            night = self.night
            self._last = {
                "began": night.began, "ended": night.ended, "evenings": night.evenings, "turns": night.turns,
                "learned": night.learned, "findings": len(night.findings),
            }  # fmt: skip
            (self.home / "last.json").write_text(
                json.dumps(self._last, ensure_ascii=False), encoding="utf-8"
            )

    def _read_last(self) -> dict[str, Any] | None:
        try:
            return json.loads((self.home / "last.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def last_report(self) -> str:
        if self.night.began:
            return self.report()
        try:
            return (self.home / "report.md").read_text(encoding="utf-8")
        except OSError:
            return ""


def _in_moves(jobs: list[tuple[str, int]]) -> str:
    return f" ({', '.join(f'{title} in {moves} moves' for title, moves in jobs)})" if jobs else ""


def _with_the_letter(fresh: list[dict[str, Any]], detail: dict[str, Any]) -> None:
    """Whoever reads the evening wants to see what was in it."""
    came = (detail.get("post") or {}).get("letters") or []
    for turn in fresh:
        if came and str(turn["content"]).startswith("A letter has come for you"):
            asked = f"You had written: {came[0]['mine']}\n" if came[0].get("mine") else ""
            turn["content"] = f"{turn['content']}\n{asked}It says: {came[0]['text']}"


def _what_broke(text: str) -> str:
    """The error itself, which comes last, after everything that still went well."""
    at = text.rfind("event: error")
    return text[at : at + 900] if at >= 0 else text[:900]


def _as_shown(draft: str, scene: Scene) -> str:
    """What the player would have got to read."""
    return leave_to_player(without_stock_endings(draft), scene.action).strip()


def _named(wrong: Counter[str]) -> list[tuple[str, int]]:
    return [(KIND[key].name, times) for key, times in wrong.most_common() if key in KIND and times]


async def _keep_awake() -> None:
    """Windows sends a PC to sleep that nobody touches. Not in the middle of a rehearsal."""
    while sys.platform == "win32":
        with suppress(Exception):
            import ctypes

            ctypes.windll.kernel32.SetThreadExecutionState(
                0x00000001
            )  # the system's wanted, the screen isn't
        await asyncio.sleep(30)
