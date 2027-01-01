"""What people have heard of the hero. Not the names of the deeds in the Journal, which say nothing to
anybody in the story ("There's a Hat"), but what was done: that Vessa is dead, and who did it."""

from __future__ import annotations

from sqlmodel import Session

MOST = 8
# What a deed looks like from outside, the biggest first. Those after the | are no news once it's known.
HEARD = (
    ("not_this_year", "stood up to the End of the Harvest, and was there in the morning", ""),
    ("dragonslayer", "killed a dragon", ""),
    ("every_road", "has walked to all twelve of the far places, and home again", "far_away"),
    ("own_hand", "gets letters from kings", ""),
    ("ten_old_places", "has beaten the masters of ten old places", "down_and_back"),
    ("last_name", "has been champion of the fighting pit", "sand"),
    ("giant_killer", "brought down a giant", "troll_burner"),
    ("every_port", "has put in at every port on the chart", ""),
    ("back_from_the_dead", "brought somebody back from the dead", ""),
    ("through_fire", "is loved by their own people as few are", ""),
    ("undead_bane", "put ten of the walking dead back in the ground", ""),
    ("warlord", "has won more than thirty fights", "veteran"),
    ("troll_burner", "burned a troll", ""),
    ("down_and_back", "went down into an old place, and came up with what was in it", ""),
    ("open_hand", "made peace with somebody who'd sworn revenge", ""),
    ("sand", "has won in the fighting pit", ""),
    ("veteran", "has won more than ten fights", ""),
    ("all_the_feasts", "has never missed a feast, and wins at them", "toast_of_the_town"),
    ("toast_of_the_town", "won a contest at a feast", ""),
    ("cleaned_out", "won somebody's whole purse at dice", ""),
    ("honest_work", "does the job, and is paid for it", ""),
)


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _money(session: Session, campaign_id: int) -> list[str]:
    from dndllm26.game.fortunes import LADDER, fortune

    worth = fortune(session, campaign_id)
    if worth > LADDER[-1].worth:
        return ["is richer than anybody in history"]
    if worth >= 100_000:
        return ["is one of the richest people in the land"]
    return ["has done very well for themselves"] if worth >= 10_000 else []


def _people(session: Session, campaign_id: int) -> list[str]:
    """Those who swore revenge, and what came of it."""
    from dndllm26.game.nemesis import everybody

    dead = [
        one.name for one in everybody(session, campaign_id) if one.ended in {"slain", "captured"}
    ]
    return [f"put an end to {_listed(dead[-2:])}"] if dead else []


def _beasts(session: Session, campaign_id: int) -> list[str]:
    from dndllm26.game.evening.common import latest
    from dndllm26.game.hunts.beasts import BEAST
    from dndllm26.game.hunts.run import STATE

    taken = latest(session, campaign_id, STATE).get("taken", {})
    last = sorted((one for one in taken if one in BEAST), key=lambda one: taken[one]["day"])[-2:]
    return [f"hunted down {_listed([BEAST[one].name for one in last])}"] if last else []


def _roads(session: Session, campaign_id: int) -> list[str]:
    from dndllm26.game.evening.common import latest
    from dndllm26.game.journeys.travel import read
    from dndllm26.game.journeys.wonders import WONDER
    from dndllm26.game.worlds.planes import WORLD
    from dndllm26.game.worlds.visit import STATE

    found = []
    if been := [WONDER[one].name for one in read(session, campaign_id)["been"] if one in WONDER]:
        found.append(f"has walked to {been[-1]}, and back")
    if doors := [
        WORLD[one].name for one in latest(session, campaign_id, STATE).get("been", {}) if one in WORLD
    ]:  # fmt: skip
        found.append(
            f"says they went through a door that wasn't there, to {_listed(doors[-2:])}, and has never been quite believed"
        )
    return found


def known_for(session: Session, campaign_id: int) -> tuple[str, ...]:
    """The biggest first, and no more than anybody would remember."""
    from dndllm26.game.deeds import earned_ids

    have = set(earned_ids(session, campaign_id))
    own = [
        *_money(session, campaign_id), *_people(session, campaign_id), *_beasts(session, campaign_id),
        *_roads(session, campaign_id),
    ]  # fmt: skip
    deeds = []
    for deed, heard, lesser in HEARD:
        if deed in have:
            deeds.append(heard)
            have.discard(lesser)
    return tuple([*own, *deeds][:MOST])
