"""Ask the GM: an out-of-character question at the table ("What would my hero know about the
watch?", "How does hiding work?"). The GM answers from what is established, without moving the
story, the clock or the dice. Nothing goes into the story; the exchange is kept as table talk."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlmodel import Session

from dndllm26.core.errors import ValidationError
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.rule_words import about, for_the_gm
from dndllm26.game.types import CampaignContext

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService

MAX_QUESTION = 400
PATH_LEVEL = 3
ASK_SYSTEM = (
    "You are the game master of a solo tabletop fantasy game, answering the player's question "
    "out of character, across the table. You do not narrate, take actions for the hero or move "
    "the story on. Answer in plain, friendly words, in at most 120 words."
)
RULES = (
    "How this game plays: the GM asks for a d20 check when the outcome is uncertain (d20 + skill "
    "bonus against a DC: 5 trivial, 10 easy, 15 medium, 20 hard). Fights use a front and a back "
    "lane; the back lane is safer, archers shoot best from it, and leaving the front draws a "
    "parting swing unless you Disengage. Each turn the hero gets one action and maybe one bonus "
    "action (marked on its button). Shove knocks a foe prone, Grapple holds it so it can't run, and once a foe falls "
    "the hero can Demand Surrender (Intimidation) of the people still standing. "
    "Short rests are an hour; a long rest is a night's sleep, once a day, and out in the wild it "
    "eats a ration per hero (go hungry and you make a DC 10 Constitution save or gain a level of exhaustion). "
    "A temple casts Raise Dead for 2,500 gp within ten days of a death (Resurrection, 21,000 gp, later): "
    "the raised wake with 1 HP and -4 to d20 rolls, one less a long rest. "
    "Downtime is a few days "
    "spent in a safe place working, brewing potions, carousing or researching. "
    "In town the Market button buys gear at Player's Handbook prices and buys it back for half; "
    "A room at the inn costs 5 sp per traveller and makes that night's long rest safe. Shops shut at night. "
    "Ancestries: halflings reroll a natural 1 on their d20 (Lucky); half-orcs stay up on 1 HP "
    "instead of dropping, once a long rest (Relentless Endurance); tieflings take half damage from "
    "fire and dwarves from poison; dragonborn have a Breath Weapon (1d10 at every foe, a few times a "
    "long rest). On saving throws (the GM asks for one when the hero resists or dodges something) "
    "heroes add their proficiency to the saves their class is trained in; gnomes have advantage "
    "on Intelligence, Wisdom and Charisma saves, dwarves against poison, elves against being "
    "charmed and halflings against fear. "
    "Crafting (Downtime, Make something): half the item's price in material, a day per 10 gp of its worth, "
    "with the right trade; healing potions with a herbalism kit, 25 gp and a day; spell scrolls by casters "
    "with Arcana. A new trade: ten weeks less the Intelligence modifier, 25 gp a week. "
    "Fight actions that can't fail (Dodge, Rage, Bless) need no roll. In a fight, the Try anything line "
    "takes the player's own words: a trick with whatever is at hand, or talking the foes out of it (the "
    "Influence action: DC 15 or more, at disadvantage unless they get a good offer or are losing). "
    "Companions have a Loyalty score (at most the highest Charisma in the party, half that to begin with; at 0 they "
    "leave). By the fire they tell their story in three parts, and then ask the hero to come along to a place: the "
    "Journal has it. A weapon with a mind of its own likes some deeds and hates others; cross it and it takes a "
    "Charisma save (DC 12 + its Charisma modifier) or its magic is gone until it has been pleased again. "
    "When somebody runs from a fight there can be a chase: a Dash a round, free 3 + Constitution modifier times, and "
    "a DC 10 Constitution save or a level of exhaustion for each one after that. "
    "In a harbour a hero can buy a ship at the book's price (keelboat 3,000 gp, sailing ship 10,000), load cargo and sail "
    "her to nine ports: each wants some things and sells others cheap. Wages are 2 gp a day for every hand, repairs 20 gp for a hit point. "
    "After dark a hero can visit three houses a week in any town (the Journal, The other trade): five obstacles, three "
    "ways past each; three alarms and the watch is there: run, fight or give up. Stolen things are sold to a fence for half. "
    "From a town a hero can walk to twelve far places (the Journal, Far places): 18, 24 or 30 miles a day by the pace, Survival to "
    "find the way, a ration each a night, an encounter on 18 or more on a d20. Each gives a charm, or a blessing from level 11, once."
)


def _party(context: CampaignContext) -> str:
    lines = []
    for hero in context.characters:
        conditions = f", {', '.join(hero.conditions)}" if hero.conditions else ""
        lines.append(
            f"- {hero.name} ({hero.role}): level {hero.level} {hero.ancestry} "
            f"{hero.character_class}, {hero.current_hp}/{hero.max_hp} HP, AC {hero.armor_class}"
            f"{f' ({hero.armor_worn.lower()})' if hero.armor_worn else ''}"
            f"{conditions}. Skills: {', '.join(hero.skills) or 'none'}. Carrying: "
            f"{', '.join(hero.inventory) or 'nothing'}."
        )
    return "\n".join(lines)


def _can_do(context: CampaignContext) -> str:
    """What the hero's class gives at this level, and what it doesn't give yet. A model that's asked
    whether a druid can turn into a bird says yes, whatever her level."""
    from dndllm26.game.class_features import FEATURES

    hero = next((one for one in context.characters if one.role == "protagonist"), None)
    if hero is None or hero.character_class not in FEATURES:
        return ""
    features = FEATURES[hero.character_class]
    now = list(dict.fromkeys(name for level, name, _text in features if level <= hero.level))
    later: dict[int, list[str]] = {}
    for level, name, _text in features:
        if level > hero.level:
            later.setdefault(level, []).append(name)
    if hero.level < PATH_LEVEL:
        later.setdefault(PATH_LEVEL, []).insert(0, "a path (subclass)")
    soon = "; ".join(f"at level {at}: {', '.join(later[at])}" for at in sorted(later)[:4])
    magic = f"\n{hero.name}'s magic and features: {hero.spells}" if hero.spells else ""
    yet = f"\nCan't do yet, and would be wrong to promise: {soon}." if soon else ""
    return (
        f"\nWhat a level {hero.level} {hero.character_class} like {hero.name} can do.\n"
        f"Can do now: {', '.join(now) or 'fight and talk'}.{magic}{yet}"
    )


def ask_prompt(context: CampaignContext, question: str) -> str:
    world = context.world
    rule = for_the_gm(question)
    recent = "\n".join(
        f"{turn.speaker}: {' '.join(turn.content.split())[:400]}" for turn in context.turns[-8:]
    )
    known = "; ".join(world.facts) or "nothing yet"
    people = "; ".join(world.npc_feelings) or ", ".join(world.npcs) or "no one yet"
    groups = "; ".join(world.factions) or "none yet"
    return f"""Setting: {context.setting} ({context.tone})
