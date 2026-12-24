from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=8,
    title="The Gilded Bazaar",
    tone="lively, colourful and scheming",
    setting="A sprawling desert market city where anything can be bought, including names, "
    "memories and the last breath of a djinn.",
    kind="a heist in a desert market",
    level=7,
    blurb="Somebody has sold your name. It's in a glass jar in the auction of the House of Weights, "
    "in four days, and people are beginning to forget to call you by it.",
    parts=(
        Part(
            "A Name for Sale",
            "Find out who sold your name, and to whom.",
            "The city of Qasr Amun, ten thousand stalls under awnings. The hero's name slips: an "
            "innkeeper can't write it down, a friend hesitates. A letter-writer explains: it has "
            "been sold. Names go to auction at the House of Weights, and the owner of a name may "
            "give its bearer orders. Four days. Let the player enjoy the market first.",
            read="Saffron, brass, a camel with opinions. 'And what name shall I put?' asks the "
            "letter-writer, and dips her pen. You open your mouth. It takes a moment too long.",
            people=(
                "Yasmin al-Habra - letter-writer, sharp, deals in small favours",
                "Uncle Dov - sells memories in vials, samples free",
                "The Weigher - masked master of the House of Weights",
            ),
            places=("the Street of Pens", "the memory stalls", "the House of Weights"),
            checks=(
                "Persuasion 13 or 15 gp for Yasmin's whole explanation",
                "Investigation 14: the seller signed with a merchant's mark, a scorpion in a cup",
                "Charisma save 13 when somebody first tries the name on the hero",
            ),
            foes=(Foe("raiders", "porters paid to see how the hero fights"),),
            treasure=("a vial of somebody's happiest afternoon", "a letter of credit for 50 gp"),
            secrets=(
                "The seller is Samir Vesh, an old acquaintance the hero can't quite recall: "
                "he bought that memory too",
            ),
            leads=("The scorpion in a cup is the sign of a wine house by the east gate",),
            ends="the hero knows of the auction and of Samir Vesh",
        ),
        Part(
            "The Scorpion and Cup",
            "Make Samir Vesh explain himself.",
            "Samir runs a wine house, a debt and a bad conscience. He sold the name to buy his "
            "brother's out of the same auction last year. He'll help, or run, or both. He knows "
            "the House: a tower without doors, scales that weigh truth, a vault below kept by a "
            "djinn who has one breath left. It'll take a crew.",
            read="The wine house is shut, at noon, in a street that never shuts. Somebody inside "
            "is moving furniture against the door.",
            people=(
                "Samir Vesh - charming, guilty, owes everybody",
                "Hanneke the Ladder - climber, seven feet tall, bored",
                "Brass Teeth - a locksmith who only works for stories",
            ),
            places=("the wine house", "its cellar full of other people's names", "the roofs"),
            checks=(
                "Insight 13 through Samir's first three stories",
                "Intimidation or Persuasion 13 to get the plan of the tower",
                "Performance 13 for Brass Teeth",
            ),
            foes=(Foe("raiders", "debt collectors who arrive at the worst moment"),),
            treasure=("a plan of the House of Weights", "hat of disguise, Samir's peace offering"),
            secrets=("The Weigher has no name left either, and buys names to find one that fits",),
            leads=("There are three ways in: as a buyer, as goods, or over the roofs",),
            ends="the hero has a crew and a plan",
        ),
        Part(
            "The Night Market",
            "Get what the plan needs.",
            "Two nights to prepare. Three errands, each a scene, in any order: an invitation (won "
            "at cards from a djinn's lawyer), a weight that weighs nothing (from a tomb robber "
            "under the Bronze Steps), and a true thing to put on the scales (which costs the "
            "hero a secret said aloud). Rivals shop for the same.",
            read="After midnight the awnings are turned inside out, and their undersides are "
            "painted with stars. Prices are whispered. Nobody is selling fruit.",
            people=(
                "Advocate Suleyma - a djinn's lawyer, never loses at cards, hates it",
                "Pockets - tomb robber, twelve, knows each step under the city",
                "Lady Ferouze - collector, means to buy the hero's name herself",
            ),
            places=("the card table under the fig tree", "the tomb under the Bronze Steps"),
            checks=(
                "Deception 14 at cards, or Insight 14 to see what Suleyma really wants",
                "Perception 14 in the tomb: the floor is a scale",
                "Persuasion 14 to make Lady Ferouze an ally rather than a bidder",
            ),
            foes=(Foe("desert", "what sleeps on the tomb's scales"),),
            treasure=("the invitation", "a featherweight of black gold", "110 gp from the tomb"),
            secrets=(
                "Suleyma's client is the djinn in the vault. She has been trying to free him "
                "for ninety years, legally",
            ),
            leads=("The auction opens at moonrise tomorrow",),
            ends="the hero is ready, or out of time",
        ),
        Part(
            "The House of Weights",
            "Steal back your name.",
            "The auction: masks, sherbet, a hundred of the worst rich people in the world. "
            "Upstairs they bid; the lots wait in glass below. Play the plan, then break it: "
            "somebody bids on the hero's name early, or Samir gets cold feet, or the scales are "
            "changed. Things go loud or don't. Every jar down there is a person.",
            read="Lot nineteen is a small round jar with a cork. The label has your name on it, "
            "and you cannot read it.",
            people=(
                "The Weigher - calm voice, empty mask, never lies",
                "Azhar - the djinn of the vault, thin as smoke, very dry humour",
                "Lady Ferouze - paddle raised",
            ),
            places=("the auction hall", "the stair of scales", "the vault of jars"),
            checks=(
                "Stealth 15 on the stair; each step weighs you",
                "Sleight of Hand 15 for a jar while people watch",
                "Charisma save 15 when the Weigher speaks the hero's name",
            ),
            foes=(Foe("clockwork", "the House's brass bailiffs"),),
            treasure=("your own name", "a jar or two of others'", "ring of evasion, lot seven"),
            secrets=(
                "Azhar's last breath would free every name in the vault, and end him",
                "Suleyma's paper needs one signature: the Weigher's true name",
            ),
            leads=("The Weigher closes the tower. The way out is through the sand cellar",),
            ends="the hero has their name, or has lost it",
        ),
        Part(
            "What a Name Weighs",
            "Settle accounts with the Weigher.",
            "In the sand cellar the Weigher takes off the mask. There's nobody there. Every name "
            "they ever bought is tried on and thrown away. They could be destroyed; they could be "
            "given a name, a real one, by someone who means it; they could be tricked by "
            "Suleyma's paper. Azhar offers his breath. Somebody pays, whichever it is.",
            read="Sand runs upward in the glass walls. Behind the mask is the place where a face "
            "would go.",
            people=(
                "The Weigher - wants, more than anything, to be called something",
                "Azhar - 'I have been saving it. One likes to choose the occasion.'",
            ),
            places=("the sand cellar", "the great scale"),
            checks=(
                "Persuasion 16 or a truly good name given kindly",
                "Arcana 15 to break the great scale",
                "Dexterity save 15 as the glass goes",
            ),
            foes=(
                Foe(
                    "cult",
                    "the Weigher, wearing somebody dreadful's name",
                    name="the Weigher",
                    boss=True,
                ),
                Foe("desert", "the sand itself, and what is in it"),
            ),
            treasure=("wand of binding", "gold in the scale pans, 300 gp"),
            secrets=("If the Weigher is named, the House must give back all it holds",),
            leads=("Ten thousand people are about to remember something",),
            ends="the House of Weights falls, closes or changes hands",
        ),
        Part(
            "Morning in the Street of Pens",
            "Buy breakfast under your own name.",
            "The aftermath. All over the city people stop in the street and say a word they had "
            "lost. Samir has a brother again and a great many debts. Yasmin writes the hero's "
            "name, with a flourish, and charges for it.",
            people=(
                "Yasmin al-Habra - has begun a very long list",
                "Uncle Dov - out of business, relieved",
            ),
            leads=("One of the freed names belongs to a girl promised to the Green King",),
        ),
    ),
)
