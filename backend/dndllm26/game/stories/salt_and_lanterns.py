from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=2,
    title="Salt and Lanterns",
    tone="swashbuckling, warm and witty",
    setting="A harbour town of smugglers and lamplighters, where the lighthouse keeper vanished "
    "the night a ghost ship came in.",
    kind="harbour mystery with smugglers",
    level=1,
    blurb="The lighthouse went dark, a ship with no crew sailed in on the tide, and everybody in "
    "town has a story about where they were that night. Some of the stories are true.",
    parts=(
        Part(
            "The Ship with No Crew",
            "Find out what came in with the ghost ship.",
            "The town of Lanternmouth wakes to a schooner on the sandbar, the Patient Margit, sails "
            "set, supper laid, nobody aboard. The harbourmaster will pay for a look before the "
            "tide takes her at noon. In the hold are forty empty lamp-oil casks that never held "
            "oil, and something that got in through the hull and hasn't left.",
            read="She sits on the bar as neat as a toy, every sail set and drawing. There are "
            "eight bowls on the galley table. The soup in them is still warm.",
            people=(
                "Harbourmaster Odile Crake - brisk, broke, hates paperwork about the dead",
                "Finnick Bow - ferryman, talks without stopping, sees everything",
            ),
            places=("the Patient Margit on the sandbar", "the harbour office", "the fish quay"),
            checks=(
                "Perception 12: wet footprints lead off the ship, not on",
                "Investigation 13: false bottoms in the casks, dusted with green powder",
                "Survival 11 to judge the tide",
            ),
            foes=(Foe("deep", "a thing coiled in the bilge"),),
            treasure=("the captain's purse, 8 gp", "a cask stave stamped with a small lantern"),
            secrets=(
                "The crew went ashore by boat, alive, and are hiding in town",
                "The powder is witchlight: it burns green and ships steer by it",
            ),
            leads=(
                "The lantern stamp is the lamplighters' own mark",
                "The lighthouse was dark all night, and its keeper, Josune Hale, is missing",
            ),
            ends="the hero follows the lantern mark or goes up to the lighthouse",
        ),
        Part(
            "The Dark Lighthouse",
            "Find the missing keeper, Josune Hale.",
            "The door is locked from inside and the great lamp has been put out with sand, not "
            "wind. Josune left in a hurry by the rope on the seaward side. Her logbook notes a "
            "green light on Gull Rock every new moon for a year. A nervous lamplighter arrives to "
            "burn the book while the hero is there.",
            read="A hundred and twelve steps, and at the top a lamp the size of a cart, choked "
            "with sand. One pane is open to the wind. A rope hangs out of it.",
            people=(
                "Tobiah Wren - young lamplighter, sent to burn the log, bad at it",
                "Josune Hale - keeper, stubborn, honest; not here",
            ),
            places=("the lamp room", "the keeper's kitchen", "the rope down to the rocks"),
            checks=(
                "Investigation 12 finds the log under the oil tray",
                "Athletics 13 down the rope to a cleft with a boat ring",
                "Intimidation or Persuasion 11: Tobiah was sent by the Guildmistress",
            ),
            foes=(Foe("raiders", "two smugglers waiting at the foot of the rocks"),),
            treasure=("Josune's logbook", "goggles of night, left on the hook"),
            secrets=("Josune put the light out herself, to wreck the smugglers' ship",),
            leads=(
                "The log's last line: 'I will ask Perpetua to her face'",
                "Guildmistress Perpetua Vane gives a lantern feast tonight",
            ),
            ends="the hero learns that the Guildmistress is in it, or that Gull Rock is watched",
        ),
        Part(
            "The Lantern Feast",
            "Get the truth out of the Lamplighters' Guild.",
            "The guildhall is hung with a thousand lanterns and all of Lanternmouth is dancing. "
            "Somewhere here are eight sailors in borrowed clothes, a ledger, and Perpetua Vane, "
            "who is delightful. The hero can dance, eavesdrop, cheat at cards, pick a study door "
            "or simply ask. She sold witchlight to keep the lamps burning when the town stopped "
            "paying for oil.",
            read="Light everywhere: paper fish, paper moons, a paper whale over the band. A "
            "woman in yellow raises a glass to you across the room, as if she'd been waiting.",
            people=(
                "Perpetua Vane - Guildmistress, sixty, witty; loves the town, lies to it",
                "Captain Ruy Marchetti - of the Patient Margit, in a waiter's jacket",
                "Lady Sabeth Orne - pays for the trade and wants no witnesses",
            ),
            places=("the great hall", "the card room", "Perpetua's study upstairs"),
            checks=(
                "Performance 12 on the floor gets the hero a dance and a question",
                "Sleight of Hand 14 for the study key",
                "Insight 13: Perpetua doesn't know where Josune is, and it frightens her",
            ),
            foes=(Foe("raiders", "Lady Orne's footmen, out in the yard"),),
            treasure=("the second ledger", "a silver lantern pin worth 15 gp"),
            secrets=("Lady Orne has Josune on Gull Rock and means her to drown at high water",),
            leads=("Marchetti will row the hero to Gull Rock for a promise of safety",),
            ends="the hero learns where Josune is held",
        ),
        Part(
            "Gull Rock",
            "Bring Josune Hale back before high water.",
            "A black tooth of rock with a cave that floods. Lady Orne's people pack witchlight "
            "there. Josune is chained at the tide line and very rude about it. Green light brings "
            "ships, and it has also brought something from the deep that likes to look at it. "
            "Water rises through the whole scene; make time felt.",
            read="Green light breathes in the mouth of the cave. Each wave that goes in comes "
            "out a little later, and a little higher.",
            people=(
                "Josune Hale - chained, soaked, already has a plan",
                "Edda Rusk - Orne's foreman, will leave if she can leave paid",
            ),
            places=("the landing", "the packing cave", "the tide pool"),
            checks=(
                "Athletics 13 against the swell",
                "Sleight of Hand 13 or Athletics 15 for the chain",
                "Arcana 12: smother the witchlight and the thing below loses interest",
            ),
            foes=(
                Foe("raiders", "the packing crew"),
                Foe("deep", "the thing that watches the light", boss=True),
            ),
            treasure=("60 gp in Orne's strongbox", "potion of water breathing"),
            secrets=("Josune will not testify against Perpetua unless she's asked kindly",),
            leads=("Orne's own ship, the Quiet Word, is due at midnight",),
            ends="Josune is free, or lost, and the hero is off the rock",
        ),
        Part(
            "The Light at Midnight",
            "Decide who steers by the light tonight.",
            "Orne's ship comes in for the last cargo. Lit, the lighthouse guides her safely to the "
            "smugglers' cove; dark, she strikes the bar. The hero can light it, move it, trick the "
            "ship into the harbour and the harbourmaster's arms, board her in the dark or make a "
            "deal. A chase over rooftops or decks suits this.",
            read="Out past the bar a shape with no lights is feeling its way in. Behind you the "
            "great lamp is full of clean oil, and Josune is holding out the taper.",
            people=(
                "Lady Sabeth Orne - cornered, elegant, dangerous",
                "Perpetua Vane - will do the right thing if somebody gives her a way to",
            ),
            places=("the lamp room", "the bar", "the deck of the Quiet Word"),
            checks=(
                "Survival or Nature 13 to shift the light and bring the ship to harbour",
                "Acrobatics 13 in the rigging",
                "Persuasion 14 gets Perpetua to stand up before the town",
            ),
            foes=(Foe("raiders", "Orne herself", name="Lady Orne", boss=True),),
            treasure=("cloak of the manta ray", "Orne's rings, 80 gp the lot"),
            secrets=("Half the town council drank Orne's brandy, and she kept receipts",),
            leads=("Whoever lights the lamp tomorrow will need paying",),
            ends="the Quiet Word is caught, wrecked or gone",
        ),
        Part(
            "Oil for the Lamps",
            "See Lanternmouth into the morning.",
            "The aftermath. The town must pay for its light or go dark; Perpetua may be forgiven, "
            "jailed or elected. Marchetti's crew want a new cook. There is breakfast on the quay "
            "and everybody has a story about where they were last night, most with the hero in it.",
            people=("Josune Hale - offers a room at the top of a hundred and twelve steps",),
            leads=("A peddler from the fens says the dead there have started to knock",),
        ),
    ),
)
