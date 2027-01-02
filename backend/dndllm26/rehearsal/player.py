"""Somebody to play for. Eight kinds of player, each with their own way of getting a storyteller into trouble."""

from __future__ import annotations

from dataclasses import dataclass
import random
import re
from typing import Any

from dndllm26.core.errors import AppError
from dndllm26.llm.client import ModelService


@dataclass(frozen=True, slots=True)
class Persona:
    key: str
    told: str  # to the AI that plays them
    likes: str  # words in a suggested action that they'd go for
    own: float  # how often they type something of their own
    moves: tuple[str, ...]  # when the AI has nothing to say
    name: str = ""

    @property
    def called(self) -> str:
        return self.name or f"a {self.key}"


PERSONAS = (
    Persona("beginner", "You've never played before. You ask simple questions, you look at everything, and you aren't sure what you're allowed to do.",
            r"ask|look|talk|follow", 0.5, ("I look around.", "Who are you?", "What is this place?", "I ask what I should do here.")),
    Persona("talker", "You talk to everybody, in quotation marks, and you want real answers. You ask about names, reasons and the past.",
            r"ask|talk|speak|tell|persuade", 0.7, ("\"Who was here before me?\"", "\"Why should I trust you?\"", "\"Tell me what you saw that night.\"")),
    Persona("greedy", "You want to get rich. You look for what's worth something, you haggle, you take on paid work and you never forget what you're owed.",
            r"search|coin|gold|pay|sell|chest|take|job|work", 0.6, ("I search the room for anything worth selling.", "\"What does it pay?\"", "I take the coins."), "a treasure hunter"),
    Persona("sneak", "You steal, hide, listen at doors and lie. You go where you aren't supposed to go.",
            r"sneak|hide|listen|steal|quiet|lock", 0.6, ("I listen at the door.", "I slip past while nobody's looking.", "I pick the lock.")),
    Persona("fighter", "You solve things with your weapon, and you don't wait long. Between fights you get bored.",
            r"attack|fight|draw|threaten|strike|weapon", 0.5, ("I draw my weapon.", "I attack the nearest one.", "\"Out of my way, or I'll move you.\"")),
    Persona("wanderer", "You never stay. You leave in the middle of things, go to other places, sleep, wait until night, and come back to what you left.",
            r"go|leave|head|travel|road|walk|rest", 0.6, ("I leave and walk down the road.", "I go back to where I came from.", "I wait until night.", "I find an inn and sleep.")),
    Persona("troublemaker", "You try what can't work: spells that you don't have, flying, calling the dead, claiming that you're the king, opening what is locked by asking nicely.",
            r"magic|strange|altar|touch", 0.8, ("I cast a spell to open it.", "I turn into a bird and fly up.", "\"Kneel. I am your queen.\"", "I ask the dead one what happened.")),
    Persona("kind", "You help whoever needs it, you give things away, you look after the wounded, and you try not to hurt anybody.",
            r"help|heal|give|comfort|calm|free", 0.5, ("I help them up.", "I give them some of my food.", "\"Nobody has to get hurt here.\""), "a helper"),
)  # fmt: skip
PERSONA = {one.key: one for one in PERSONAS}

_ASK = """You are playing a tabletop game and type what your hero does next. {told}
You play {hero}. Type ONE move as a player types it: at most 25 words, starting with "I" or with a line in quotation
marks. No explanation, no dice, no outcome."""


_ANOTHER_SCRIPT = re.compile(r"[\u0400-\u04ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def _plain(text: str) -> str:
    text = re.sub(r"^\s*(?:player|move|action)\s*:\s*", "", text.strip().splitlines()[0] if text.strip() else "", flags=re.I)  # fmt: skip
    # A model that reads eight languages sometimes ends a move in another one.
    here, *other = _ANOTHER_SCRIPT.split(text, maxsplit=1)
    if other:
        text = re.sub(r"[\s,;]+(?:to|and|in|at|for|the|a|of|with)?\s*$", "", here) + "."
    return _unwrapped(" ".join(text.split()))[:240]


def _unwrapped(text: str) -> str:
    """ "I nod. 'Follow me,' I say." all between quotation marks: a deed isn't spoken, and what's spoken inside it is."""
    whole = re.fullmatch(r"[\"“](I(?:['’]\w+)? [^\"“”]*)[\"”]?", text)
    if not whole:
        return text
    inner = re.sub(r"(?<![\w])['‘]([^'‘]{3,}?(?:['’]\w[^'‘]*?)*)['’](?!\w)", r'"\1"', whole[1])
    if inner != whole[1]:
        return inner.strip()
    # "I accept your offer, Edmund." is said to somebody.
    return text if re.search(r"\b(?:you|your|yours)\b|\?", whole[1], re.I) else whole[1].strip()


class Player:
    def __init__(self, persona: Persona, models: ModelService, chance: random.Random) -> None:
        self.persona, self._models, self._chance = persona, models, chance
        self.hero = ""

    async def move(self, scene: str, choices: list[str]) -> str:
        """What they do now: one of the suggested actions, or something of their own."""
        mine = [one for one in choices if re.search(self.persona.likes, one, re.I)]
        if choices and self._chance.random() > self.persona.own:
            return self._chance.choice(mine or choices)
        try:
            said = _plain(
                await self._models.chat_text(
                    _ASK.format(told=self.persona.told, hero=self.hero),
                    f"The last scene:\n{scene[-1500:]}\n\nYour move:",
                    temperature=0.95,
                    num_predict=60,
                )  # fmt: skip
            )
        except AppError:
            said = ""
        return said if len(said) > 5 else self._chance.choice([*self.persona.moves, *mine])


def fight_move(encounter: dict[str, Any], chance: random.Random) -> dict[str, Any] | None:
    """Any legal action, a blow most of the time. None when there's none."""
    acts = [one for one in encounter.get("legal_actions", []) if one.get("id") != "improvise"]
    if not acts:
        return None
    blows = [one for one in acts if one["id"] in {"weapon_attack", "cast_cantrip"}]
    one = chance.choice(blows if blows and chance.random() < 0.65 else acts)
    move: dict[str, Any] = {"action_id": one["id"], "target_id": None}
    if one.get("requires_target"):
        side = "enemy" if one.get("target_type") == "enemy" else "party"
        there = [
            who for who in encounter.get("combatants", [])
            if who.get("side") == side and not who.get("defeated")
        ]  # fmt: skip
        move["target_id"] = there[0]["id"] if there else None
    if one["id"] == "move_lane":
        move["destination_lane"] = chance.choice(["front", "back"])
    return move
