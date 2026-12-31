from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=20,
    title="A Vacancy in Hell",
    tone="infernal, exact and wickedly polite",
    setting="A small duchy in the Hells: a house with nine hundred servants, a toll road, a vineyard of regrets. Its lord has "
    "died, which can't happen. He has left it all to somebody he never met.",
    kind="an inheritance, a lawsuit and a small war below",
    level=13,
    blurb="A devil with a briefcase would like to express his condolences. You've come into property. If you turn it down, the old "
    "contract falls due, and that's everybody in the town where you were born.",
    parts=(
        Part(
            "The Reading of the Will",
            "Hear what you've been left, and by whom.",
            "He comes at breakfast, small and grey and apologetic, and lays out nine forms. Duke Ossifrage of the Ninth Toll has departed this existence. His sole heir is "
            "the hero. Three others dispute it. The heir must take the seat within nine days, or the estate falls to its creditors, and with it the founding "
            "charter of the hero's home town, that somebody signed four hundred years ago without reading the back. The first of the others has already sent "
            "somebody to make sure that there's no heir.",
            read="“Please don't get up,” says the visitor. He has ink on his horns, and has wiped his hooves. He looks round at your breakfast, your friends and your "
            "life, and takes out a handkerchief. “I'm so very sorry for your gain.”",
            people=(
                "Mister Quibble - notary of the Hells, scrupulous, has a weakness for jam",
                "Mayor Tansy Orme - of the home town, has found the charter, and has read the back",
            ),
            places=("the breakfast table", "the town hall cellar with the charter", "the crossroads at midnight"),
            checks=(
                "Religion or Arcana 16 on the will: it's genuine, and there's a page missing",
                "Investigation 16 on the charter: “in perpetuity, or until the seat stands empty”",
                "Insight 17 on Mister Quibble: he's afraid, and not of the hero",
            ),
            foes=(Foe("fiends", "the condolences of General Ashgrave"),),
            treasure=("a signet ring, still warm", "nine forms in triplicate", "a letter of credit on the Bank of the Sixth Deep for 5,000 gp"),
            secrets=("No duke of the Hells has ever died of anything. Quibble knows it, and has put it in a footnote",),
            leads=("There's a coach waiting at the crossroads. It only goes down",),
            ends="the hero has signed, or has gone down without signing",
        ),
        Part(
            "The Downward Road",
            "Get to the Ninth Toll with your names, shadows and souls in order.",
            "The road goes down through three borders, and each has a customs house. The first wants to know what they have to declare, and won't take “nothing” for an answer. The "
            "second takes a shadow as a deposit. The third is on fire. There's a river of ink, with a ferry; there's an inn where nobody has ever checked out. "
            "People recognise the ring. Some bow. Some start to run ahead with the news.",
            read="It isn't hot. That's the first surprise. It's a long grey road in an evening that doesn't end, with milestones, and on each milestone, neatly carved, one thing "
            "that you've been meaning to put right.",
            people=(
                "Inspector Vellum - customs, incorruptible, desperately lonely",
                "Cass - a dead soldier who walks beside the road, was told it would be a short war",
            ),
            places=("the three customs houses", "the Inn of the Last Night", "the ferry on the river of ink"),
            checks=(
                "Charisma save 16 to declare a regret, and mean it",
                "Deception 17 to bring a paladin, a relic or a joke through customs",
                "Wisdom save 16 at the inn, or one of them doesn't want to leave",
            ),
            foes=(Foe("fire", "the third customs house"), Foe("fiends", "road agents who've heard about the ring")),
            treasure=("a stamped passport, valid for one return", "a bottle of river ink: what's written with it is true for a day", "ring of warmth, left as a deposit in 1140"),
            secrets=("Cass is from the hero's home town. So were a good many of those on this road. They all came through the same charter",),
            leads=("The coachman says that the old duke used to stop here and count them. He'd stopped sleeping, says the coachman",),
            ends="the towers of the house come into sight",
        ),
        Part(
            "The House with No Doors",
            "Take possession of the house, and find out who's running it.",
            "It has nine hundred windows and no door: a duke doesn't knock. Inside, nine hundred servants stand in two rows. The butler, Moth, has served eleven centuries, and serves tea. "
            "The accounts are in perfect order. The vineyard needs hands, the cellar holds four thousand souls in good dry bottles, and there's a war at the bottom of the garden: "
            "General Ashgrave has moved the border as far as the croquet lawn. The seat stands in the great hall under a sheet. Nobody will say how the duke died.",
            read="“Your Grace,” say nine hundred voices, all at once, and then there's a silence in which somebody drops a spoon. An old, old butler comes forward with a tray. "
            "“Milk, or lemon,” he says, “or vengeance?”",
            people=(
                "Moth - butler, stooped, gentle, sees everything, never seen to eat",
                "Mistress Rust - housekeeper, has the keys to the cellar, wants somebody to ask for them",
                "Sergeant Clinker - commands the garden, with eleven imps and a cannon",
            ),
            places=("the hall with the seat under its sheet", "the cellar of bottled souls", "the croquet lawn, now a front"),
            checks=(
                "Persuasion 16 with the servants, who've never been asked how they are",
                "Investigation 17 in the duke's bedroom: he packed",
                "Arcana 17 on a bottle: it can be opened, but only by the seat, and only once",
            ),
            foes=(Foe("fiends", "Ashgrave's skirmishers, among the hoops"), Foe("haunted", "the portraits of the former dukes, who don't approve")),
            treasure=("the keys to the house, four hundred of them", "a bottle with a name on it that the hero knows", "cloak of displacement, from the duke's wardrobe"),
            secrets=("The bed hasn't been slept in for a century. The butler's has never been slept in at all",),
            leads=("The other heirs have been invited to dinner. It's the custom. So is what comes after it",),
            ends="the hero has walked through the house and slept a night there",
        ),
        Part(
            "Dinner for Four Heirs",
            "Sit at one table with those who want your seat, and get up from it.",
            "Three claims, three guests. General Ashgrave claims by conquest, and has brought his army as far as the soup. Lady Verdigris claims by marriage: she was the duke's wife for an "
            "afternoon. The Honourable Mister Null claims by contract, and nobody can remember what he looks like. No weapon may be drawn while there's bread on the table. "
            "Everything that's said at this table is binding. Ashgrave eats very fast.",
            read="Four chairs, four candles, one loaf. “How charming,” says the lady in green. “It looks exactly like a person.” The General is already buttering his third piece "
            "of bread, and looking at you while he does it.",
            people=(
                "General Ashgrave - huge, scarred, honest in his way, tired of paper",
                "Lady Verdigris - clever, bitter, was really fond of him",
                "The Honourable Mister Null - you've forgotten him already",
                "Moth - pours, and spills one drop, next to the hero's glass",
            ),
            places=("the long table", "the terrace over the vineyard", "the pantry, where the bread is"),
            checks=(
                "Insight 17 with Lady Verdigris: she doesn't believe that he's dead, either",
                "Deception 18 to say nothing that binds you, for five courses",
                "Sleight of Hand 16 to keep the bread coming",
            ),
            foes=(Foe("fiends", "whoever reaches for a weapon when the last crust is gone"), Foe("cult", "Mister Null's witnesses")),
            treasure=("Lady Verdigris's wedding ring, on loan", "a signed admission, in gravy", "potion of mind reading, in the salt cellar"),
            secrets=("Mister Null holds the missing page of the will. He bought it from the butler's wastepaper",),
            leads=("The missing page says who may contest the seat, and how. It's kept in the library, in the hole where the page was",),
            ends="dinner is over",
        ),
        Part(
            "The Small Print",
            "Find the clause that lets everybody go.",
            "The library goes down as far as the house goes up. Every contract that was ever signed on the Ninth Toll is here, and they talk in their sleep. Somewhere in it is the charter's "
            "other half, and the missing page, and the duke's own contract: even he once signed something. The clause exists. Who sits in the seat of his own free will, and "
            "gives it up of his own free will, takes everything that's owed to it along with him into nothing. Nobody has ever done the second part. The duke read that, a hundred years ago, "
            "and stopped sleeping.",
            read="It's the whispering that you notice first: ten thousand voices going “whereas”. On a ladder, very high up, with a feather duster, stands the butler, and he "
            "has stopped dusting.",
            people=(
                "Moth - who was Duke Ossifrage, and would so like not to be",
                "The Clause - bound in chains, was a lawyer, asks riddles to pass the time",
                "Cass - has found his own contract, and can't read",
            ),
            places=("the whispering stacks", "the pit of voided things", "the desk where he signed"),
            checks=(
                "Investigation 18 to find one page among four million",
                "Religion 17 to understand it; Persuasion 17 to make Moth say it himself",
                "Intelligence save 17 whenever a contract is read aloud: it's asking for a signature",
            ),
            foes=(Foe("haunted", "clauses with teeth"), Foe("clockwork", "the filing system")),
            treasure=("the missing page", "the duke's own quill: robe of the archmagi hangs on the chair beside it", "Cass's contract, to be torn up by whoever likes"),
            secrets=("He didn't choose the hero at random. He opened the charter at a name, and the name was the hero's great-grandmother's, who had crossed hers out",),
            leads=("The Court of Appeal sits tomorrow. General Ashgrave has asked for trial by combat, because he can't abide the reading out",),
            ends="the hero knows the clause, and who the butler is",
        ),
        Part(
            "The Court of Appeal",
            "Take the seat, or give it up, with all the Hells looking on.",
            "Nine judges, nine masks, a gallery that goes up out of sight. Lady Verdigris may be won over, Mister Null can be found out by anybody who writes his name down in river ink, and General Ashgrave "
            "wants a fight, and has the right to one. After that there's the seat. It's comfortable. It knows everything that you've ever been refused. It would like you to stay, and so would four thousand "
            "bottles, in another way. Whoever sits down in it and gets up again lets them all go: and the house, and the road, and the old man with the tray.",
            read="“The heir will rise,” says a voice like a drawer being closed. The sheet comes off the seat by itself. It's only a chair, you see now, with worn arms, and "
            "a cushion. Somebody has been sitting on it who couldn't get comfortable.",
            people=(
                "The Nine - judges, don't agree on anything, have been hoping to be surprised",
                "General Ashgrave - salutes before he draws",
                "Moth - has brought tea for the hero, with lemon",
            ),
            places=("the court", "the sand before the bench", "the seat"),
            checks=(
                "Persuasion 18 to the Nine, or a precedent",
                "Charisma save 18 to get up again",
                "Performance 16: the last words of a duke, if there are to be any",
            ),
            foes=(
                Foe("fiends", "General Ashgrave, by the book, and he wrote that part of the book", name="General Ashgrave", boss=True),
                Foe("fire", "his seconds, who haven't read it"),
            ),
            treasure=("Ashgrave's blade, a flame tongue longsword", "a duke's ransom: 20,000 gp in old coin", "four thousand people who'd like to know the way home"),
            secrets=("If the hero keeps the seat, the charter is theirs to tear up as well. That's how it always begins",),
            leads=("The passport's good for one return. It doesn't say for how many",),
            ends="the seat is taken or empty for good",
        ),
        Part(
            "Letters of Administration",
            "Go home, and see who's come with you.",
            "The aftermath. Four thousand people come up out of a crossroads at dawn, in the clothes of four hundred years, and it's a small town. Mayor Orme is making a list and "
            "a very great deal of soup. Mister Quibble has resigned, and asks whether there's an opening. An old man with a stoop is sitting on the wall in the sun, eating bread and jam, and he has "
            "fallen asleep.",
            people=(
                "Mister Quibble - would make somebody an excellent clerk",
                "Cass - has a great-great-granddaughter, and she has his ears",
            ),
            leads=("One bottle was missing from the cellar when they counted. The label says: Empress",),
        ),
    ),
)  # fmt: skip
