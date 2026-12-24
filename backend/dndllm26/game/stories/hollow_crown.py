from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=10,
    title="The Hollow Crown",
    tone="grim political intrigue",
    setting="A kingdom whose old king died without an heir; three noble houses circle the throne, "
    "and something under the palace is waking.",
    kind="court intrigue over an empty throne",
    level=10,
    blurb="The king left no heir, three families with armies, and a sealed letter addressed to you. "
    "You never met him.",
    parts=(
        Part(
            "The King's Letter",
            "Learn why a dead king wrote to you.",
            "Vessmark, capital of Vess, all in black. The late king Aldric's chancellor hands the "
            "hero a letter: 'You owe nobody here anything. Find out who killed me before they "
            "crown him.' It names the hero Speaker of the Vigil: for nine days they may go "
            "anywhere and ask anyone. Three houses want that seal. Someone tries for it tonight.",
            read="They've draped the statues. In the great square two hundred thousand people are "
            "making no noise at all.",
            people=(
                "Chancellor Griet Vandermeer - loyal, precise, already packed for prison",
                "Duke Radomir Sard - soldier; would be a hard king and an honest one",
                "Lady Isaura Quennell - richest woman in Vess; owns the debts of the other two",
                "Prince-Bishop Anselm Crewe - warm hands; knows what is under the palace",
            ),
            places=("the lying-in-state", "the Speaker's rooms", "the square"),
            checks=(
                "Medicine 15 at the bier: the king didn't bleed when he was cut",
                "Insight 15 at three introductions",
                "Perception 15 for the man on the balcony",
            ),
            foes=(Foe("raiders", "professionals, after the seal"),),
            treasure=("the Speaker's seal", "100 gp expenses, itemised"),
            secrets=(
                "King Aldric had been dead for eleven years. Something wore him",
                "He wrote the letter in the one hour it slept",
            ),
            leads=("The king's physician resigned the night before he died, and vanished",),
            ends="the hero begins the inquiry",
        ),
        Part(
            "Three Houses",
            "Find out what each house has to hide.",
            "Three houses, three evenings, in any order. Sard has troops hidden in the grain "
            "barges. Quennell has bought the crown jewels, and they're glass. Crewe holds a "
            "service every night for something that isn't God. Each will tell the hero the others' "
            "secret in return for a promise. Promises made here come due in the last part.",
            read="A dinner for forty with two empty chairs. One is the king's. The other has your "
            "name on it, and everybody has noticed.",
            people=(
                "Captain Jelena Sard - the duke's daughter, doubts the barges",
                "Milo Quennell - Isaura's nephew, gambles, talks",
                "Sister Pascoe - sings at Crewe's night service, wants to stop",
            ),
            places=(
                "the Sard barracks and barges",
                "the Quennell bank",
                "the bishop's crypt chapel",
            ),
            checks=(
                "Stealth 15 aboard the barges",
                "Investigation 15 in the ledgers: payments to 'the Tenant'",
                "Religion 15 to follow the night service: it's a lullaby",
            ),
            foes=(Foe("soldiers", "house guards, if the hero is found where they shouldn't be"),),
            treasure=(
                "one true crown jewel, 400 gp",
                "cloak of displacement from the Quennell vault",
            ),
            secrets=("All three houses know about the Tenant. All three think they can use it",),
            leads=("Pascoe knows where the physician is: walled up, alive, under the chapel",),
            ends="the hero has heard of the Tenant, from any of them",
        ),
        Part(
            "The Physician's Hour",
            "Hear what the king's physician knows.",
            "Doctor Linus Wray, behind a wall with a slot for bread, is delighted to have company. "
            "He explains the Tenant: every king of Vess is hollowed out at his crowning and "
            "something sits inside, wise and patient. It built the roads and won the wars. Aldric "
            "fought it for eleven years, and Wray helped him to die in the only hour it slept. It "
            "has no body now. In five days there is a coronation.",
            read="A brick is missing at the height of your chest. An eye arrives in the hole. "
            "'Oh, good,' it says. 'Are you real?'",
            people=("Doctor Linus Wray - killed a king out of kindness; would do it again",),
            places=("the walled cell", "the crypt of hollow kings, each with a seam in the back"),
            checks=(
                "Persuasion 14 to calm him, Medicine 15 to follow him",
                "Athletics 15 for the wall",
                "Investigation 15 in the crypt: the first king's coffin is empty",
            ),
            foes=(Foe("haunted", "what the kings left behind"),),
            treasure=("Wray's notebook", "potion of mind reading"),
            secrets=(
                "The crown is the door. Without it the Tenant can't move in",
                "The first king wasn't hollowed. He is the Tenant",
            ),
            leads=("The true crown isn't in the treasury. Quennell's is glass. So where is it?",),
            ends="the hero knows that the crown is the danger",
        ),
        Part(
            "The Night of Barges",
            "Keep the city from tearing itself apart.",
            "It comes apart early. Sard's barges open, Quennell calls in every debt, and Crewe "
            "rings the bells. A night of riot, bridges, bargains in doorways. The hero is still "
            "Speaker: a word from them can stop a company or start one. In the middle of it Crewe "
            "moves the crown, by torchlight, in a baker's cart.",
            read="First the bells, all wrong. Then from the river the sound of four hundred men "
            "trying to be quiet.",
            people=(
                "Captain Jelena Sard - holds the bridge, and will listen",
                "The Baker - isn't a baker",
            ),
            places=("the grain wharves", "the Queen's Bridge", "the roofs of Pater Street"),
            checks=(
                "Intimidation or Persuasion 16 to stop two companies on a bridge",
                "Athletics or Acrobatics 15 to catch the cart",
                "Dexterity save 15 when the powder store goes, 6d6",
            ),
            foes=(Foe("soldiers", "the bishop's guard round the cart"),),
            treasure=("the crown itself, plain iron, warm", "150 gp in spilled pay"),
            secrets=("Whoever holds the crown hears good advice in the king's own voice",),
            leads=("With or without the crown, everybody will be in the cathedral at noon",),
            ends="dawn comes, and somebody has the crown",
        ),
        Part(
            "Coronation",
            "Decide who rules Vess, and what.",
            "Noon in the cathedral. Somebody kneels: Sard, Quennell, Crewe, or the hero, if they "
            "were tempted. Under the altar is the first king's throne room and the Tenant itself, "
            "King Osmund, eight hundred years old and sincerely in love with his country. It can "
            "be destroyed there, in its own chair. Or the crown can be broken in front of "
            "everybody, and Vess will have to manage on ordinary people. Old promises come due.",
            read="Four thousand people and one empty chair. The crown is a circle of plain iron, "
            "and as it comes near, every candle in the place leans in.",
            people=(
                "King Osmund, the Tenant - reasonable, tireless; has never once been thanked",
                "Chancellor Vandermeer - has written two proclamations and brought both",
            ),
            places=("the cathedral", "the stair under the altar", "the first throne room"),
            checks=(
                "Persuasion 17 to bring the houses to one table",
                "Wisdom save 16 against the best advice you ever heard",
                "Strength 17 or fire to break the crown",
            ),
            foes=(
                Foe("bones", "the first king", name="King Osmund", boss=True),
                Foe("soldiers", "whoever wanted the chair most"),
            ),
            treasure=(
                "sun blade, from the first king's knees",
                "a duchy, if the hero is fool enough",
            ),
            secrets=(
                "If the hero takes the crown they'll rule well for forty years and never once "
                "be there",
            ),
            leads=(
                "Vess will need somebody to write to its neighbours. The east is not answering",
            ),
            ends="the crown is worn, broken or lost, and the Tenant is dealt with",
        ),
        Part(
            "The King Is Dead",
            "Leave Vess to its people.",
            "The aftermath. Black cloth coming down. A council that can't agree about lunch. The "
            "square is noisy again. The hero's nine days are up; the chancellor asks for the seal "
            "back, then says to keep it. Aldric gets an honest stone.",
            people=(
                "Chancellor Vandermeer - unpacking",
                "Captain Jelena Sard - learning to lose a vote",
            ),
            leads=("A bridge-town in the east begs any friend for soldiers, or one good one",),
        ),
    ),
)
