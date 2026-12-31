from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=17,
    title="The Wyrm's Ledger",
    tone="grand, sly and full of money",
    setting="A rich mountain republic where every coin has been borrowed, once, from the same very old and very polite lady; "
    "she has decided to call in the loan.",
    kind="a heist against a dragon's bank",
    level=11,
    blurb="The oldest bank in the world belongs to a dragon. She keeps honest books. This morning she closed her "
    "doors and sent out one bill, for everything. Your name is on it.",
    parts=(
        Part(
            "A Final Demand",
            "Find out why the Bank of Aurumvex wants everything back.",
            "Highmint, city of bridges and banks. The demand comes to every door at the same hour, gilt-edged: all sums ever "
            "lent, with interest, within ten days. The hero owes too, for a great-grandmother's mule, now 41,000 gp. "
            "Panic, sales, weddings brought forward. The bank's own clerks don't know why. Its founder hasn't been seen for "
            "sixty years, but her signature is fresh, and it has scorched the paper.",
            read="The paper is thick and creamy, and warm. 'Dear Friend,' it begins. The line for the sum has been left long enough for "
            "a very large number, and the number has used all of it.",
            people=(
                "Clerk-Principal Odile Marchetti - forty years at the bank, never a penny out",
                "First Speaker Hadrian Voss - runs the republic, on credit",
                "Tuppence - pickpocket, the only one in Highmint with no debts",
            ),
            places=(
                "the shut doors of the bank",
                "the Exchange, in uproar",
                "the Bridge of Small Loans",
            ),
            checks=(
                "Investigation 15: the demands were all written in a single night",
                "History 15: Aurumvex has done this once before. That republic is a lake now",
                "Persuasion 15 to be let in by the clerks' door",
            ),
            foes=(Foe("soldiers", "bailiffs, who take it all very literally"),),
            treasure=("a key to the clerks' door", "a mule, on paper"),
            secrets=(
                "One line in the great ledger has been altered, and she can't find which. So she trusts none of them",
            ),
            leads=("The great ledger lies under the mountain, and only its keeper may read it",),
            ends="the hero knows that something is wrong with the ledger",
        ),
        Part(
            "The Counting House",
            "Get into the bank by its own rules.",
            "The bank is a fortress of manners. Every door has a form; every guard has a rule. One may walk in as an auditor, "
            "as a deposit or as a debtor, and each way opens on different halls. Coins walk about here, on little legs, on "
            "their way to be counted. Someone else is inside, without a form: the hero keeps finding neat little holes in "
            "the vault doors.",
            read="'Name, business, and value,' says the brass grille. You give the first two. There's a pause, and a sound of beads. "
            "'You undersell yourself,' it says, and the door opens.",
            people=(
                "Odile Marchetti - breaks a rule for the first time in her life, and rather likes it",
                "The Grille - brass, literal, can be reasoned with",
            ),
            places=("the hall of forms", "the walking coins", "the deposit shaft"),
            checks=(
                "Deception 16 as an auditor, or Insight 15 to fill in form nine honestly",
                "Perception 15 for the round holes, melted, not drilled",
                "Dexterity save 16 in the deposit shaft",
            ),
            foes=(Foe("clockwork", "the tellers of the lower floors"),),
            treasure=("an auditor's seal", "walking coins, 300 gp if they can be caught"),
            secrets=("The holes were made with acid, by somebody no bigger than a child",),
            leads=("The holes lead down, in a straight line, to the ledger",),
            ends="the hero reaches the lower vaults",
        ),
        Part(
            "The Wrong Penny",
            "Catch whoever has changed the ledger.",
            "The thief is a dragon: Pim, copper, eleven years old, Aurumvex's grandchild. Pim rubbed out one debt, a village's, "
            "because they'd been kind, and the sums haven't come right since. Pim is too frightened to own up. First Speaker "
            "Voss knows, and has kept it to himself: if the bank eats the republic, his own debts go with it, and he has sold "
            "the mountain to somebody else already.",
            read="At the end of the last hole there's a nest, made of blankets and picture books. Two copper-coloured eyes look out of it. "
            "'I put it back,' says a very small voice. 'I put it back, and it was still wrong.'",
            people=(
                "Pim - eleven, sorry, could dissolve a door by hiccuping",
                "Hadrian Voss - comes himself, with soldiers and a sympathetic face",
            ),
            places=("the nest behind the vault", "the shelf of lesser ledgers", "the wind stair"),
            checks=(
                "Persuasion 14, gently, for the whole story",
                "Investigation 16 to find the mistake: Pim forgot to carry the one",
                "Insight 15 on Voss, who isn't surprised enough",
            ),
            foes=(Foe("soldiers", "Voss's guard, told to leave no witness"),),
            treasure=(
                "Voss's contract with the giants of the north face",
                "bag of holding full of picture books",
            ),
            secrets=("The buyers of the mountain are storm giants, and they've paid in thunder",),
            leads=(
                "Only Aurumvex can enter a correction. She's awake, one floor down, and in a bad temper",
            ),
            ends="the hero knows what was changed, and who gains",
        ),
        Part(
            "Audience",
            "Balance the books with Aurumvex.",
            "A cavern of gold sorted by year. She's as long as a street, wears spectacles, and offers a chair. She'll hear anything "
            "that's true and can be proved. The hero may put the sum right, plead for the city, bargain, or be a fool and "
            "reach for a coin: she knows each one by name. She can be shamed, amused and out-argued. Her fault is pride in "
            "never having been wrong. It's hard to tell her about Pim. That's what she most needs to hear.",
            read="'You'll forgive me if I don't get up,' says the dragon. The gold shifts, and there's more of her behind it. 'It "
            "brings down the ceiling. Now. You've come about a mistake.'",
            people=(
                "Aurumvex - gold, ancient, exact, kinder than her letters",
                "Pim - behind the hero's legs",
            ),
            places=(
                "the hoard, in order of year",
                "the great ledger on its stand",
                "the chair, which fits everybody",
            ),
            checks=(
                "Persuasion 17 to buy time; the proof gives advantage",
                "Intelligence 15 to do the sum aloud, under her eye",
                "Charisma save 17 to go on speaking when she stands up",
            ),
            foes=(Foe("wyrms", "her lesser cousins, who guard the stairs and don't listen"),),
            treasure=(
                "one coin, given, not taken, which is always worth what you need",
                "amulet of health",
            ),
            secrets=(
                "She lent the republic its first gold because she liked to watch the lights go on at night",
                "She can't leave the ledger open and unbalanced: it's an oath, older than she is",
            ),
            leads=(
                "Thunder, indoors. The buyers of the mountain have come to look at the property",
            ),
            ends="the books are balanced, or the dragon has flown",
        ),
        Part(
            "Hostile Takeover",
            "Hold the mountain against the storm giants.",
            "The north face opens like a door. Giants, a storm on a leash, and Voss, who meant to be far away by now. If the hero has "
            "made a friend of Aurumvex, she fights beside them, and she's old, and it shows. If she's an enemy, this is a war "
            "with three sides. Everybody in Highmint can see it from the bridges. They're beginning to pick up "
            "whatever they have.",
            read="The wall of the vault falls outward, and there's the sky, black, and somebody's hand coming in over the edge. Each finger "
            "is as long as a boat. Behind it, very far down, the lights of the city go on, one by one.",
            people=(
                "Jarl Skoll Thunderhand - has a contract, and waves it",
                "Hadrian Voss - would like to discuss terms",
                "Aurumvex - 'I'm nine hundred and four. I shall need a minute.'",
            ),
            places=(
                "the broken vault",
                "the river of spilled gold",
                "the bridges, with the whole city on them",
            ),
            checks=(
                "Persuasion 16 to void the contract in front of witnesses",
                "Athletics 16 across the river of gold",
                "Constitution save 17 for the thunder",
            ),
            foes=(
                Foe("giants", "the Jarl", name="Jarl Skoll", boss=True),
                Foe("giants", "his household"),
            ),
            treasure=(
                "belt of cloud giant strength",
                "a share of the hoard, entered in the book as wages",
            ),
            secrets=(
                "If the hoard is spilled, it goes down the river into the city: every debt paid in one night",
            ),
            leads=("Somebody has to write down what happened. The pen is on the stand",),
            ends="the mountain is held, or lost",
        ),
        Part(
            "Paid in Full",
            "Write the last line of the ledger.",
            "The aftermath. The great ledger lies open, and whoever stands before it holds the pen. The debts may be struck out, "
            "or kept and made fair, or signed over. Highmint has gold in its gutters. Odile Marchetti looks for a penny "
            "that's missing, for an hour, and then stops, and puts on her hat, and goes to look at the sea.",
            people=(
                "Aurumvex - would accept a clerk with imagination",
                "Pim - has learned to carry the one",
            ),
            leads=(
                "On the oldest page there's a loan to an empire, never repaid, and the embers are glowing again",
            ),
        ),
    ),
)
