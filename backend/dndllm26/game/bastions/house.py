"""Running a bastion: founding it, giving orders, and what a week brings.

The state is one dictionary, written whole into a "bastion" event each time it changes, so taking
a move back takes the bastion back with it. Orders are given at home and take days; every seventh
day the week is reckoned, and a week without a single order is one of keeping house, in which
something may happen (the 2024 bastion events).
"""

from __future__ import annotations

import json
import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, GameEvent, Turn, WorldState
from dndllm26.game.bastions.rooms import (
    BY_KEY,
    FOUNDED_AT,
    KINDS,
    PLAIN_ROOMS,
    ROOMS,
    SIZES,
    WALLS,
    WEEK,
    Choice,
    choices_for,
    fits,
    markup,
    slots_at,
    theater_die,
)
from dndllm26.game.dice import RandomSource, roll_formula

EVENT = "bastion"
NEWS = "bastion_news"
DRILLED, STEELED, THEATER_DIE = "drilled", "steeled", "theater_die"
MUSE, REFRESHED = "bastion_muse", "bastion_refreshed"
KEPT = (DRILLED, STEELED, THEATER_DIE)  # what a night's sleep doesn't take away
LOG = 14
State = dict[str, Any]


def read(session: Session, campaign_id: int) -> State | None:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == EVENT)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return json.loads(payload) if payload else None


def _keep(session: Session, campaign_id: int, state: State) -> None:
    from dndllm26.game.campaigns import add_event

    state["log"] = state["log"][-LOG:]
    add_event(session, campaign_id, EVENT, state)
    session.flush()


def _hero(session: Session, campaign_id: int) -> Character | None:
    return session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()


