"""How a new campaign begins, when no adventure is chosen: one of these situations, for the Game Master to fit
into the player's own setting.

Left alone, a small model begins every story in the same tavern with the same hooded stranger. These start with
something going on, and with somebody who wants something from the hero now. All of it is written for this game."""

from __future__ import annotations

import random

from dndllm26.game.types import CampaignContext

ANY = "any"
# (whom it suits: ANY, or classes and words of the backstory; the situation)
BEGINNINGS: tuple[tuple[str, str], ...] = (
    (ANY, "A wedding. The hero is a guest who knows neither family. The groom has just asked them, quietly, to hold the ring and not to leave."),
    (ANY, "A ferry, halfway across, and the ferryman has stopped rowing. He wants the truth about one thing before he goes on."),
    (ANY, "Someone has mistaken the hero for a person they were expecting, and has already paid them."),
    (ANY, "A will is being read. The hero is named in it, by someone they have never heard of, and the family is staring."),
    (ANY, "A cart has lost a wheel in a gateway, with a queue behind it, and what has rolled out of it is not what's on the bill."),
    (ANY, "The hero wakes in a hayloft. Below, two people are agreeing on where to meet, and one of them says the hero's name."),
    (ANY, "It's market day, and a small child has taken the hero's hand and said to a frightening man: 'This is my uncle.'"),
    (ANY, "A public trial, and the judge is short of one juror. The bailiff's finger comes to rest on the hero."),
    (ANY, "The hero has won something in a raffle they don't remember entering. It's in a stable, and it's looking at them."),
    (ANY, "The last coach has gone. In the waiting room sit four people, one lamp, and a trunk that nobody admits to owning."),
    (ANY, "A letter reaches the hero that was posted eleven years ago. It asks for help by the end of this week."),
    (ANY, "A bridge keeper won't let anybody over today, and won't say why, and on the far side somebody is waving with both arms."),
    (ANY, "The hero's room at the inn has been let twice. The other guest is in it, with a crossbow, and would love to be reasonable."),
    (ANY, "A festival of masks. Somebody in the same mask as the hero has just run past, and here come the people chasing them."),
    (ANY, "A well has run dry overnight, and at the bottom there's a door. The village has sent for whoever isn't afraid."),
    (ANY, "A dying man at the roadside gives the hero a key, and says one word. The people who left him there are coming back."),
    (ANY, "The town clock is wrong by a day, and everybody in the square swears that it isn't. One other person has noticed."),
    (ANY, "A theater needs someone to stand in tonight, for one line. The last two who had the part have disappeared."),
    (ANY, "The hero has come to pay an old debt. The house is shuttered, and there's flour on the step, with one footprint."),
    (ANY, "A dog has followed the hero for three days. Tonight it's brought a hand mirror, and it sits down, and waits."),
    (ANY, "Fire in the night. Everybody's out, says the landlady, counting. She counts again."),
    (ANY, "The hero is asked to sign a register as a witness. The marriage is between a living woman and an empty chair."),
    (ANY, "A river has brought down a boat with a table laid for two, and the soup is still hot."),
    (ANY, "A duel at dawn: one man is here, and his second, and the surgeon. The other has sent a note, and it's for the hero."),
    ("Fighter Barbarian Paladin soldier guard", "The last day of a truce. The hero stands on a wall beside somebody who was the enemy yesterday, and both have seen it move."),
    ("Fighter Barbarian Paladin soldier guard", "A recruiting sergeant has lost his recruits, all nine, between the inn and the road. He'd like a witness who can hold a sword."),
    ("Fighter Barbarian Monk", "A fairground wrestler offers gold to anybody who can stay up for three rounds. His eyes say: please, somebody, win."),
    ("Paladin Cleric acolyte hermit", "The offering box in a wayside shrine is full of teeth. The old priest hoped that someone like the hero would come."),
    ("Cleric Paladin acolyte", "Somebody asks for absolution, now, before they do it."),
    ("Cleric Druid Ranger hermit healer", "A midwife needs a second pair of hands, and doesn't mention until the door is shut whose child it is."),
    ("Rogue criminal charlatan wayfarer urchin", "A cell. The door is open, the guard is asleep, and pinned to his chest is a note with the hero's name."),
    ("Rogue criminal charlatan", "The hero has just picked a pocket, and in it is a purse with their own initials, and a list, and they're third."),
    ("Rogue Bard charlatan entertainer", "The hero is halfway out of a window when the lady of the house says: 'Oh good. You can carry this.'"),
    ("Ranger Druid guide outlander farmer", "The birds have stopped. A stag comes out of the trees, walks straight up to the hero, and lies down behind them."),
    ("Ranger Druid guide outlander", "A hunting party has lost its lord and found his boots, side by side, at the edge of a pool a foot deep."),
    ("Wizard Sorcerer Warlock sage scribe", "A teacher whom the hero buried last spring has sent back an old essay, marked, with a note: 'See me.'"),
    ("Wizard sage scribe", "A library is selling its books by weight. One of them has been shelved behind a chain, and it's just said: 'Not to him.'"),
    ("Sorcerer Warlock", "Every candle in the room has turned to lean towards the hero. The landlord has seen it too, and is quietly locking the door."),
    ("Warlock", "The hero's patron has never asked for a small favour before. It's to be at this corner, at this hour, and to say 'yes' to the first question."),
    ("Bard entertainer", "The hero is in the middle of a song when a stranger at the back joins in, with a last verse that nobody has written yet."),
    ("Bard entertainer noble", "A grand house has hired the hero to play all night and on no account to stop, whatever they see."),
    ("Monk hermit", "The gate of the hero's old monastery stands open. Nobody's there. The rice is cooking."),
    ("noble merchant guild_artisan artisan", "The hero's signet has been used to seal a contract, this morning, two streets from here. The ink isn't dry."),
    ("sailor outlander", "The tide has gone out, and hasn't stopped. The harbour is lying on its side, and there's something out there on the sand with lights in it."),
)  # fmt: skip


def fitting(character_class: str, past: str = "") -> list[str]:
    """The situations for this hero: their own twice over, so that they come up more often."""
    own = {character_class.casefold(), *past.casefold().replace("'", "").split()}
    mine = [text for tags, text in BEGINNINGS if tags != ANY and own & set(tags.casefold().split())]
    return [text for tags, text in BEGINNINGS if tags == ANY] + mine * 3


def begins_with(context: CampaignContext, tries: int = 0, past: str = "") -> str:
    """For the GM's first scene, or "" when an adventure brings its own beginning. Another try at the opening
    draws another."""
    if context.adventure is not None:
        return ""
    hero = next((one for one in context.characters if one.role == "protagonist"), None)
    if hero is None:
        return ""
    drawn = random.Random(f"{context.campaign_id}:{context.title}:beginning").sample
    choices = list(dict.fromkeys(drawn(pool := fitting(hero.character_class, past), len(pool))))
    return (
        " If the setting above says how the story begins, begin like that. If not, begin in the middle of this, fitted "
        "to the setting (change its places, names and things to belong there, keep what's odd about it): "
        f"{choices[tries % len(choices)]} Not in a tavern, unless it says so, and with no hooded stranger."
    )
