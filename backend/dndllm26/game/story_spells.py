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
    # how long it lasts: "scene" (minutes), "hour", "day" (to the next long rest), "ever"
    span: str = ""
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
    "gate": _s("Gate", 9, "CSKW", "A portal to a place on another plane, or one that draws a "
               "creature you name through to you.", focus=True, span="scene"),
    "wish": _s("Wish", 9, "SW", "Any spell of level 8 or lower at once, or a wish in your own "
               "words. Reach too far and it may twist, or never answer you again."),
    # --- The rest of the 2024 book ------------------------------------------------------------
    "illusory_script": _s("Illusory Script", 1, "BKW", 
        "Writing that only the readers you choose can read; to anyone else it says something "
        "harmless. Ten days.", ritual=True),
    "arcanists_magic_aura": _s("Arcanist's Magic Aura", 2, "W", 
        "For a day an object or a willing creature seems magical when it isn't, or not magical "
        "when it is, or of another kind altogether.", span="day"),
    "continual_flame": _s("Continual Flame", 2, "CDW", 
        "A flame without heat on an object you touch. It lights the way until somebody dispels "
        "it.", span="ever", now=True),
    "enthrall": _s("Enthrall", 2, "BK", 
        "You talk so well that listeners who fail a Wisdom save notice little else: 10 less on "
        "Perception.", focus=True, span="scene", save="wisdom"),
    "magic_mouth": _s("Magic Mouth", 2, "BW", 
        "An object speaks a message of up to 25 words when what you named happens near it.", ritual=True),
    "animate_dead": _s("Animate Dead", 3, "CW", 
        "A skeleton rises from a pile of bones and serves you until your next long rest: it "
        "fights beside you. Two more for each slot level above 3rd.", span="day", now=True, up="1d1"),
    "glyph_of_warding": _s("Glyph of Warding", 3, "BCW", 
        "A hidden glyph on a door, a lid or a floor bursts for 5d8, or lets loose a stored "
        "spell, when somebody sets it off. It takes an hour to draw."),
    "magic_circle": _s("Magic Circle", 3, "CPKW", 
        "A ring of silver and salt that one kind of being, such as fiends or the undead, can't "
        "cross for an hour.", span="hour"),
    "meld_into_stone": _s("Meld into Stone", 3, "CDR", 
        "You step into a stone big enough to hold you, and stay there unseen for up to eight "
        "hours.", ritual=True, span="hour"),
    "nondetection": _s("Nondetection", 3, "BRW", 
        "For eight hours no divination finds a friend, a thing or a place, and no scrying sees "
        "it.", span="day", who="ally"),
    "plant_growth": _s("Plant Growth", 3, "BDR", 
        "Plants for 100 feet around grow so thick that everyone else crawls; or eight hours of "
        "work make the land for half a mile bear double for a year."),
    "private_sanctum": _s("Private Sanctum", 4, "W", 
        "For a day no sound, sight or magic gets into or out of a place you ward, as you "
        "choose.", span="day"),
    "secret_chest": _s("Secret Chest", 4, "W", 
        "A chest worth 5,000 gp and all that's in it waits on the Ethereal Plane until you call "
        "it back with its tiny copy."),
    "awaken": _s("Awaken", 5, "BD", 
        "After eight hours a beast or a plant can think and speak. It's your friend for a "
        "month, and then judges you by how you treated it."),
    "creation": _s("Creation", 5, "SW", 
        "You pull an object of no more than 5 feet out of shadow. Cloth or wood lasts a day, "
        "stone or crystal 12 hours, gold an hour, gems ten minutes.", span="day"),
    "hallow": _s("Hallow", 5, "C", 
        "A day of prayer makes a place holy, or unholy: fiends, fey, the undead and their like "
        "can't enter it, and it can carry a second blessing."),
    "modify_memory": _s("Modify Memory", 5, "BW", 
        "Somebody who fails a Wisdom save forgets, or remembers otherwise, up to ten minutes of "
        "the last day.", focus=True, span="scene", save="wisdom"),
    "planar_binding": _s("Planar Binding", 5, "BCDKW", 
        "A celestial, an elemental, a fey or a fiend that fails a Charisma save serves you for "
        "a day. It takes an hour, so it has to be held in place.", save="charisma"),
    "reincarnate": _s("Reincarnate", 5, "D", 
        "A friend dead for no more than ten days lives again in a new body, of whatever folk "
        "the magic picks.", now=True),
    "raise_dead": _s("Raise Dead", 5, "BCP", 
        "A friend dead for no more than ten days lives again with 1 HP, and is weak for four "
        "days.", now=True),
    "seeming": _s("Seeming", 5, "BSW", 
        "For eight hours your whole party looks like somebody else: faces, clothes, armour.", span="day", who="party"),
    "tree_stride": _s("Tree Stride", 5, "DR", 
        "For a minute you walk into one tree and out of another of its kind within 500 feet.", focus=True, span="scene"),
    "wall_of_force": _s("Wall of Force", 5, "W", 
        "An unseen wall that nothing gets through, for ten minutes: across a passage, over a "
        "door, or a dome over your heads.", focus=True, span="scene"),
    "wall_of_stone": _s("Wall of Stone", 5, "DSW", 
        "A wall or a bridge of solid stone grows where you point. Hold it for ten minutes and "
        "it stays for good.", focus=True, span="scene"),
    "contingency": _s("Contingency", 6, "W", 
        "A spell of 5th level or lower is laid on yourself, to go off by itself when what you "
        "name happens, within ten days.", span="day"),
    "create_undead": _s("Create Undead", 6, "CKW", 
        "At night three ghouls rise from as many bodies and serve you until your next long "
        "rest: they fight beside you. One more for each slot level above 6th.", span="day", now=True, up="1d1"),
    "forbiddance": _s("Forbiddance", 6, "C", 
        "For a day nobody teleports into a place you ward, and the kinds of being you name burn "
        "there.", ritual=True, span="day"),
    "guards_and_wards": _s("Guards and Wards", 6, "BW", 
        "A whole building is warded for a day: fog in the halls, locked doors, webs on the "
        "stairs, and lights that dance.", span="day"),
    "instant_summons": _s("Instant Summons", 6, "W", 
        "A thing you marked beforehand is in your hand when you crush a sapphire, wherever it "
        "was.", ritual=True),
    "magic_jar": _s("Magic Jar", 6, "W", 
        "Your soul waits in a gem and takes over the body of somebody who fails a Charisma "
        "save.", span="hour", save="charisma"),
    "move_earth": _s("Move Earth", 6, "DSW", 
        "For two hours the soil obeys: you raise hills, dig ditches or bring down banks, a "
        "piece every ten minutes.", focus=True, span="hour"),
    "planar_ally": _s("Planar Ally", 6, "C", 
        "Your god sends a celestial, an elemental or a fiend. It names its price for the help "
        "you ask for."),
    "programmed_illusion": _s("Programmed Illusion", 6, "BW", 
        "A scene of up to five minutes, with sound, that plays by itself whenever what you name "
        "happens."),
    "forcecage": _s("Forcecage", 7, "BKW", 
        "A cage or a box of force holds whoever is inside for an hour. Nothing gets out, unless "
        "it teleports and makes a Charisma save.", focus=True, span="hour"),
    "magnificent_mansion": _s("Magnificent Mansion", 7, "BW", 
        "A door opens on a mansion of your own with a hundred servants and a feast laid out, "
        "for a day. A long rest there is safe.", span="day", now=True),
    "mirage_arcane": _s("Mirage Arcane", 7, "BDW", 
        "For ten days the land for a mile looks, sounds and even feels like another kind of "
        "place.", span="day"),
    "project_image": _s("Project Image", 7, "BW", 
        "A double of you stands anywhere you have seen within 500 miles. You see, hear and "
        "speak through it.", focus=True, span="day"),
    "resurrection": _s("Resurrection", 7, "BC", 
        "A friend dead for no more than a century lives again and whole, and is weak for four "
        "days.", now=True),
    "sequester": _s("Sequester", 7, "W", 
        "A thing or a willing creature is hidden from every eye and every spell, and doesn't "
        "age, until what you name happens."),
    "simulacrum": _s("Simulacrum", 7, "W", 
        "Twelve hours' work with snow and ruby dust make a copy of a creature. It has half the "
        "hit points, obeys you, and never heals by resting."),
    "symbol": _s("Symbol", 7, "BCDW", 
        "A deadly rune: whoever sets it off brings death, fear, sleep, pain, madness or despair "
        "on everyone near."),
    "animal_shapes": _s("Animal Shapes", 8, "D", 
        "For a day your whole party goes about as beasts, and may change into others.", span="day", who="party"),
    "antimagic_field": _s("Antimagic Field", 8, "CW", 
        "For an hour no magic works within 10 feet of you: no spells, no potions, no enchanted "
        "steel.", focus=True, span="hour"),
    "antipathy_sympathy": _s("Antipathy/Sympathy", 8, "BDW", 
        "For ten days a kind of creature can't bear to come near a thing or a place, or can't "
        "bear to leave it.", span="day"),
    "clone": _s("Clone", 8, "W", 
        "A body of your own grows in a vessel for 120 days. If you die, your soul wakes up in "
        "it."),
    "demiplane": _s("Demiplane", 8, "SKW", 
        "A door in a wall opens on a bare stone room that belongs to you alone, for an hour.", span="hour"),
    "tsunami": _s("Tsunami", 8, "D", 
        "A wall of water 300 feet high rolls on for six rounds and takes along whatever stands "
        "in its way.", focus=True, span="scene", save="strength"),
    "astral_projection": _s("Astral Projection", 9, "CKW", 
        "You and up to eight friends travel the Astral Plane while your bodies sleep. A silver "
        "cord leads home.", who="party"),
    "imprisonment": _s("Imprisonment", 9, "KW", 
        "Somebody who fails a Wisdom save is locked away for good: under the earth, in chains, "
        "in a gem, asleep. You name what would set them free.", save="wisdom"),
    "shapechange": _s("Shapechange", 9, "DW", 
        "For an hour you are any creature you have seen, as strong as your own level, and may "
        "change again each turn.", focus=True, span="hour"),
    "time_stop": _s("Time Stop", 9, "SW", 
        "Time stands still for everyone but you, for 1d4 + 1 turns, or until you touch somebody "
        "else.", dice="1d4+1"),
    "true_resurrection": _s("True Resurrection", 9, "CD", 
        "A friend dead for no more than two centuries lives again, whole and well, even with no "
        "body left.", now=True),
}  # fmt: skip