def _today(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def _a(noun: str) -> str:
    return f"{'an' if noun[:1].casefold() in 'aeiou' else 'a'} {noun}"


def _things(items: list[str]) -> str:
    """'a healing potion, 100 rations and holy water'."""
    said = []
    for item in items:
        many = re.match(r"(.+) \((\d+)\)$", item)
        if many:
            name = many[1] if many[1].endswith("s") else f"{many[1]}s"
            said.append(f"{many[2]} {name}")
        elif re.search(
            r"(?:[^us]s|water|fire|armor|mail|antitoxin)$|^\d|"
            r"^(?:winged )?(?:boots|gloves|gauntlets|goggles|eyes|bracers|slippers|pipes|dust)\b",
            item,
        ):
            said.append(item)
        else:
            said.append(_a(item))
    return said[0] if len(said) == 1 else f"{', '.join(said[:-1])} and {said[-1]}"


def _words(text: str) -> set[str]:
    small = {"the", "and", "of", "at", "in", "a", "an", "near", "outside", "inside"}
    return {word for word in re.findall(r"[a-z']+", text.casefold()) if word not in small}


def at_home(session: Session, campaign_id: int, state: State | None = None) -> bool:
    """The hero is at their bastion: the place is called by its name."""
    state = state or read(session, campaign_id)
    world = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    if state is None or world is None:
        return False
    here = _words(world.current_location)
    name = _words(state["name"])
    return bool(name) and (name <= here or (len(name) > 1 and len(name & here) >= 2))


# --- Money and goods ------------------------------------------------------------------------------


def _gold(hero: Character) -> int:
    from dndllm26.game.downtime import _gold

    return _gold(hero)


def _pack(hero: Character, gained: list[str], lost: list[str]) -> None:
    from dndllm26.game.downtime import _change

    _change(hero, gained, lost)


def _pay(session: Session, hero: Character, cost: int, what: str) -> None:
    if cost <= 0:
        return
    if _gold(hero) < cost:
        raise ConflictError(f"{what} takes {cost:,} gp, and {hero.name} has {_gold(hero):,}.")
    _pack(hero, [], [f"{cost} gp"])
    session.add(hero)


def _collect(session: Session, campaign_id: int, state: State, hero: Character) -> str:
    """Take what was waiting at home. Returns the line for the story, or ''."""
    waiting, vault = list(state.get("waiting", [])), int(state.get("vault", 0))
    if not waiting and not vault:
        return ""
    got = [*waiting, *([f"{vault} gp"] if vault else [])]
    _pack(hero, got, [])
    session.add(hero)
    state["waiting"], state["vault"] = [], 0
    return f"Waiting for you at {state['name']}: {_things(got)}."


# --- Founding and building ------------------------------------------------------------------------


def _ready(session: Session, campaign_id: int) -> Character:
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if active_encounter(session, campaign_id) is not None:
        raise ConflictError("Not in the middle of a fight.")
    hero = _hero(session, campaign_id)
    if hero is None or hero.current_hp <= 0:
        raise ConflictError("Your hero needs to be on their feet for that.")
    return hero


def _new_room(key: str) -> State:
    return {"key": key, "order": None, "shut": 0}


def _choose_rooms(hero: Character, wanted: list[str], count: int, have: set[str]) -> list[str]:
    if len(set(wanted)) != len(wanted) or have & set(wanted):
        raise ValidationError("Each special room can be built once.")
    if len(wanted) > count:
        raise ValidationError(f"There is space for {count} more special room{'s'[: count != 1]}.")
    for key in wanted:
        room = BY_KEY.get(key)
        if room is None:
            raise ValidationError("There is no such room.")
        if why := fits(room, hero):
            raise ConflictError(f"{room.name}: {why}")
    return wanted


def found(session: Session, campaign_id: int, name: str, kind: str, rooms: list[str]) -> str:
    """The hero's own place, where they stand. By the 2024 rules it comes with level 5."""
    hero = _ready(session, campaign_id)
    if hero.level < FOUNDED_AT:
        raise ConflictError(f"A bastion of your own comes at level {FOUNDED_AT}.")
    if read(session, campaign_id) is not None:
        raise ConflictError("You already have a bastion.")
    name = " ".join(name.split())[:60].strip(" .")
    if len(_words(name)) < 1 or len(name) < 3:
        raise ValidationError("Give your bastion a name.")
    if kind not in KINDS:
        raise ValidationError("Choose what kind of place it is.")
    chosen = _choose_rooms(hero, rooms, slots_at(hero.level), set())
    world = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
    day = _today(session, campaign_id)
    state: State = {
        "name": name, "kind": kind, "place": world.current_location, "founded": day, "week": day,
        "ordered": False, "special": [_new_room(key) for key in chosen],
        "rooms": ["Bedroom (cramped)", "Kitchen (roomy)"], "works": [], "walls": False,
        "defenders": 0, "armed": False, "goods": 0, "horses": 0, "beasts": 0, "lieutenants": 0,
        "swapped": hero.level, "steady": False, "guarded": False, "until": {}, "ask": None,
        "waiting": [], "vault": 0, "log": [],
    }  # fmt: skip
    line = (
        f"{hero.name} has a place of their own: {name}, {_a(kind.casefold())} at "
        f"{world.current_location}."
    )
    world.current_location = name
    session.add(world)
    state["log"].append(f"Day {day}: founded at {state['place']}.")
    _say(session, campaign_id, line)
    _keep(session, campaign_id, state)
    from dndllm26.game.deeds import award_deeds

    award_deeds(session, campaign_id)
    return line


def _owned(session: Session, campaign_id: int) -> tuple[Character, State]:
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    if state is None:
        raise ConflictError("You don't have a bastion yet.")
    return hero, state


def _home(session: Session, campaign_id: int) -> tuple[Character, State]:
    hero, state = _owned(session, campaign_id)
    if not at_home(session, campaign_id, state):
        raise ConflictError(f"You can only do that at {state['name']}. Go home first.")
    return hero, state


def add_room(session: Session, campaign_id: int, key: str, instead_of: str = "") -> str:
    """A special room in a free place, or, once for every level gained, instead of another."""
    hero, state = _home(session, campaign_id)
    have = {room["key"] for room in state["special"]}
    room = BY_KEY.get(key)
    if instead_of:
        if instead_of not in have:
            raise ValidationError("You don't have that room.")
        if state["swapped"] >= hero.level:
            raise ConflictError("You can change one room each time you gain a level.")
        _choose_rooms(hero, [key], 1, have)
        state["special"] = [
            _new_room(key) if one["key"] == instead_of else one for one in state["special"]
        ]
        state["swapped"] = hero.level
        line = f"The {BY_KEY[instead_of].name} makes way for the {BY_KEY[key].name}."
    else:
        _choose_rooms(hero, [key], slots_at(hero.level) - len(have), have)
        state["special"].append(_new_room(key))
        line = f"{state['name']} has a new {room.name if room else key}."
    _note(state, _today(session, campaign_id), line)
    _keep(session, campaign_id, state)
    return line


def build(session: Session, campaign_id: int, what: str, size: str = "roomy") -> str:
    """An ordinary room or a wall round the place: gold and time."""
    hero, state = _home(session, campaign_id)
    day = _today(session, campaign_id)
    if what == "walls":
        if state["walls"] or any(work["what"] == "walls" for work in state["works"]):
            raise ConflictError("The walls are up, or being built.")
        cost, days = WALLS
        label = "a wall all round"
    else:
        if what not in PLAIN_ROOMS or size not in SIZES:
            raise ValidationError("Choose a room and a size.")
        cost, days = SIZES[size]
        label = f"{what} ({size})"
        if label in state["rooms"]:
            raise ConflictError("You already have that room.")
    if len(state["works"]) >= 3:
        raise ConflictError("The builders have their hands full with three jobs.")
    _pay(session, hero, cost, label[0].upper() + label[1:])
    state["works"].append({"what": what if what == "walls" else label, "due": day + days})
    line = f"The builders start on {label}: {cost:,} gp, done on day {day + days}."
    _note(state, day, line)
    _keep(session, campaign_id, state)
    return line


# --- Orders ---------------------------------------------------------------------------------------


def _options(hero: Character, state: State, key: str) -> tuple[Choice, ...]:
    trained = [str(skill) for skill in json.loads(hero.skills_json or "[]")]
    return choices_for(BY_KEY[key], hero, state, trained)


def give_order(session: Session, campaign_id: int, key: str, choice: str, topic: str = "") -> str:
    hero, state = _home(session, campaign_id)
    room = next((one for one in state["special"] if one["key"] == key), None)
    if room is None:
        raise ValidationError("You don't have that room.")
    name, day = BY_KEY[key].name, _today(session, campaign_id)
    if room["order"]:
        raise ConflictError(f"The {name} is busy until day {room['order']['due']}.")
    if room["shut"] > day:
        raise ConflictError(f"The {name} is shut until day {room['shut']}.")
    picked = next((one for one in _options(hero, state, key) if one.key == choice), None)
    if picked is None:
        raise ValidationError("That isn't something they can do right now.")
    topic = " ".join(topic.split())[:120]
    if picked.ask and len(topic) < 3:
        raise ValidationError(picked.ask)
    _pay(session, hero, picked.cost, picked.label)
    room["order"] = {"choice": choice, "label": picked.label, "due": day + picked.days,
                     "gives": list(picked.gives), "cost": picked.cost, "topic": topic}  # fmt: skip
    state["ordered"] = True
    paid = f" ({picked.cost:,} gp)" if picked.cost and " gp" not in picked.label else ""
    line = f"{name}: {picked.label}{f', about {topic}' if topic else ''}{paid}. Ready on day {day + picked.days}."
    _note(state, day, line)
    _keep(session, campaign_id, state)
    return line


# --- Days pass ------------------------------------------------------------------------------------


def _note(state: State, day: int, line: str) -> None:
    state["log"].append(f"Day {day}: {line}")


def _say(session: Session, campaign_id: int, line: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))


