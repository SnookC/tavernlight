"""Spells for the story: finding, opening, hiding, talking, travelling (2024 rules, our wording).

They sit beside the fighting spells in spells.py and are learned and prepared the same way, but
they never appear in the fight panel. story_magic.py casts them.
"""

from __future__ import annotations

from dataclasses import dataclass

from dndllm26.game.spells import CLASS_LETTERS, SPELLS, Spell

WIS, CHA, INT = "wisdom", "charisma", "intelligence"


@dataclass(frozen=True)
class StorySpell(Spell):
    ritual: bool = False  # can be cast without a slot, ten minutes slower
    span: str = ""  # how long it lasts: "scene" (minutes), "hour", "day" (to the next long rest)
    now: bool = False  # the game does it at once, with no scene from the GM


def _s(name: str, level: int, classes: str, text: str, **more) -> StorySpell:
    return StorySpell(name, level, classes, "story", text, **more)


STORY: dict[str, StorySpell] = {
    # --- Cantrips -----------------------------------------------------------------------------
    "guidance": _s("Guidance", 0, "CD", "A touch and a prayer: 1d4 more on a friend's ability "
                   "check. The game adds it by itself when there's time to cast it.",
                   focus=True, who="ally"),
    "light": _s("Light", 0, "BCSW", "An object you touch shines like a torch for an hour.",
                span="hour", now=True),
    "mage_hand": _s("Mage Hand", 0, "BSKW", "A ghostly hand within 30 feet fetches, opens or "
                    "carries things of up to 10 pounds. It can't attack.", span="scene"),
    "minor_illusion": _s("Minor Illusion", 0, "BSKW", "A sound, or a still image no bigger than a "
                         "5-foot cube, for a minute. Anyone who touches it sees through it.",
                         span="scene"),
    "prestidigitation": _s("Prestidigitation", 0, "BSKW", "A harmless trick: light or snuff a "
                           "candle, clean or soil something, warm or flavour food, make a mark or a "
                           "trinket that fades."),
    "thaumaturgy": _s("Thaumaturgy", 0, "C", "A sign of your god's power: a booming voice, "
                      "flickering flames, a harmless tremor, a door flying open."),
    "druidcraft": _s("Druidcraft", 0, "D", "Nature answers: tomorrow's weather, a flower opened, "
                     "leaves or a scent on the air, a small fire lit or put out."),
    "elementalism": _s("Elementalism", 0, "DSW", "A gust that shuts a door, a sheen of dust, a cup "
                       "of water, a handful of embers, a crude shape in earth or flame."),
    "message": _s("Message", 0, "BDSW", "A whisper only one creature within 120 feet can hear, and "
                  "it can whisper back."),
    "friends": _s("Friends", 0, "BSKW", "Someone nearby is charmed for a minute if they fail a "
                  "Wisdom save. Afterwards they know you did it. It never works on anyone you're "
                  "fighting, or twice in a day on the same person.", save=WIS, focus=True,
                  span="scene"),
    "mending": _s("Mending", 0, "BCDSW", "A single break or tear no longer than a foot is whole "
                  "again."),
    "dancing_lights": _s("Dancing Lights", 0, "BSW", "Four floating lights you can send where you "
                         "like.", focus=True, span="scene", now=True),
    # --- 1st level ----------------------------------------------------------------------------
    "detect_magic": _s("Detect Magic", 1, "BCDPRSKW", "For ten minutes you sense magic within 30 "
                       "feet, and see the aura and school of whatever bears it. Stone, metal or "
                       "thick wood blocks it.", ritual=True, focus=True, span="scene"),
    "comprehend_languages": _s("Comprehend Languages", 1, "BSKW", "For an hour you understand any "
                               "language you hear, and any writing you touch. You can't speak it.",
                               ritual=True, span="hour"),
    "charm_person": _s("Charm Person", 1, "BDSKW", "One person is charmed for an hour if they fail "
                       "a Wisdom save, and takes you for a friend: advantage on your checks to "
                       "win them over. Harm ends it, and afterwards they know.", save=WIS,
                       span="hour", only="people"),
    "speak_with_animals": _s("Speak with Animals", 1, "BDRK", "For ten minutes you can talk with "
                             "beasts. They tell you what they've seen, as beasts see it.",
                             ritual=True, span="scene"),
    "disguise_self": _s("Disguise Self", 1, "BSW", "For an hour you look like someone else, up to a "
                        "foot taller or shorter. It doesn't stand up to touch; an Investigation "
                        "check against your spell DC sees through it.", span="hour"),
    "feather_fall": _s("Feather Fall", 1, "BSW", "Up to five falling creatures drift down unhurt. "
                       "The game casts it by itself when a fall would hurt the party.",
                       reaction=True, catches=5, who="party"),
    "goodberry": _s("Goodberry", 1, "DR", "Ten berries until the next long rest: each heals 1 HP "
                    "and feeds someone for a day.", now=True),
    "identify": _s("Identify", 1, "BW", "You learn what a magic item does and how to use it, or "
                   "what spells are on a creature.", ritual=True),
    "find_familiar": _s("Find Familiar", 1, "W", "A spirit in the shape of a small beast (an owl, a "
                        "cat, a raven) serves you. It scouts, and you see through its eyes within "
                        "100 feet. It can't attack.", ritual=True, span="day"),
    "alarm": _s("Alarm", 1, "RW", "A ward for eight hours: you know at once when anything comes "
                "near. Nothing surprises the camp.", ritual=True, span="day", now=True),
    "silent_image": _s("Silent Image", 1, "BSW", "An image up to 15 feet across that you can move, "
                       "without sound, for ten minutes. Touch shows it for what it is.",
                       focus=True, span="scene"),
    "unseen_servant": _s("Unseen Servant", 1, "BKW", "For an hour an invisible, mindless force "
                         "fetches, cleans, opens and carries at your word.", ritual=True,
                         span="hour"),
    "floating_disk": _s("Floating Disk", 1, "W", "For an hour a disk of force carries up to 500 "
                        "pounds and floats along behind you.", ritual=True, span="hour"),
    "animal_friendship": _s("Animal Friendship", 1, "BDR", "A beast that fails a Wisdom save is "
                            "charmed for a day, unless you harm it.", save=WIS, span="day"),
    "longstrider": _s("Longstrider", 1, "BDRW", "For an hour a friend covers 10 feet more each "
                      "turn.", span="hour", who="ally"),
    "jump": _s("Jump", 1, "DRSW", "For a minute a friend can leap 30 feet at a bound.",
               bonus=True, span="scene", who="ally"),
    "detect_evil_and_good": _s("Detect Evil and Good", 1, "CP", "For ten minutes you sense fiends, "
                               "fey, celestials, elementals, aberrations and the undead within 30 "
                               "feet, and hallowed or profaned ground.", focus=True, span="scene"),
    "detect_poison_and_disease": _s("Detect Poison and Disease", 1, "CDPR", "For ten minutes you "
                                    "sense poisons, poisonous creatures and disease within 30 "
                                    "feet, and know the kind.", ritual=True, focus=True,
                                    span="scene"),
    "purify_food_and_drink": _s("Purify Food and Drink", 1, "CDP", "Food and drink in a 5-foot "
                                "circle is safe: no poison, no rot.", ritual=True),
    "create_or_destroy_water": _s("Create or Destroy Water", 1, "CD", "Ten gallons of clean water, "
                                  "or as much gone, or a rain that puts out open flames.",),
    # --- 2nd level ----------------------------------------------------------------------------
    "enhance_ability": _s("Enhance Ability", 2, "BCDRSW", "For an hour a friend has advantage on "
                          "checks with one ability you choose.", focus=True, span="hour",
                          who="ally", now=True, more=1),
    "pass_without_trace": _s("Pass without Trace", 2, "DR", "For an hour a veil of shadow gives the "
                             "whole party 10 more on Stealth, and you leave no tracks.",
                             focus=True, span="hour", who="party", now=True),
    "knock": _s("Knock", 2, "BSW", "One lock, bar, chain or Arcane Lock opens at once. The knock "
                "can be heard 300 feet away."),
    "detect_thoughts": _s("Detect Thoughts", 2, "BSW", "For a minute you read what's uppermost in "
                          "a creature's mind; pushing deeper takes a failed Wisdom save, and it "
                          "knows you're there.", save=WIS, focus=True, span="scene"),
    "zone_of_truth": _s("Zone of Truth", 2, "BCP", "For ten minutes nobody who fails a Charisma "
                        "save can tell a deliberate lie near you. They can still keep quiet, and "
                        "you know who failed.", save=CHA, span="scene"),
    "prayer_of_healing": _s("Prayer of Healing", 2, "CP", "Ten minutes of prayer: up to five "
                            "friends regain 2d8 HP and have the good of a short rest. Once each "
                            "between long rests.", dice="2d8", catches=5, who="party",
                            now=True),
    "augury": _s("Augury", 2, "CDW", "An omen about a course of action in the next half hour: "
                 "weal, woe, both or nothing.", ritual=True),
    "darkvision": _s("Darkvision", 2, "DRSW", "For eight hours a friend sees in the dark.",
                     span="day", who="ally", now=True),
    "levitate": _s("Levitate", 2, "SW", "For ten minutes something of up to 500 pounds hangs in the "
                   "air, moving up and down as you will. An unwilling creature gets a "
                   "Constitution save.", focus=True, span="scene", who="ally"),
    "spider_climb": _s("Spider Climb", 2, "SKW", "For an hour a friend walks up walls and across "
                       "ceilings with free hands.", focus=True, span="hour", who="ally"),
    "see_invisibility": _s("See Invisibility", 2, "BSW", "For an hour you see what's invisible, "
                           "and into the Ethereal Plane.", span="hour"),
    "locate_object": _s("Locate Object", 2, "BCDPRW", "For ten minutes you sense which way an "
                        "object you know lies, within 1,000 feet, unless there's lead between.",
                        focus=True, span="scene"),
    "locate_animals_or_plants": _s("Locate Animals or Plants", 2, "BDR", "You learn the way to the "
                                   "nearest beast or plant of a kind you name, within 5 miles.",
                                   ritual=True),
    "animal_messenger": _s("Animal Messenger", 2, "BDR", "A small beast carries a message of up to "
                           "25 words to someone you describe, in a place you've been.",
                           ritual=True, span="day"),
    "find_traps": _s("Find Traps", 2, "CDR", "You know whether there's a trap in sight of you, and "
                     "what kind of danger it is, though not where."),
    "arcane_lock": _s("Arcane Lock", 2, "W", "A door, window or chest stays shut to all but those "
                      "you name: far harder to force or pick."),
    "calm_emotions": _s("Calm Emotions", 2, "BC", "For a minute, people near a spot who fail a "
                        "Charisma save lose their fear or charm, or their hostility.", save=CHA,
                        focus=True, span="scene"),
    "alter_self": _s("Alter Self", 2, "SW", "For an hour your body changes: gills, another face, or "
                     "claws.", focus=True, span="hour"),
    "gentle_repose": _s("Gentle Repose", 2, "CPW", "A body doesn't decay or rise for ten days, and "
                        "that time doesn't count against raising it.", ritual=True),
    "rope_trick": _s("Rope Trick", 2, "W", "A rope leads up to a hidden space for eight people for "
                     "an hour. Nobody below can see or reach in.", span="hour"),
    # --- 3rd level ----------------------------------------------------------------------------
    "fly": _s("Fly", 3, "SKW", "For ten minutes a friend flies 60 feet a turn.", focus=True,
              span="scene", who="ally", more=1),
    "tiny_hut": _s("Tiny Hut", 3, "BW", "A dome of force shelters the party for eight hours. Nothing "
                   "gets in: a long rest inside is safe anywhere.", ritual=True, span="day",
                   who="party", now=True),
    "clairvoyance": _s("Clairvoyance", 3, "BCSW", "For ten minutes you see or hear from a place you "
                       "know, or behind a door you can see, within a mile.", focus=True,
                       span="scene"),
    "speak_with_dead": _s("Speak with Dead", 3, "BCW", "A corpse answers five questions. It knows "
                          "what it knew in life, and may be curt, cryptic or false if you were "
                          "its foe.", span="scene"),
    "sending": _s("Sending", 3, "BCW", "Up to 25 words to anyone you know, however far, and up to "
                  "25 back at once."),
    "tongues": _s("Tongues", 3, "BCSKW", "For an hour a friend understands any spoken language, and "
                  "anyone with a language understands them.", span="hour", who="ally"),
    "create_food_and_water": _s("Create Food and Water", 3, "CP", "Plain food and clean water for "
                                "fifteen people for a day. Nobody needs a ration tonight.",
                                span="day", who="party", now=True),
    "remove_curse": _s("Remove Curse", 3, "CPKW", "Every curse on a creature or object ends. A "
                       "cursed magic item stays cursed, but lets go of whoever is bound to it."),
    "major_image": _s("Major Image", 3, "BSKW", "For ten minutes an image up to 20 feet across, with "
                      "sound, smell and warmth, that you can move.", focus=True, span="scene"),
    "gaseous_form": _s("Gaseous Form", 3, "SKW", "For an hour a friend is a cloud of mist that "
                       "drifts through cracks and keyholes. It can't speak, attack or cast.",
                       focus=True, span="hour", who="ally"),
    "water_breathing": _s("Water Breathing", 3, "DRSW", "For a day up to ten friends breathe "
                          "underwater.", ritual=True, span="day", who="party"),
    "water_walk": _s("Water Walk", 3, "CDRS", "For an hour up to ten friends walk on water, mud, "
                     "snow or lava as on firm ground (lava still burns).", ritual=True, span="hour",
                     who="party"),
    "daylight": _s("Daylight", 3, "CDPRS", "For an hour bright light fills 60 feet around a point or "
                   "an object, and drives out weaker magical darkness.", span="hour", now=True),
    "phantom_steed": _s("Phantom Steed", 3, "W", "For an hour a horse of shadow carries a rider 100 "
                        "feet a turn, 13 miles in the hour.", ritual=True, span="hour"),
    "speak_with_plants": _s("Speak with Plants", 3, "BDR", "For ten minutes the plants around you "
                            "can answer what's passed in the last day, and move aside for you.",
                            span="scene"),
    # --- 4th level ----------------------------------------------------------------------------
    "arcane_eye": _s("Arcane Eye", 4, "W", "For an hour an invisible eye goes where you send it, "
                     "through gaps an inch wide, and you see what it sees.", focus=True,
                     span="hour"),
    "divination": _s("Divination", 4, "CDW", "One question about something within the next week. "
                     "The answer is true: a phrase, a rhyme or an omen.", ritual=True),
    "locate_creature": _s("Locate Creature", 4, "BCDPRW", "For an hour you sense the way to a "
                          "creature you know within 1,000 feet, and whether it's moving. Running "
                          "water blocks it.", focus=True, span="hour"),
    "freedom_of_movement": _s("Freedom of Movement", 4, "BCDR", "For an hour nothing holds a friend: "
                              "not rough ground, water, webs, ropes or magic.", span="hour",
                              who="ally"),
    "stone_shape": _s("Stone Shape", 4, "CDW", "Up to a 5-foot cube of stone takes the shape you "
                      "want: a passage, a door, a seal."),
    "fabricate": _s("Fabricate", 4, "W", "Raw materials you can see become what's made from them: a "
                    "bridge from trees, a rope from flax."),
    "control_water": _s("Control Water", 4, "CDW", "For ten minutes water in a 100-foot cube parts, "
                        "rises, turns its flow or spins.", focus=True, span="scene"),
    "hallucinatory_terrain": _s("Hallucinatory Terrain", 4, "BDKW", "For a day a stretch of land "
                                "looks, sounds and smells like some other kind of land.",
                                span="day"),
    "dimension_door": _s("Dimension Door", 4, "BSKW", "You, and a friend beside you, are at once "
                         "somewhere else within 500 feet, seen or described.", who="ally"),
    # --- 5th level ----------------------------------------------------------------------------
    "greater_restoration": _s("Greater Restoration", 5, "BCDPR", "Ends a charm, a curse, "
                              "petrification or a drained score, or eases a level of exhaustion.",
                              who="ally", now=True),
    "scrying": _s("Scrying", 5, "BCDKW", "For ten minutes you see and hear someone on the same "
                  "plane, unless they make a Wisdom save, easier the less you know them.",
                  save=WIS, focus=True, span="scene"),
    "commune": _s("Commune", 5, "C", "Three questions to your god, answered yes, no or unclear. The "
                  "answers are true.", ritual=True),
    "commune_with_nature": _s("Commune with Nature", 5, "DR", "The land tells you three things about "
                              "itself within 3 miles: its people, its beasts, its waters, what "
                              "doesn't belong.", ritual=True),
    "contact_other_plane": _s("Contact Other Plane", 5, "KW", "Five questions to something from "
                              "beyond, answered in a word. Fail a DC 15 Intelligence save and it "
                              "hurts you instead.", ritual=True),
    "legend_lore": _s("Legend Lore", 5, "BCW", "The lore of a famous person, place or thing comes "
                      "to you, true, if sometimes in riddles."),
    "geas": _s("Geas", 5, "BCDPW", "Someone who fails a Wisdom save is charmed for 30 days and "
               "bound to a task or a ban. Disobeying costs them 5d10 psychic damage a day.",
               save=WIS, span="day"),
    "dream": _s("Dream", 5, "BKW", "You enter a sleeper's dream, wherever they are, to talk, or to "
                "haunt them if they fail a Wisdom save.", save=WIS),
    "passwall": _s("Passwall", 5, "W", "For an hour a passage opens through wood, plaster or stone, "
                   "20 feet deep.", span="hour"),
    "telekinesis": _s("Telekinesis", 5, "SW", "For ten minutes you move things of up to 1,000 "
                      "pounds with your mind.", focus=True, span="scene"),
    "telepathic_bond": _s("Telepathic Bond", 5, "BW", "For an hour up to eight friends hear each "
                          "other's thoughts at any distance.", ritual=True, span="hour",
                          who="party"),
    "teleportation_circle": _s("Teleportation Circle", 5, "BSKW", "A portal opens for a moment to a "
                               "permanent circle whose sigils you know."),
    # --- 6th level and up ---------------------------------------------------------------------
    "heroes_feast": _s("Heroes' Feast", 6, "BCD", "A feast for twelve: until the next long rest each "
                       "has 2d10 more HP, and nobody needs a ration.", dice="2d10", span="day",
                       who="party", now=True),
    "true_seeing": _s("True Seeing", 6, "BCSKW", "For an hour a friend sees things as they are: in "
                      "darkness, through illusions, the invisible, true shapes.", span="hour",
                      who="ally"),
    "find_the_path": _s("Find the Path", 6, "BCD", "For a day you know the shortest way to a place "
                        "you can name on this plane.", focus=True, span="day"),
    "wind_walk": _s("Wind Walk", 6, "D", "For eight hours up to ten friends are clouds, flying 300 "
                    "feet a turn: a day's ride in under an hour.", span="day", who="party"),
    "word_of_recall": _s("Word of Recall", 6, "C", "You and up to five friends are at once in the "
                         "sanctuary you prepared.", who="party"),
    "transport_via_plants": _s("Transport via Plants", 6, "D", "A large plant opens on another of "
                               "its kind, anywhere on this plane, for a minute.", who="party"),
    "teleport": _s("Teleport", 7, "BSW", "You and up to eight friends are somewhere else on this "
                   "plane. The less you know the place, the likelier you miss it.", who="party"),
    "plane_shift": _s("Plane Shift", 7, "CDSKW", "You and up to eight friends step to another plane "
                      "of existence.", who="party"),
    "etherealness": _s("Etherealness", 7, "BCSKW", "For eight hours you walk the Border Ethereal: "
                       "unseen, through walls.", span="hour"),
    "control_weather": _s("Control Weather", 8, "CDW", "For eight hours the weather within 5 miles "
                          "bends to you, a step at a time.", focus=True, span="day"),
    "glibness": _s("Glibness", 8, "BK", "For an hour no Charisma check of yours rolls under 15, and "
                   "magic says you speak the truth.", span="hour", now=True),
    "gate": _s("Gate", 9, "CDSKW", "A portal to a place on another plane, or one that draws a "
               "creature you name through to you.", focus=True, span="scene"),
    "wish": _s("Wish", 9, "SW", "Any spell of level 8 or lower at once, or a wish in your own "
               "words. Reach too far and it may twist, or never answer you again."),
}  # fmt: skip

# Fighting spells that do their work just as well before one starts. The game casts these at once.
READY_MAGIC = ("mage_armor", "false_life", "death_ward", "aid", "lesser_restoration")
# Fighting spells the GM narrates in the story: what they do there.
IN_THE_STORY = {
    "invisibility": "They vanish from sight for an hour, or until they attack or cast a spell.",
    "misty_step": "They step through silver mist to a spot in sight within 30 feet.",
    "silence": "No sound passes in or out of a 20-foot sphere for ten minutes.",
}

EVERY_SPELL: dict[str, Spell] = {**SPELLS, **STORY}


def rituals() -> frozenset[str]:
    return frozenset(key for key, spell in STORY.items() if spell.ritual)


def on_story_list(key: str, character_class: str) -> bool:
    return CLASS_LETTERS.get(character_class, "-") in EVERY_SPELL[key].classes
