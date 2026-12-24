from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=6,
    title="Wolves of the Pale March",
    tone="cold, bleak frontier fantasy",
    setting="Snowbound border keeps where the winter has lasted three years and the wolves have "
    "learned to speak.",
    kind="winter frontier, wolves and old bargains",
    level=5,
    blurb="The wolves came to the gate of Harrock Keep under a white flag and asked, in good "
    "grammar, for the return of something the garrison swears it hasn't got.",
    parts=(
        Part(
            "A Wolf at the Gate",
            "Hear what the wolves want of Harrock Keep.",
            "Harrock Keep: ninety soldiers, forty villagers, a third winter. An old she-wolf sits "
            "outside bowshot with a rag on a stick and asks for 'the coat'. Captain Ferro wants "
            "her shot. She gives them until the full moon, three nights away. Before dawn wolves "
            "take the last sheep without touching the shepherd's boy.",
            read="She is sitting very upright in the snow, as if she'd been told that was how it "
            "was done. 'Good evening,' says the wolf.",
            people=(
                "Captain Lucan Ferro - brave, frozen, has stopped asking for help",
                "Grandmother Ash - the old she-wolf, courteous, tired of burying cubs",
                "Mirel - the cook, knows everybody's secrets, waters the soup",
            ),
            places=("the gate", "the wall walk", "the crowded great hall"),
            checks=(
                "Insight 13: she is as frightened of the moon as they are",
                "Animal Handling 12 or Nature 13: this isn't one pack, it's nine",
                "Persuasion 13 stops a crossbowman",
            ),
            foes=(Foe("wolves", "young wolves who don't hold with talking"),),
            treasure=("boots of the winterlands from the armoury, on loan",),
            secrets=(
                "A white coat hangs in the captain's chest. His wife Ilse left it when she died",
                "It is a wolf's skin, and hers",
            ),
            leads=("Mirel: the captain's wife walked in out of a snowstorm eleven years ago",),
            ends="the hero learns of the captain's wife and her coat",
        ),
        Part(
            "The Captain's Daughter",
            "Find out who the coat belongs to now.",
            "Ilse's daughter Runa is ten and sleeps badly. She hears the wolves understand each "
            "other. She has tried the coat on once, and it fitted. The captain knows and has told "
            "nobody. A trapper with dogs, Gorm Tallow, has guessed, and there's a price on "
            "speaking wolves.",
            read="The girl on the stairs has bare feet and no gooseflesh. 'They aren't howling,' "
            "she says. 'They're counting.'",
            people=(
                "Runa Ferro - ten, serious, wants somebody to stop deciding for her",
                "Gorm Tallow - trapper, friendly, sells pelts that used to talk",
                "Captain Ferro - can be brought to tell the truth in the dark",
            ),
            places=("the captain's rooms", "the kennels", "the frozen chapel with Ilse's grave"),
            checks=(
                "Investigation 13 in the captain's chest",
                "Persuasion 14 with the captain, 11 with Runa in the room",
                "Perception 13: Tallow's men have marked the postern door",
            ),
            foes=(Foe("raiders", "Tallow's men, who come for the girl at night"),),
            treasure=("Tallow's strongbox, 85 gp", "potion of cold resistance"),
            secrets=(
                "Ilse was the Winter King's daughter. The winter is his grief, and his search",
                "He thinks she is alive and kept from him",
            ),
            leads=("Grandmother Ash will guide Runa, or somebody she trusts, to the King",),
            ends="somebody sets out for the north with the coat or the girl, or both",
        ),
        Part(
            "The Long White",
            "Cross the March to the Winter King's hall.",
            "Three days on foot with wolves for guides who find people slow and funny. Snow-blind "
            "plains, a lake that sings, a watchtower whose last garrison froze at cards. Tallow "
            "follows. The wolves tell stories at night and expect one in return; a good one earns "
            "a name among the nine packs.",
            read="No horizon today. The wolf in front turns her head. 'Put your feet where I put "
            "mine,' she says. 'It isn't manners. It's the lake.'",
            people=(
                "Grandmother Ash - knows she won't come back from this",
                "Lopes-in-Front - a young wolf, thinks the hero smells of soup",
            ),
            places=("the singing lake", "Fifth Tower", "the wolves' winter ground"),
            checks=(
                "Survival 14, or a day lost and a level of exhaustion",
                "Performance or Persuasion 13 for the story",
                "Dexterity save 14 when the lake ice goes",
            ),
            foes=(
                Foe("wolves", "a pack that has forgotten how to speak"),
                Foe("raiders", "Tallow's hunters, on snowshoes"),
            ),
            treasure=("Fifth Tower: 60 gp on the card table, a +1 longbow",),
            secrets=("The longer the winter lasts, the more wolves forget their words again",),
            leads=("Beyond the last standing stone the snow falls upwards",),
            ends="the hero passes the last standing stone",
        ),
        Part(
            "The Hall Where Snow Falls Up",
            "Stand before the Winter King.",
            "A hall of ice with a feast laid for a wedding eleven years late. The court is made "
            "of frost and habit. By the rules of the house a guest may ask one question a night "
            "and must answer one. The King is huge, polite and nowhere near sane. If he is shown "
            "the coat, he asks where she is.",
            read="Snow lifts off the floor and drifts up into the dark. Two hundred guests turn "
            "their heads, and it sounds like a lake cracking.",
            people=(
                "The Winter King - grief with a crown on; keeps his word to the letter",
                "The Steward - an icicle in livery, helpful for a price",
            ),
            places=("the feast hall", "the empty bride's room", "the well of winters"),
            checks=(
                "History or Arcana 13: guest-right binds him while the hero has eaten his salt",
                "Persuasion 15 to tell him she is dead, and live",
                "Investigation 14 in the bride's room: Ilse's letter to her father, never sent",
            ),
            foes=(Foe("haunted", "guests of frost, when guest-right breaks"),),
            treasure=("Ilse's letter", "a cup of ice that doesn't melt, worth 150 gp"),
            secrets=("The letter says: 'I was not taken. I was happy. Let it be spring.'",),
            leads=(
                "He won't believe it until it's read to him by someone of her blood, or at her "
                "grave",
            ),
            ends="the King knows, or the hero must flee the hall",
        ),
        Part(
            "Full Moon at Harrock",
            "End the winter, before the packs reach the wall.",
            "Everything meets at the keep under the moon: nine packs, ninety soldiers, Tallow, a "
            "captain on the wall and the King walking down out of the north with the storm behind "
            "him. The letter read at Ilse's grave can end it. So can killing a season, if the "
            "hero dares. Runa has the coat in her arms and has not decided.",
            read="The snow stops in the air. Between one torch and the next he is there, taller "
            "than the gate, looking at a small grave with a jar of dried flowers on it.",
            people=(
                "Runa Ferro - whatever she chooses must be her own choice",
                "The Winter King - would like to know what her favourite flower was",
                "Captain Ferro - finally opens the gate",
            ),
            places=("the gate", "the chapel yard", "the field of wolves"),
            checks=(
                "Performance or Persuasion 15 to read it so that he hears",
                "Intimidation 14 to hold the crossbows",
                "Athletics 14 in the wind",
            ),
            foes=(
                Foe("raiders", "Gorm Tallow and what he has left", name="Gorm Tallow", boss=True),
                Foe(
                    "giants", "the King, if it comes to killing", name="the Winter King", boss=True
                ),
            ),
            treasure=(
                "cloak of the bat, once Ilse's travelling cloak",
                "the King's thanks: a white opal, 200 gp",
            ),
            secrets=("If he's killed, winter ends, and next year nobody makes it stop",),
            leads=("Water starts to drip from the gatehouse",),
            ends="the winter breaks, or has a new king",
        ),
        Part(
            "Mud",
            "See the thaw.",
            "The aftermath. Mud, floods, crocuses, lost boots. Wolves and soldiers share the "
            "sheep that are left and argue about it. Runa has a place in two houses. The captain "
            "sleeps for two days.",
            people=(
                "Lopes-in-Front - practising the word 'spring'",
                "Mirel - has started putting meat in the soup",
            ),
            leads=("The flood has uncovered the roof of a drowned temple down the valley",),
        ),
    ),
)
