from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=13,
    title="The Laughing Cure",
    tone="darkly funny, humane and unsettling",
    setting="A crowded port whose poor quarter has begun to laugh and can't stop; the healers wear bells, the "
    "gates are shut, and somebody is selling a cure by the bottle.",
    kind="a plague and a swindle in a port",
    level=2,
    blurb="Half of Tallow Row is laughing itself to death. A blue bottle cures it for a day. Nobody asks who "
    "fills the bottles, because whoever asks starts to laugh.",
    parts=(
        Part(
            "Tallow Row",
            "Find out where the laughing sickness comes from.",
            "The port of Merrow Quay. A candle-maker laughs in the street till he falls, and the crowd steps "
            "back. It's cackle fever: fever first, then laughter at every hurt. The gates close at dusk with the "
            "hero inside. The healers are overrun, the watch keeps to the bridges, and a boy sells blue bottles "
            "at five silver each. Let the hero help somebody before they hunt for anybody.",
            read="He's laughing so hard that he can't stand. It would be catching, if it weren't for his eyes. "
            "Someone rings a small bell, and the street empties around him.",
            people=(
                "Sister Oda Penn - healer with bells on her sleeves, hasn't slept since Tuesday",
                "Wick - bottle boy, ten, does sums faster than you",
                "Sergeant Bram Holloway - holds the bridge, has a sister on the wrong side of it",
            ),
            places=("Tallow Row", "the bell house, where the sick lie", "the shut bridge"),
            checks=(
                "Medicine 12: they all fell ill days after drinking something",
                "Persuasion 13 to make Wick say where he fills his tray",
                "Constitution save 10 after an hour among the sick, or catch cackle fever",
            ),
            foes=(Foe("raiders", "men who take the bottles from those who've paid"),),
            treasure=("a tray of blue bottles", "healing potion from Sister Oda"),
            secrets=(
                "The blue bottles don't cure anything: they quiet the laughing and feed the fever",
            ),
            leads=("Wick fills his tray at the back door of the Three Kettles, before dawn",),
            ends="the hero knows that the sickness comes in bottles",
        ),
        Part(
            "The Three Kettles",
            "Follow the blue bottles to whoever fills them.",
            "A soup kitchen in front, a bottling room behind. The cook believes that she's saving lives: the "
            "barrels come by night from the Society of Grateful Friends, a charity with very good stationery. "
            "One barrel is still sealed. The first batch, a month ago, was a cheap tonic, and it was tainted. "
            "The second batch wasn't an accident.",
            read="Soup in front, for anybody. Behind the curtain, forty women cork bottles by candlelight and sing "
            "to stay awake. None of them is laughing. They've been told not to taste it.",
            people=(
                "Marget Dunnock - cook, kind, about to have the worst night of her life",
                "Mister Pell - collects the takings, wipes his hands after every coin",
                "Wick - turns up wherever it matters",
            ),
            places=("the soup kitchen", "the bottling room", "the cooperage across the lane"),
            checks=(
                "Investigation 13 in the ledger: the tonic was sold before anybody was ill",
                "Arcana or Medicine 13 on the sealed barrel",
                "Stealth 12 to follow Pell's cart to the river stairs",
            ),
            foes=(Foe("raiders", "Pell's carters, paid to lose followers"),),
            treasure=("the Society's ledger", "an alchemist's lamp worth 40 gp"),
            secrets=("The Society has one member, and he signs with four different hands",),
            leads=("The barrels come up from the old sewer by the river stairs",),
            ends="the hero has the ledger, or has followed the cart",
        ),
        Part(
            "Under the Town",
            "Find the still in the old sewers.",
            "The sewers are older than the town and much better built. Rats, black water, and a warm blue glow far "
            "in. Whoever works down here has laid traps for the watch: a net, a needle in the lock of the grating, "
            "a hidden pit. The rat-catchers know the way, and they've been paid to forget it. There's another "
            "sickness in the water, so nobody should wade.",
            read="The arches go on farther than the lantern does. Something has pushed the filth aside to make a path, "
            "and on the path there are wheel marks, and small bare footprints.",
            people=(
                "Old Nan Tarry - queen of the rat-catchers, sells what she's sworn not to say",
                "Six - her tame rat, a better judge of people than she is",
            ),
            places=("the river stairs", "the rat-catchers' vault", "the blue still"),
            checks=(
                "Perception 15 for the net; Sleight of Hand 15 for the needle in the grating's lock",
                "Constitution save 11 for wading, or catch sewer plague",
                "Survival 13 to follow the wheel marks where the path forks",
            ),
            foes=(
                Foe("vermin", "what has grown fat on the runoff"),
                Foe("raiders", "two guards who'd much rather be upstairs"),
            ),
            treasure=(
                "notes in a doctor's hand",
                "periapt of proof against poison, on a dead man's neck",
            ),
            secrets=(
                "The still makes both the fever and the blue tincture, in turns",
                "The bare footprints are children's: the Society hires small hands to clean the pipes",
            ),
            leads=("The notes are signed A. Lisle. There's a Doctor Lisle on the Hill",),
            ends="the still is found",
        ),
        Part(
            "The Doctor on the Hill",
            "Confront Doctor Lisle.",
            "Ambrose Lisle is the best physician in Merrow Quay, and everybody says so. He sat with the poor in the "
            "last plague, when the Hill paid nothing. Now the Hill is paying: he tells it the fever will come over the "
            "bridge, and it buys. With the money he means to build a hospital for Tallow Row. The drawings are "
            "beautiful. He's dining tonight with everybody who matters.",
            read="A tall house with every window lit. On the easel by the door, where a host might put a portrait, there's "
            "a drawing of a hospital: two hundred beds, big windows, a garden.",
            people=(
                "Doctor Ambrose Lisle - gentle, exact, has done the arithmetic of the dead",
                "Lady Corisande Vane - his patron, hasn't asked where the money comes from",
                "Sergeant Bram Holloway - can be brought, if his sister is alive",
            ),
            places=("the dining room", "the surgery", "the locked cold room"),
            checks=(
                "Insight 14: he isn't afraid of being caught, he's afraid of being stopped",
                "Persuasion 15 to turn Lady Vane at her own table",
                "Investigation 14 in the surgery for the true cure, half worked out",
            ),
            foes=(Foe("soldiers", "the Hill's private guard, confused about whose side is whose"),),
            treasure=("the half-made cure", "a purse of 90 gp for the hospital"),
            secrets=(
                "He caught the fever himself, weeks ago, and hides it with the tincture",
                "The true cure needs a glandful of what lives in the deepest cistern",
            ),
            leads=(
                "If the hero lets him, he'll help make the cure. If not, he runs for the still",
            ),
            ends="Lisle has been unmasked, won over or driven out",
        ),
        Part(
            "The Deepest Cistern",
            "Get what the cure needs before the whole port laughs.",
            "The fever has crossed the bridge. By morning both banks will have it. The cure needs the glands of an old "
            "thing in the cistern under the first well, which has eaten the town's scraps for two hundred years and "
            "has never been ill a day. Lisle is there already, or comes behind, with his own idea of who should have "
            "the cure first. Laughter comes down every drain.",
            read="The water is perfectly still. Above it hang two hundred years of lost things: spoons, dolls, a church "
            "bell. Then the water breathes in.",
            people=(
                "Doctor Ambrose Lisle - laughing now, and apologising for it",
                "Old Nan Tarry - lowers the rope, says a prayer to nobody",
            ),
            places=("the first well", "the hanging rubbish", "the cistern"),
            checks=(
                "Athletics 13 down the rope with a lantern",
                "Nature 14 to take the glands whole",
                "Persuasion 14 to make Lisle put down the bottle he's holding over the water",
            ),
            foes=(
                Foe("swamp", "the old tenant of the cistern", boss=True),
                Foe("vermin", "its lodgers"),
            ),
            treasure=(
                "the glands",
                "a church bell, if anybody can lift it",
                "ring of swimming on a chain of lost keys",
            ),
            secrets=(
                "The bell came from the hospital that stood here before the Hill sold the land",
            ),
            leads=("Sister Oda has every pot in the bell house on the fire",),
            ends="the cure can be made, or there will never be one",
        ),
        Part(
            "Bells",
            "Bring the cure to both sides of the bridge.",
            "The aftermath. The laughing stops house by house, and people are ashamed, and then they're hungry. Marget "
            "feeds them. Somebody has to say what's to be done with the drawings of the hospital, and with the man who "
            "drew them. Wick has kept accounts of everything, and hands them over.",
            people=(
                "Sister Oda Penn - asleep on a sack of onions, at last",
                "Wick - would like a proper job, with a desk",
            ),
            leads=(
                "One sealed barrel left on a ship before the gates were shut. Its papers say Qasr Amun",
            ),
        ),
    ),
)