Where: {world.current_location}
Objective: {world.active_objective}
Active quests: {", ".join(world.active_quests) or "none"}
Established facts: {known}
People and how they feel: {people}
Groups and how they regard the hero: {groups}
Party:
{_party(context)}{_can_do(context)}

The story so far, most recent last:
{recent or "(it has only just begun)"}

{RULES}
{rule}

The player asks you, out of character: {question}

Answer only from what is established above, from what the hero would reasonably know, and from
the rules. If the hero couldn't know the answer, say so and suggest a way to find out in the game.
Never reveal hidden plans, secrets, traps or monster statistics the hero hasn't learned, and never
decide what happens next: the story moves only when the player acts."""


def table_talk(session: Session, campaign_id: int, limit: int = 5) -> list[dict[str, Any]]:
    """The last few questions and answers, oldest first."""
    import json

    from sqlmodel import col, select

    from dndllm26.db.models import GameEvent

    cleared = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "table_talk_cleared")
        .order_by(col(GameEvent.id).desc())
    ).first()
    rows = session.exec(
        select(GameEvent.payload_json)
        .where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type == "table_talk",
            GameEvent.id > (cleared or 0),
        )
        .order_by(col(GameEvent.id).desc())
        .limit(limit)
    ).all()
    return [
        {
            "question": str(entry.get("question", "")),
            "answer": str(entry.get("answer", "")),
            "rules": entry.get("rules") or [],
        }
        for entry in (json.loads(row) for row in reversed(rows))
    ]


def clear_table_talk(session: Session, campaign_id: int) -> None:
    add_event(session, campaign_id, "table_talk_cleared", {})
    session.commit()


async def ask_gm(session: Session, models: ModelService, campaign_id: int, question: str) -> str:
    question = " ".join(question.split())[:MAX_QUESTION]
    if not question:
        raise ValidationError("Ask the GM a question.")
    context = build_campaign_context(session, campaign_id, turn_limit=10)
    answer = await models.chat_text(
        ASK_SYSTEM,
        ask_prompt(context, question),
        model=models.chat_model or None,
        temperature=0.4,
        num_predict=260,
    )
    answer = " ".join(answer.split()).strip().strip('"').strip()[:1500]
    # The rule goes with the answer, word for word: the book is right even where the GM isn't.
    rules = [{"title": one.title, "text": one.text} for one in about(question, most=2)]
    told = {"question": question, "answer": answer, "rules": rules}
    add_event(session, campaign_id, "table_talk", told)
    session.commit()
    return answer
