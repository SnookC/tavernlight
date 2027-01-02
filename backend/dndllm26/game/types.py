from __future__ import annotations

from dataclasses import dataclass

from dndllm26.game.delves.told import RoomTold
from dndllm26.game.stories.handouts import Handout
from dndllm26.rag.store import LoreReference


@dataclass(frozen=True, slots=True)
class CharacterSnapshot:
    name: str
    ancestry: str
    character_class: str
    backstory: str
    role: str
    level: int
    abilities: tuple[tuple[str, int], ...]
    current_hp: int
    max_hp: int
    armor_class: int
    skills: tuple[str, ...]
    inventory: tuple[str, ...]
    conditions: tuple[str, ...]
    spells: str = ""
    armor_worn: str = ""
    magic: str = ""
    expertise: tuple[str, ...] = ()
    languages: tuple[str, ...] = ()
    languages_open: int = 0  # still to be chosen on the Party sheet
    spoken_of: str = ""  # he, she or they, once the player has said


@dataclass(frozen=True, slots=True)
class TurnSnapshot:
    speaker: str
    content: str
    id: int = 0


@dataclass(frozen=True, slots=True)
class Mystery:
    """What is behind a quest, and which of its clues the hero has."""

    title: str
    who: str
    what: str
    truth: str
    clues: tuple[str, ...]
    found: tuple[int, ...]
    where: str
    done: str


@dataclass(frozen=True, slots=True)
class Word:
    """Coin that somebody in the story has promised the hero, and not paid yet."""

    who: str
    pay: str  # "ten gold pieces"
    said: str  # in their own words
    earned: bool = False  # something has gone well for the hero since