# Fighting spells that do their work just as well before one starts. The game casts these at once.
READY_MAGIC = ("mage_armor", "false_life", "death_ward", "aid", "lesser_restoration", "find_steed")
# Fighting spells the GM narrates in the story: what they do there.
IN_THE_STORY = {
    "polymorph": "For up to an hour, while the caster concentrates, a creature is a beast no mightier than itself: its body, "
    "its senses, no words and no spells, and its own mind. Somebody unwilling gets a Wisdom save.",
    "invisibility": "They vanish from sight for an hour, or until they attack or cast a spell.",
    "misty_step": "They step through silver mist to a spot in sight within 30 feet.",
    "find_steed": "A loyal spirit steed carries you, and fights beside you, until it falls. Cast it again to have it back.",
    "fog_cloud": "Thick fog fills a 20-foot sphere for up to an hour: nobody sees in, out or through it.",
    "darkness": "Magical darkness fills a 15-foot sphere for ten minutes. Not even darkvision sees through it.",
    "expeditious_retreat": "They run twice as fast for ten minutes.",
    "dispel_magic": "Ends the spells of 3rd level or lower on one creature, thing or place. A stronger one ends on a "
    "check of the caster's ability against 10 plus its level.",
    "gust_of_wind": "A strong wind blows from them in a line 60 feet long for a minute: it scatters gas, puts out torches "
    "and pushes people back.",
    "mislead": "They vanish, and a double takes their place for an hour. It goes and talks as they like.",
    "earthquake": "The ground shakes for a minute in a circle 200 feet across: cracks open and buildings come down.",
    "reverse_gravity": "Everything in a circle 100 feet across falls upward for a minute.",
    "true_polymorph": "A creature becomes another creature or a thing, or a thing a creature. Held for an hour, it lasts.",
    "silence": "No sound passes in or out of a 20-foot sphere for ten minutes.",
}

EVERY_SPELL: dict[str, Spell] = {
    **{key: spell for key, spell in SPELLS.items() if not spell.power}, **STORY,
}  # fmt: skip


def rituals() -> frozenset[str]:
    return frozenset(key for key, spell in STORY.items() if spell.ritual)


def on_story_list(key: str, character_class: str) -> bool:
    return CLASS_LETTERS.get(character_class, "-") in EVERY_SPELL[key].classes