def _tell(session: Session, campaign_id: int, line: str) -> None:
    """Something the GM should bring into the next scene."""
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, NEWS, {"line": line})


def days_pass(
    session: Session, campaign_id: int, day: int, dice: RandomSource | None = None
) -> list[str]:
    """A new day has come: finish what is due and reckon the week. Returns the news."""
    state = read(session, campaign_id)
    hero = _hero(session, campaign_id)
    if hero is not None:
        _fade(session, hero, day)
    if state is None or hero is None:
        return []
    week = _Week(session, campaign_id, state, hero, day, dice)
    news = week.run()
    if news or week.changed:
        if at_home(session, campaign_id, state) and (line := _collect(
            session, campaign_id, state, hero
        )):  # fmt: skip
            news.append(line)
        for line in news:
            _note(state, day, line)
        _keep(session, campaign_id, state)
    if news:
        _say(session, campaign_id, f"News from {state['name']}: {' '.join(news)}")
    return news


def _fade(session: Session, hero: Character, day: int) -> None:
    """A trainer's drill and a steadied mind last seven days."""
    sheet = json.loads(hero.resources_json or "{}")
    over = [key for key in (DRILLED, STEELED) if key in sheet and sheet[key]["until"] < day]
    if over:
        for key in over:
            del sheet[key]
        hero.resources_json = json.dumps(sheet)
        session.add(hero)


def came_home(session: Session, campaign_id: int) -> str:
    """The hero walks in: hand over what was waiting."""
    state, hero = read(session, campaign_id), _hero(session, campaign_id)
    if state is None or hero is None or not at_home(session, campaign_id, state):
        return ""
    line = _collect(session, campaign_id, state, hero)
    if line:
        _say(session, campaign_id, line)
        _keep(session, campaign_id, state)
    return line