@dataclass(frozen=True, slots=True)
class WorldSnapshot:
    current_location: str
    active_objective: str
    scene_summary: str
    choices: tuple[str, ...]
    facts: tuple[str, ...] = ()
    npcs: tuple[str, ...] = ()
    recent_choices: tuple[str, ...] = ()
    recent_actions: tuple[str, ...] = ()
    active_quests: tuple[str, ...] = ()
    quest_aims: tuple[str, ...] = ()  # the same ones, "title: what has to happen"
    over_now: tuple[str, ...] = ()  # the last few quests that were finished
    renown: str = ""
    town_plan: str = ""  # what stands in town, by the names it always has
    town_people: tuple[tuple[str, str], ...] = ()  # and who keeps it
    camp_companion: str = ""
    camp_where: str = ""  # where they are when they say it: by the fire, over breakfast
    camp_about: str = ""  # and what it is about
    foes_at_large: tuple[str, ...] = ()
    fallen_foes: tuple[str, ...] = ()
    lying_here: tuple[
        str, ...
    ] = ()  # the nameless ones who fell where the party still is: "cultist"
    npc_feelings: tuple[str, ...] = ()
    who_is_who: tuple[tuple[str, str], ...] = ()  # (name, "he" or "she")
    factions: tuple[str, ...] = ()
    places_visited: tuple[str, ...] = ()
    roads: tuple[str, ...] = ()
    clock: str = ""
    new_day: bool = False
    time_passed: str = ""
    foe_returns: str = ""
    weather: str = ""
    trouble: bool = False
    behind: str = ""  # what's really going on in one of the ten open stories (behind.py)
    beginning: str = ""  # the situation a new campaign opens with (beginnings.py)
    wayside: str = ""  # what a quiet road has to show (wayside.py)
    delve: str = ""  # the room of an old place that the party is in, and its ways on (delves/)
    delve_step: str = ""  # what this move did there: "moved", "entered", "left", "shut" or "tries"
    delve_shut: tuple[tuple[str, str, str], ...] = ()  # (side, look, "locked" or "stuck")
    delve_searched: bool = False
    delve_room: RoomTold | None = None  # the room itself, for putting the scene right
    wandering: str = ""  # who or what the trouble on the road is
    nemesis: str = ""  # who has a grudge against the hero, and what they've done lately
    spirit: str = ""  # the weapon that talks, what it wants, and its mood
    bonds: str = ""  # the companions' loyalty, and what they've told by the fire
    ship: str = ""  # the hero's ship, where she is, and that the game sails her
    journey: str = ""  # the road that the party is on, and that the game walks it
    hunt: str = ""  # the beast that they're after, and how near they are
    realm: str = ""  # the land that the hero holds, and how it is there
    elsewhere: str = ""  # the other world that they're in, and its law
    crime: str = ""  # how hard this town is looking for a burglar
    pastimes: str = ""  # whether the dice table and the pit are open; empty outside of towns
    chart: str = ""  # the ground that a treasure map in the pack shows, while the party is there
    feast: str = ""  # today's feast in town, or tomorrow's
    pit: str = ""  # a bout in the fighting pit that's on, or the title the hero holds there
    avoid: str = ""
    wanted_more: str = ""
    hero_goal: str = ""
    rumours: tuple[str, ...] = ()
    retell_note: str = ""
    treasure_ideas: tuple[str, ...] = ()
    magic_at_work: tuple[str, ...] = ()
    just_cast: tuple[str, ...] = ()
    just_dosed: str = ""  # a poison used with this move (venoms.py)
    trap_told: str = ""  # a needle in the lock: found, sprung, or not there (traps.py)
    milking: str = ""  # what a dead creature may give up: "wyvern poison"
    just_sold: tuple[str, ...] = ()  # goods and coin the game has moved for this move
    just_played: str = ""  # a rest or a day's work the move asked for, already played
    bastion: str = ""
    trade_talk: str = ""  # what's cheap and dear where the party is trading
    for_sale: str = ""  # businesses in town, for when the player asks
    magic_shelf: str = ""  # what a dealer in magic has this week, for when they go to one
    find_inside: str = ""  # what is in the chest this move opens (finds.py)
    find_here: str = ""  # what was found and not taken yet
    ventures: tuple[tuple[str, str, int, int], ...] = ()  # money out: (who, title, gold, day due)
    the_rich: str = ""  # the list of the rich, for when the player asks
    rich_talk: str = ""  # whom the hero has just become richer than
    on_a_story: bool = False  # an adventure is under way, and the last scenes had to do with it
    stalled: int = 0  # moves in one place that nothing came of
    mysteries: tuple[Mystery, ...] = ()  # what is behind the open quests
    claimed_done: tuple[str, ...] = ()  # jobs said to be done twice already, and not believed
    been_there: tuple[str, ...] = ()  # jobs whose place the hero has been to since taking them
    jobs: tuple[str, ...] = ()  # taken for pay; what only the GM knows about them
    least_dc: int = 0  # at the place of a dangerous job, no roll is an ordinary one
    # Offers for things in the pack: (who, what, copper).
    on_the_table: tuple[tuple[str, str, int], ...] = ()
    talk_worth: int = 0  # what the town still pays for news today, in gold pieces
    credit: int = 0  # what the hero's word alone is still good for, in gold pieces
    troubled: tuple[str, ...] = ()  # the hero's own places where something is wrong
    quiet_quests: tuple[str, ...] = ()  # taken on long ago, and nobody has spoken of them since
    said_before: tuple[
        tuple[str, tuple[str, ...]], ...
    ] = ()  # who has told the hero what, in their words
    foes_wait: tuple[str, int] = (
        "",
        0,
    )  # what makes this place dangerous, and the moves that the hero has been here
    at_it: tuple[str, int] = (
        "",
        0,
    )  # what the job at this place needs, and the moves that the hero has been at it
    agreed: tuple[tuple[str, str], ...] = ()  # (who, what they asked for): the hero has said yes
    papers: tuple[tuple[str, str], ...] = ()  # (what it is, its own words), newest first
    gone_through: tuple[tuple[str, str], ...] = ()  # (a search, what it brought to light)
    news: tuple[str, ...] = ()  # the name of the town's sheet, and what's in it today
    on_paper: tuple[Handout, ...] = ()  # of an open story: what the hero hasn't read yet
    letters: tuple[
        tuple[str, str, str], ...
    ] = ()  # (who, what the hero wrote them, what they wrote)
    in_hand: tuple[str, ...] = ()  # "Bring Edric Voss the goldsmith's strongbox."
    words_given: tuple[Word, ...] = ()  # who promised the hero coin in the story, and hasn't paid
    # Work on the board, not taken yet: (who offers it, title, what the GM should know of it).
    work_on_offer: tuple[tuple[str, str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class AdventureSnapshot:
    """The GM-only guide for the part of the adventure the hero is in."""

    book: str
    outline: tuple[str, ...]
    outline_here: int
    current_title: str
    summary: str = ""
    npcs: tuple[str, ...] = ()
    alive: tuple[str, ...] = ()  # everybody in a story of ours who can't be found dead
    places: tuple[str, ...] = ()
    hooks: tuple[str, ...] = ()
    secrets: tuple[str, ...] = ()
    read_aloud: str = ""
    next_title: str = ""
    next_hooks: tuple[str, ...] = ()
    turns_off_plot: int = 0
    steer_gently: int = 8
    steer_strongly: int = 16
    notes_ready: bool = True
    section_titles: tuple[str, ...] = ()
    # Only in the ready-made adventures.
    checks: tuple[str, ...] = ()
    foes: tuple[str, ...] = ()
    treasure: tuple[str, ...] = ()
    ends: str = ""
    aftermath: bool = False
    opens_with: str = (
        ""  # a chapter of ours that the hero hasn't come to yet: the first words of it
    )
    doorstep: str = ""  # and the move that leads there
    papers: tuple[Handout, ...] = ()  # what this chapter has in writing, and the hero hasn't read


@dataclass(frozen=True, slots=True)
class CampaignContext:
    campaign_id: int
    title: str
    setting: str
    tone: str
    characters: tuple[CharacterSnapshot, ...]
    turns: tuple[TurnSnapshot, ...]
    world: WorldSnapshot
    lore_documents: tuple[LoreReference, ...]
    failed_checks: tuple[str, ...] = ()
    adventure: AdventureSnapshot | None = None
    chronicle: tuple[str, ...] = ()
    named: str = ""  # the worn-out and the fresh names that this campaign has used already


@dataclass(frozen=True, slots=True)
class PendingRollSnapshot:
    id: int
    campaign_id: int
    action_request_id: int | None
    action_text: str
    formula: str
    ability: str
    skill: str | None
    dc: int
    reason: str
    narration: str
    status: str
    helped_by: str = ""
    hindered_by: str = ""
    boosts: tuple[str, ...] = ()  # "Guidance: +1d4"


@dataclass(frozen=True, slots=True)
class DiceRollSnapshot:
    id: int
    pending_roll_id: int | None
    formula: str
    rolls: tuple[int, ...]
    modifier: int
    total: int
    dc: int | None
    outcome: str
    reason: str


@dataclass(frozen=True, slots=True)
class ActionPreparation:
    request_id: int
    campaign_id: int
    idempotency_key: str
    action_text: str
    context: CampaignContext
    replay_status: str | None = None
    pending_roll: PendingRollSnapshot | None = None


@dataclass(frozen=True, slots=True)
class RollPreparation:
    request_id: int
    campaign_id: int
    idempotency_key: str
    pending_roll: PendingRollSnapshot
    dice_roll: DiceRollSnapshot
    context: CampaignContext
    replay_status: str | None = None


@dataclass(frozen=True, slots=True)
class WorldUpdate:
    location: str
    objective: str
    summary: str
    choices: tuple[str, ...]
    facts: tuple[str, ...] = ()
    npcs: tuple[str, ...] = ()
    items_gained: tuple[str, ...] = ()
    items_lost: tuple[str, ...] = ()
    adventure_part: str = ""
    on_plot: bool = False
    quest_started: str = ""
    quest_objective: str = ""
    quest_completed: str = ""
    quest_not_yet: str = ""  # a job said to be done that isn't
    quest_failed: str = ""
    npc_attitudes: tuple[str, ...] = ()
    faction_standing: tuple[str, ...] = ()
    spells_cast: tuple[str, ...] = ()
    harm: tuple[str, ...] = ()
    healing: tuple[str, ...] = ()
    conditions_gained: tuple[str, ...] = ()
    conditions_lost: tuple[str, ...] = ()
    inspiration_awarded: str = ""
    time_of_day: str = ""
    companion_joined: str = ""
    companion_left: str = ""
    said: str = ""  # the player's own words this turn, for the price they named