class _Week:
    """What the days since the last reckoning brought."""

    def __init__(self, session: Session, campaign_id: int, state: State, hero: Character,
                 day: int, dice: RandomSource | None) -> None:  # fmt: skip
        self.session, self.campaign_id, self.state = session, campaign_id, state
        self.hero, self.day, self.dice = hero, day, dice
        self.changed = False

    def d(self, formula: str) -> int:
        return roll_formula(formula, random_source=self.dice).total

    def one_of(self, options: list[Any]) -> Any:
        return options[self.d(f"1d{len(options)}") - 1] if len(options) > 1 else options[0]

    def sheet(self, **more: Any) -> None:
        held = json.loads(self.hero.resources_json or "{}")
        held.update(more)
        self.hero.resources_json = json.dumps(held)
        self.session.add(self.hero)

    def run(self) -> list[str]:
        state, news = self.state, []
        for work in [one for one in state["works"] if one["due"] <= self.day]:
            state["works"].remove(work)
            if work["what"] == "walls":
                state["walls"] = True
                news.append("The wall is finished; attackers will have a harder time of it.")
            else:
                state["rooms"].append(work["what"])
                news.append(f"The builders have finished: {work['what']}.")
        for room in state["special"]:
            order = room["order"]
            if order and order["due"] <= self.day:
                room["order"] = None
                news.append(self.finish(room["key"], order))
        while self.day - state["week"] >= WEEK:
            state["week"] += WEEK
            self.changed = True
            busy = state["ordered"] or any(one["order"] for one in state["special"])
            state["ordered"] = False
            if state["ask"]:
                news.append(self.unanswered())
            if not busy:
                news.append(self.event())
        return [line for line in news if line]

    # Orders ---------------------------------------------------------------------------------------

    def bring(self, items: list[str], gold: int = 0) -> None:
        self.state["waiting"] = [*self.state["waiting"], *items]
        self.state["vault"] += gold

    def finish(self, key: str, order: State) -> str:
        """What a finished order brings, and the line about it."""
        name = BY_KEY[key].name
        if order["gives"]:
            self.bring(list(order["gives"]))
            return f"The {name} has made {_things(order['gives'])}."
        done = getattr(self, f"_{key}", None)
        return done(order) if done else f"The {name} has finished: {order['label']}."

    def _armory(self, _order: State) -> str:
        self.state["armed"] = True
        return "The armory is stocked."

    def _barrack(self, _order: State) -> str:
        from dndllm26.game.bastions.rooms import MOST_DEFENDERS

        before = self.state["defenders"]
        self.state["defenders"] = min(MOST_DEFENDERS, before + 4)
        return f"{self.state['defenders'] - before} defenders have signed on ({self.state['defenders']} now)."

    def _garden(self, _order: State) -> str:
        self.bring([], 50)
        return "The flowers and perfume sold for 50 gp."

    def _looked_up(self, where: str, topic: str, how: str) -> str:
        _tell(self.session, self.campaign_id, f"{where} has found out about {topic}. {how}")
        return f"{where} has found out about {topic}. The GM will tell you what."

    def _library(self, order: State) -> str:
        return self._looked_up("The library", order["topic"], "Let the hero learn up to three true, "
                               "useful facts about it that they didn't know, as a letter or a "
                               "conversation.")  # fmt: skip

    def _archive(self, order: State) -> str:
        return self._looked_up("The archive", order["topic"], "Tell the hero the true legend behind "
                               "it: who or what it is, where it was last known to be, and its "
                               "secret.")  # fmt: skip

    def _trophy_room(self, order: State) -> str:
        if order["choice"] == "topic":
            return self._looked_up("The trophy room", order["topic"], "Let the hero learn up to three "
                                   "true facts about it, weaknesses included.")  # fmt: skip
        if self.d("1d6") % 2:
            return "The search among the trophies turned up nothing with any magic in it."
        from dndllm26.game.hoard import treasure_pool

        found_ = self.one_of(treasure_pool("common") or ["potion of climbing"])
        self.bring([found_])
        return f"Among the trophies was {_a(found_)}."

    def _pub(self, _order: State) -> str:
        _tell(self.session, self.campaign_id, "The hero's people at the pub have listened for a week: "
              "let the hero hear three true things going on within ten miles, one of them "
              "dangerous.")  # fmt: skip
        return "Your people at the pub have heard things. The GM will tell you what."

    def _storehouse(self, order: State) -> str:
        if order["choice"] == "sell":
            made = round(self.state["goods"] * markup(self.hero.level))
            self.state["goods"] = 0
            self.bring([], made)
            return f"The goods sold for {made:,} gp."
        self.state["goods"] = order["cost"]
        return f"Goods for {order['cost']:,} gp are in the storehouse, ready to sell."

    def _stable(self, order: State) -> str:
        if order["choice"] == "sell":
            made = round(self.state["horses"] * 75 * markup(self.hero.level))
            count, self.state["horses"] = self.state["horses"], 0
            self.bring([], made)
            return f"{count} horses sold for {made:,} gp."
        self.state["horses"] = 3
        return "Three riding horses stand in the stable, ready to sell."

    def _gaming_hall(self, _order: State) -> str:
        roll = self.d("1d100")
        formula = "1d6" if roll <= 50 else "2d6" if roll <= 85 else "4d6" if roll <= 95 else "10d6"
        won = self.d(formula) * 10
        self.bring([], won)
        return f"The tables brought in {won:,} gp."

    def _teleportation_circle(self, _order: State) -> str:
        if self.d("1d6") % 2:
            return "No spellcaster answered the invitation this time."
        most = 8 if self.hero.level >= 17 else 4
        _tell(self.session, self.campaign_id, "A friendly spellcaster has come through the hero's "
              f"teleportation circle. They stay up to two weeks and will cast one wizard spell of up "
              f"to level {most} for the hero, free of charge.")  # fmt: skip
        return f"A spellcaster has come through the circle and will cast one spell (up to level {most}) for you."

    def _theater(self, _order: State) -> str:
        from dndllm26.game.skills import skill_bonus

        total = self.d("1d20") + skill_bonus(self.hero, "Performance")
        if total < 15:
            return f"The show closed after one night (Performance {total}, 15 needed)."
        die = theater_die(self.hero.level)
        self.sheet(**{THEATER_DIE: die})
        return f"The show is the talk of the town (Performance {total}). You carry a theater die, {die[1:]}."

    def _training_area(self, order: State) -> str:
        skill = order["choice"].removeprefix("skill:")
        self.sheet(**{DRILLED: {"skill": skill, "until": self.day + WEEK}})
        return f"A week of drill: you are proficient in {skill} until day {self.day + WEEK}."

    def _meditation_chamber(self, _order: State) -> str:
        abilities = ["strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"]
        first = self.one_of(abilities)
        second = self.one_of([one for one in abilities if one != first])
        self.state["steady"] = True
        self.sheet(**{STEELED: {"abilities": [first, second], "until": self.day + WEEK}})
        return (f"The stillness holds: advantage on {first.title()} and {second.title()} saves until "
                f"day {self.day + WEEK}.")  # fmt: skip

    def _menagerie(self, order: State) -> str:
        self.state["beasts"] += 1
        return f"{_a(order['choice'].removeprefix('beast:')).capitalize()} has moved into the menagerie."

    def _observatory(self, _order: State) -> str:
        if self.d("1d6") % 2:
            return "Seven clear nights, and nothing looked back."
        self.bring(["potion of heroism"])
        return "On the seventh night something looked back, and left a flask of its favor: a potion of heroism."

    def _demiplane(self, _order: State) -> str:
        self.state["until"]["demiplane"] = self.day + WEEK
        return (
            f"The demiplane is awake: rest at home until day {self.day + WEEK} for its protection."
        )

    def _guildhall(self, _order: State) -> str:
        self.bring([], 500)
        return "The guild brings its 500 gp."

    def _sanctum(self, _order: State) -> str:
        self.state["until"]["sanctum"] = self.day + WEEK
        return (
            f"The rites are done: every long rest until day {self.day + WEEK} leaves you stronger."
        )

    def _war_room(self, _order: State) -> str:
        self.state["lieutenants"] += 1
        return f"A lieutenant has sworn to you ({self.state['lieutenants']} now)."

    # Events ---------------------------------------------------------------------------------------

    def event(self, *, again: bool = False) -> str:
        """A week of keeping house: roll for what happens."""
        roll = self.d("1d100")
        if self.state["steady"]:  # the meditation chamber: the better of two weeks
            self.state["steady"] = False
            roll = max((roll, self.d("1d100")), key=_welcome)
        if roll <= 50:
            return "" if again else self.one_of(QUIET)
        if roll <= 55:
            return self.attack()
        if roll <= 58:
            return self.wanted()
        if roll <= 63:
            if again:
                return ""
            self.state["ask"] = {
                "key": "chance", "text": "The town wants to hold its great feast at your bastion. It "
                "would cost you 500 gp, and there's no telling who will come.",
                "options": [["yes", "Host it (500 gp)"], ["no", "Decline"]]}  # fmt: skip
            return "The town asks whether you will host its great feast."
        if roll <= 72:
            fee = self.d("1d6") * 100
            self.bring([], fee)
            room = self.one_of(
                [BY_KEY[one["key"]].name for one in self.state["special"]] or ["house"]
            )
            return f"Friendly visitors asked to use the {room} and paid {fee} gp for it."
        if roll <= 76:
            return self.guest()
        if roll <= 79:
            return self.shut(
                "The people who run the {room} have gone; it takes a week to find others."
            )
        if roll <= 83:
            from dndllm26.game.hoard import treasure_pool

            potions = [n for n in treasure_pool("uncommon") if "potion" in n] or ["healing potion"]
            found_ = self.one_of(potions)
            self.bring([found_])
            return f"Somebody found {_a(found_)} behind a loose stone."
        if roll <= 91:
            count, gift = self.d("2d4"), self.d("1d6") * 100
            self.bring([], gift)
            return (f"{count} refugees knocked and were given beds. They insist on paying what they "
                    f"have: {gift} gp.")  # fmt: skip
        if roll <= 98:
            if not self.state["defenders"]:
                return "A neighbor begged for help against raiders, but you have nobody to send."
            self.state["ask"] = {
                "key": "aid", "text": "A neighbor begs for help against raiders. Your defenders could go.",
                "options": [["all", f"Send all {self.state['defenders']}"],
                            ["half", "Send half"], ["no", "Send nobody"]]}  # fmt: skip
            return "A neighbor asks for your defenders' help against raiders."
        return self.treasure()

    def attack(self) -> str:
        state = self.state
        if state["guarded"]:
            state["guarded"] = False
            return "Raiders came, met the creature that lives with you, and ran."
        count = max(0, 6 - (2 if state["walls"] else 0) - state["lieutenants"])
        sides = 8 if state["armed"] else 6
        fallen = sum(self.d(f"1d{sides}") == 1 for _ in range(count))
        state["armed"] = False
        strength = state["defenders"] + state["beasts"]
        if not strength:
            return self.shut("Raiders broke in, and nobody was there to stop them. The {room} is wrecked "
                             "and shut for a week.")  # fmt: skip
        lost = min(fallen, strength)
        men = min(lost, state["defenders"])
        state["defenders"] -= men
        state["beasts"] -= lost - men
        if not lost:
            return "Raiders attacked. Your defenders threw them back without a loss."
        rest = f"{state['defenders']} left" if state["defenders"] else "none left"
        return f"Raiders attacked and were thrown back; {lost} of your defenders fell ({rest})."

    def shut(self, line: str) -> str:
        open_rooms = [one for one in self.state["special"] if one["shut"] <= self.day]
        if not open_rooms:
            return "A quiet week."
        room = self.one_of(open_rooms)
        room["shut"], room["order"] = self.day + WEEK, None
        return line.format(room=BY_KEY[room["key"]].name)

    def wanted(self) -> str:
        fee = self.d("1d6") * 100
        self.state["ask"] = {
            "key": "wanted", "fee": fee, "text": "One of your people is wanted for an old crime, and "
            f"bounty hunters are at the door. {fee} gp would send them away.",
            "options": [["pay", f"Pay {fee} gp"], ["no", "Hand them over"]]}  # fmt: skip
        return "Bounty hunters have come for one of your people."

    def guest(self) -> str:
        kind = self.d("1d4")
        if kind == 1:
            _tell(self.session, self.campaign_id, "A person of great renown has stayed at the hero's "
                  "bastion and left a letter of recommendation, good for one favor or an open "
                  "door.")  # fmt: skip
            return (
                "A person of great renown stayed the week and left you a letter of recommendation."
            )
        if kind == 2:
            gift = self.d("1d6") * 100
            self.bring([], gift)
            return f"A stranger in fear of their life hid with you for a week, and left {gift} gp."
        if kind == 3:
            self.state["defenders"] += 1
            return f"A mercenary likes it here and stays on as a defender ({self.state['defenders']} now)."
        self.state["guarded"] = True
        return "A friendly monster has moved in. The next raiders will be sorry."

    def treasure(self) -> str:
        roll = self.d("1d100")
        if roll <= 75:
            worth = 25 if roll <= 40 else 250 if roll <= 63 else 750 if roll <= 73 else 2500
            what = self.one_of(["a silver ewer", "a painted fan", "a gold ring", "a carved mask",
                                "a jeweled brooch", "an old tapestry"])  # fmt: skip
            self.bring([], worth)
            return f"Behind a bricked-up door was {what}; a dealer paid {worth:,} gp."
        from dndllm26.game.hoard import treasure_pool

        rarity = "common" if roll <= 90 else "uncommon" if roll <= 98 else "rare"
        found_ = self.one_of(treasure_pool(rarity) or ["healing potion"])
        self.bring([found_])
        return f"Behind a bricked-up door was {_a(found_)}."

    # Answers --------------------------------------------------------------------------------------

    def answer(self, choice: str) -> str:
        ask, self.state["ask"] = self.state["ask"], None
        if ask["key"] == "chance":
            if choice != "yes":
                return "The feast is held somewhere else."
            _pay(self.session, self.hero, 500, "The feast")
            came = self.event(again=True)
            return (
                f"The feast is a great night, and your name is on everyone's lips. {came}".strip()
            )
        if ask["key"] == "wanted":
            if choice == "pay":
                _pay(self.session, self.hero, ask["fee"], "Sending the bounty hunters away")
                return "The bounty hunters take the gold and forget what they came for."
            return self.shut("They go with the bounty hunters. The {room} is shut for a week until "
                             "somebody takes their place.")  # fmt: skip
        if choice == "no" or not self.state["defenders"]:
            return "You send nobody. The neighbor will remember it."
        sent = self.state["defenders"] if choice == "all" else max(1, self.state["defenders"] // 2)
        total, reward = self.d(f"{sent}d6"), self.d("1d6") * 100
        if total >= 10:
            self.bring([], reward)
            return f"Your defenders drove the raiders off ({total}, 10 needed) and brought back {reward} gp."
        self.state["defenders"] -= 1
        self.bring([], reward // 2)
        return (f"The raiders were too many ({total}, 10 needed). One defender didn't come back; the "
                f"neighbor sends {reward // 2} gp.")  # fmt: skip

    def unanswered(self) -> str:
        return self.answer("no")


QUIET = [
    "A quiet week. The roof was mended.",
    "A quiet week. A pie went missing from the kitchen, and nobody saw a thing.",
    "A quiet week, apart from the geese.",
    "A quiet week. Two of your people have announced their wedding.",
    "A quiet week. Somebody's cousin came to look at the place and wants a job.",
    "A quiet week. There is something in the well; so far it only sings.",
    "A quiet week. The accounts balance, which has made everyone suspicious.",
    "A quiet week. They have named a dish after you. It's mostly turnip.",
]


def _welcome(roll: int) -> int:
    """How glad the house is of an event: raids and arrests last, treasure first."""
    order = (
        (50, 3),
        (55, 0),
        (58, 1),
        (63, 4),
        (72, 6),
        (76, 5),
        (79, 1),
        (83, 7),
        (91, 6),
        (98, 4),
    )
    return next((worth for top, worth in order if roll <= top), 9)


def answer(
    session: Session, campaign_id: int, choice: str, dice: RandomSource | None = None
) -> str:
    """What the hero decides about the week's question; a letter home is enough."""
    hero, state = _owned(session, campaign_id)
    ask = state["ask"]
    if not ask:
        raise ConflictError("Nobody is waiting for an answer.")
    if choice not in {key for key, _label in ask["options"]}:
        raise ValidationError("Choose one of the answers.")
    day = _today(session, campaign_id)
    line = _Week(session, campaign_id, state, hero, day, dice).answer(choice)
    if at_home(session, campaign_id, state) and (
        got := _collect(session, campaign_id, state, hero)
    ):
        line = f"{line} {got}"
    _note(state, day, line)
    _say(session, campaign_id, f"{state['name']}: {line}")
    _keep(session, campaign_id, state)
    return line


def week_at_home(session: Session, campaign_id: int) -> list[str]:
    """Seven days at the bastion, sleeping in one's own bed."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import sleep_until_morning
    from dndllm26.game.progression import rest_party

    _hero_, state = _home(session, campaign_id)
    before, known = _today(session, campaign_id), list(state["log"])
    _say(session, campaign_id, f"A week goes by at {state['name']}.")
    add_event(session, campaign_id, "downtime", {"activity": "home", "days": WEEK, "topic": "",
                                                 "success": True})  # fmt: skip
    session.flush()
    rest_party(session, campaign_id, "long", 0, downtime=True)
    while _today(session, campaign_id) < before + WEEK:
        sleep_until_morning(session, campaign_id)
    session.commit()
    after = read(session, campaign_id) or state
    news = [line for line in after["log"] if line not in known]
    return news or [f"Day {before + WEEK}: a week has gone by."]


# --- What it does for the hero --------------------------------------------------------------------


def drilled_skill(hero: Character) -> str:
    return str(json.loads(hero.resources_json or "{}").get(DRILLED, {}).get("skill", ""))


def steeled(hero: Character, ability: str) -> bool:
    held = json.loads(hero.resources_json or "{}").get(STEELED, {})
    return ability.casefold() in held.get("abilities", [])


def theater_lift(hero: Character, total: int, dc: int | None) -> tuple[int, str]:
    """The theater die, rolled when it could turn a miss into a hit. Returns (extra, die)."""
    sheet = json.loads(hero.resources_json or "{}")
    die = sheet.get(THEATER_DIE)
    if not die or dc is None or total >= dc or total + int(str(die).split("d")[1]) < dc:
        return 0, ""
    del sheet[THEATER_DIE]
    hero.resources_json = json.dumps(sheet)
    return roll_formula(str(die)).total, f"Theater die, {str(die)[1:]}"


def rested(session: Session, campaign_id: int, kind: str) -> list[str]:
    """What sleeping or sitting down at home adds to a rest."""
    state, hero = read(session, campaign_id), _hero(session, campaign_id)
    if state is None or hero is None or hero.current_hp <= 0:
        return []
    home, day = at_home(session, campaign_id, state), _today(session, campaign_id)
    rooms = {one["key"] for one in state["special"] if one["shut"] <= day}
    sheet = json.loads(hero.resources_json or "{}")
    said: list[str] = []
    if kind == "long":
        shield = 0
        if home and state["until"].get("demiplane", 0) >= day:
            shield = 5 * hero.level
        if state["until"].get("sanctum", 0) >= day:
            shield = max(shield, hero.level)
        if shield > int(sheet.get("temp_hp", 0)):
            sheet["temp_hp"] = shield
            said.append(f"{hero.name} wakes with {shield} temporary hit points.")
    elif home:
        if "workshop" in rooms and not sheet.get("inspiration") and not sheet.get(MUSE):
            sheet["inspiration"] = sheet[MUSE] = True
            said.append(f"An hour in the workshop leaves {hero.name} with Inspiration.")
        if "sacristy" in rooms and not sheet.get(REFRESHED):
            back = _slot_back(hero, sheet)
            if back:
                sheet[REFRESHED] = True
                said.append(f"The sacristy gives {hero.name} back a level {back} spell slot.")
    if said:
        hero.resources_json = json.dumps(sheet)
        session.add(hero)
    return said


def _slot_back(hero: Character, sheet: State) -> int:
    from dndllm26.game.catalog import magic_of, spell_slots

    full = spell_slots(magic_of(hero), hero.level)
    slots = dict(sheet.get("spell_slots", {}))
    spent = [int(one) for one in full if int(one) <= 5 and int(slots.get(one, 0)) < full[one]]
    if not spent:
        return 0
    best = max(spent)
    slots[str(best)] = int(slots.get(str(best), 0)) + 1
    sheet["spell_slots"] = slots
    return best


# --- What others are told -------------------------------------------------------------------------


def worth(state: State | None) -> int:
    """Gold tied up at home."""
    return 0 if state is None else int(state["vault"]) + int(state["goods"]) + 75 * state["horses"]


def for_the_gm(session: Session, campaign_id: int) -> str:
    """One paragraph for the storyteller: the place, who's there, and news to work in."""
    state = read(session, campaign_id)
    if state is None:
        return ""
    rooms = ", ".join(BY_KEY[one["key"]].name for one in state["special"]) or "no special rooms yet"
    folk = f"{state['defenders']} defenders" if state["defenders"] else "no defenders"
    here = (
        "The hero is there now."
        if at_home(session, campaign_id, state)
        else "The hero is away from it."
    )
    last = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "dm_response")
        .order_by(col(GameEvent.id).desc())
    ).first()
    news = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type == NEWS,
            GameEvent.id > (last or 0),  # type: ignore[operator]
        )
    ).all()
    told = "".join(f" In this scene: {json.loads(one)['line']}" for one in news)
    return (
        f"{state['name']}, {_a(state['kind'].casefold())} at {state['place']}, run by loyal hirelings "
        f"({rooms}; {folk}). {here}{told}"
    )


def summary(session: Session, campaign_id: int) -> dict[str, object] | None:
    """The little the Journal needs: whether there's a bastion, or could be."""
    state, hero = read(session, campaign_id), _hero(session, campaign_id)
    if state is None:
        ready = hero is not None and hero.level >= FOUNDED_AT
        return {"can_found": True} if ready else None
    day = _today(session, campaign_id)
    due = [one["order"]["due"] for one in state["special"] if one["order"]]
    idle = sum(not one["order"] and one["shut"] <= day for one in state["special"])
    return {
        "can_found": False, "name": state["name"], "kind": state["kind"], "place": state["place"],
        "at_home": at_home(session, campaign_id, state), "working": len(due), "idle": idle,
        "next_day": min(due, default=0), "asks": bool(state["ask"]),
        "waiting": len(state["waiting"]) + bool(state["vault"]),
        "free_rooms": max(0, slots_at(hero.level if hero else 0) - len(state["special"])),
    }  # fmt: skip


def view(session: Session, campaign_id: int) -> dict[str, object]:
    """Everything the bastion window shows."""
    hero, state = _hero(session, campaign_id), read(session, campaign_id)
    if hero is None:
        raise ConflictError("There is no hero to own a bastion.")
    day = _today(session, campaign_id)
    have = {one["key"] for one in state["special"]} if state else set()
    catalog = [
        {"key": room.key, "name": room.name, "level": room.level, "order": room.order,
         "what": room.what, "always": room.always, "why_not": fits(room, hero)}
        for room in ROOMS if room.key not in have
    ]  # fmt: skip
    out: dict[str, object] = {
        "day": day, "level": hero.level, "gold": _gold(hero), "slots": slots_at(hero.level),
        "founded_at": FOUNDED_AT, "kinds": list(KINDS), "catalog": catalog, "bastion": None,
        "plain_rooms": list(PLAIN_ROOMS), "walls_cost": list(WALLS),
        "sizes": {size: list(price) for size, price in SIZES.items()},
    }  # fmt: skip
    if state is None:
        return out
    out["bastion"] = {
        "name": state["name"], "kind": state["kind"], "place": state["place"],
        "founded": state["founded"], "at_home": at_home(session, campaign_id, state),
        "week_ends": state["week"] + WEEK, "rooms": state["rooms"], "works": state["works"],
        "walls": state["walls"], "defenders": state["defenders"], "beasts": state["beasts"],
        "lieutenants": state["lieutenants"], "armed": state["armed"], "goods": state["goods"],
        "horses": state["horses"], "waiting": state["waiting"], "vault": state["vault"],
        "ask": state["ask"] and {"text": state["ask"]["text"], "options": state["ask"]["options"]},
        "log": list(reversed(state["log"])), "can_swap": state["swapped"] < hero.level,
        "special": [
            {"key": one["key"], "name": BY_KEY[one["key"]].name, "order": BY_KEY[one["key"]].order,
             "what": BY_KEY[one["key"]].what, "always": BY_KEY[one["key"]].always,
             "shut": one["shut"] if one["shut"] > day else 0,
             "doing": one["order"] and {"label": one["order"]["label"], "due": one["order"]["due"],
                                        "topic": one["order"]["topic"]},
             "choices": [
                 {"key": c.key, "label": c.label, "cost": c.cost, "days": c.days, "ask": c.ask}
                 for c in _options(hero, state, one["key"])
             ] if not one["order"] else []}
            for one in state["special"]
        ],
    }  # fmt: skip
    return out
