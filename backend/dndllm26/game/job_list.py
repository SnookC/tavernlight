"""Work for hire: the jobs a town may have on offer. All of it is written for this game.

`{who}` is whoever pays, `{spot}` one of the job's own places. A job with a `ladder` has foes, which
the game picks to fit the party (stories/shape.py); `risk` 0 needs no fight, 2 means a boss.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Job:
    key: str
    title: str
    role: str  # who pays: "a shepherd"
    pitch: str  # what the player reads
    done: str  # "when ..." it is done
    spots: tuple[str, ...]
    twists: tuple[str, ...]  # only for the GM; one is drawn
    ladder: str = ""
    risk: int = 1
    who: str = ""  # "f" or "m" where the job says so, or a name of their own
    foe: str = ""  # the one the job is about, when that is somebody to fight
    gives: str = ""  # handed to the hero when they take it: what has to be carried


WOMEN = (
    "Marta Quill", "Bettany Rook", "Ysolde Crane", "Gudrun Ashby", "Ines Valdry", "Dagny Holt",
    "Nessa Underhill", "Sabine Thorne", "Rufina Dell", "Greta Moss", "Thora Millway", "Calla Wren",
    "Mirabel Finch", "Runa Skarsgate", "Tilda Brand", "Wenna Hale",
)  # fmt: skip
MEN = (
    "Osric Tannen", "Gil Merriweather", "Linus Fennel", "Perrin Harrow", "Corwin Slate", "Edric Voss",
    "Brock Larkin", "Wat Pickering", "Jorun Keel", "Lorcan Blythe", "Tobias Grey", "Piet Oster",
    "Garrick Stone", "Basil Penrose", "Severin Coil", "Ulric Farrow",
)  # fmt: skip

JOBS: tuple[Job, ...] = (
    Job("cellar", "Something in the Cellar", "an innkeeper",
        "Something in the cellar drains a barrel a night, and the cat won't go down there any more.",
        "whatever is in the cellar is dead or gone", ("the cellar of the Crooked Tap",
        "the wine cellar of the Blue Heron"), (
            "They come through a hole behind the racks, which leads to an old smugglers' tunnel with a "
            "locked iron door at its end.",
            "The innkeeper's own son drinks most of the ale and blames the vermin; he begs the hero to "
            "keep quiet."), "vermin"),
    Job("fold", "Wolves at the Fold", "a shepherd",
        "Eleven sheep in nine nights. The dogs are dead too. Come before the moon is full.",
        "the pack is dead or driven off for good", ("the high pasture an hour north",
        "the stone fold on the moor road"), (
            "The pack was driven out of its woods by something worse, and is starving.",
            "One of the wolves wears a leather collar with a nobleman's crest."), "wolves"),
    Job("warehouse", "One Night at the Warehouse", "a cloth merchant",
        "Somebody has been measuring my locks. Sit among the bales for one night and see who comes.",
        "the night is over and the goods are still there", ("a warehouse by the river stairs",
        "a tithe barn turned storehouse"), (
            "The thieves have a key: the merchant's partner sold it to them.",
            "They haven't come for the cloth but for a crate the merchant doesn't know about."),
        "raiders"),
    Job("letter", "A Sealed Letter", "a notary",
        "One letter, one name, one door. Put it in her own hand before dark, and don't read it.",
        "the letter is in the right hands", ("the last house on Lantern Street",
        "a houseboat below the mill"), (
            "Two polite men offer double the pay to have a look at it first.",
            "The woman it's for burns it unread, and asks the hero to say it was never delivered."),
        "", 0, gives="sealed letter"),
    Job("parrot", "The Widow's Parrot", "a widow of means",
        "He is green, he is forty, and he knows things my late husband should not have said aloud.",
        "the parrot is back with her", ("the rooftops of the old quarter", "the rookery in the bell "
        "tower"), (
            "The parrot recites half of a combination to a strongbox, and others have heard about it.",
            "A street child has him, loves him, and can't pay for his seed."), "", 0, who="f"),
    Job("brother", "My Brother Is Late", "a potter",
        "My brother Osk went to fetch clay four days ago. He's never been late for his supper in his life.",
        "the hero has found Osk and the potter knows what became of him", ("the clay pits",
        "the old quarry road"), (
            "Osk is alive, in a pit too deep to climb, with something else down there in the dark.",
            "Osk ran off to be married and is ashamed to say so; but there really is something at the "
            "pits."), "swamp", who="f"),
    Job("churchyard", "Open Graves", "a sexton",
        "Three graves this week. The earth is thrown outward, if you take my meaning.",
        "the graves lie quiet again", ("the churchyard of Saint Ode", "the paupers' field"), (
            "A student of medicine has been waking them by accident with a book he can't quite read.",
            "They're all looking for the same thing: a ring the sexton took from one of them."),
        "bones"),
    Job("house", "Nobody Sleeps There", "a landlord",
        "Good roof, dry walls, and four tenants gone in a month. Stay one night and tell me why.",
        "the house can be slept in", ("the narrow house on Candle Row", "a tall house with one "
        "bricked-up window"), (
            "What walks there only wants its bones moved from under the hearth.",
            "The landlord knows exactly who is buried there."), "haunted"),
    Job("debt", "Forty and Interest", "a moneylender",
        "Jem Tully owes me forty, and has since spring. Bring it back without breaking him.",
        "the debt is paid or settled so that the moneylender agrees", ("a cooper's yard",
        "a gambling den under a chandler's shop"), (
            "Jem paid it back months ago, and has the receipt.",
            "Jem has the money, but it's meant for a physician, for his sick child."), "", 0),
    Job("marsh", "Moonwort Before Dawn", "an apothecary",
        "Two handfuls of moonwort, cut before the sun touches it. Mind the water. I mean that.",
        "two handfuls of moonwort are in the apothecary's hands", ("Sallow Fen", "the drowned "
        "meadow"), (
            "It only grows where something has been buried, and something lives on what's buried.",
            "A rival has cut most of it already and is stuck on a sinking tussock."), "swamp"),
    Job("bridge", "A Toll Nobody Voted For", "a carter",
        "They've put a chair in the middle of the bridge and want a silver for every wheel.",
        "carts can cross the bridge for nothing", ("the mossy bridge", "the ford by the split oak"), (
            "They hold the bridge for somebody bigger, who wants to know who comes to complain.",
            "They mended that bridge themselves and feel it's theirs; they can be bargained with."),
        "goblins"),
    Job("bride", "To the Church on Time", "a nervous groom",
        "My bride, Elsbeth, rides in from her father's farm tomorrow, and the farm has enemies.",
        "Elsbeth has reached the church", ("the hollow road", "the forest road"), (
            "Elsbeth has hired the ambush herself: she doesn't want to marry.",
            "Elsbeth's cousin leads them and wants her dowry chest."), "raiders", who="m"),
    Job("strongbox", "The Box That Walked", "a goldsmith",
        "A strongbox the size of a pig, and it's gone. I want the box. I don't care about the pig.",
        "the strongbox is back with the goldsmith", ("a boathouse", "the ruins of a dye works"), (
            "It holds letters, not gold, and the goldsmith turns pale if asked about them.",
            "The thieves can't open it and offer the hero half to try."), "raiders"),
    Job("proving", "The Proving Room", "an engineer",
        "I build traps for vaults. I need somebody clever to walk through my best one. Bring gloves.",
        "the hero has come out at the far end of the proving room", ("a cellar full of levers",
        "a hall with a checkered floor"), (
            "Something has got into the works and moves the pieces by itself.",
            "The engineer has forgotten one trap and remembers it when the door is shut."),
        "clockwork"),
    Job("feast", "A Tooth in the Pie", "a master cook",
        "Somebody spoils my dishes before the guild dinner. Find out who, and stand by me tomorrow.",
        "the guild dinner has been served without harm", ("the guild kitchen", "the long hall of the "
        "bakers' guild"), (
            "It's the kitchen boy, paid by a rival; he's more afraid than wicked.",
            "The one to be poisoned is not the cook but a guest at the high table."), "", 0),
    Job("coins", "Bad Silver", "a tavern keeper",
        "Every tenth coin is lead with a silver coat. Find the mint, and I'll pay you in good ones.",
        "the coiners are found and stopped", ("a bell foundry", "a mill that never grinds"), (
            "The coins are made by order of somebody in the town hall.",
            "The coiner is a brilliant old engraver, held there against her will."), "raiders"),
    Job("second", "A Second at Dawn", "a young gentleman",
        "I have been challenged. I have a cough. Would you be so good as to stand in my place?",
        "the duel has been fought or honorably called off", ("a meadow outside the walls",
        "the old tiltyard"), (
            "He gave the insult on purpose and never meant to turn up.",
            "The other side has sent a stand-in as well, and theirs is better than anyone said."),
        "soldiers", who="m"),
    Job("wreck", "What the Tide Left", "a salvager",
        "She broke on the reef last night. Two hours at low water, and then the sea wants her back.",
        "the salvager has the ship's chest", ("the wreck of the Amity", "the wreck of the Grey "
        "Gannet"), (
            "There's one survivor aboard, and he isn't glad to see anybody.",
            "The chest is chained to somebody who died guarding it, and hasn't stopped."), "deep"),
    Job("lighthouse", "The Light Is Out", "a harbor master",
        "No light for three nights and no word from the keeper. The next ship is due tomorrow.",
        "the light burns again", ("Gull Rock light", "the lighthouse on the spit"), (
            "The keeper put it out himself: the light was calling something up.",
            "The keeper drowned a week ago and came back to work."), "drowned"),
    Job("golem", "It Used to Sweep", "a retired wizard",
        "I made it to sweep the yard. It's still sweeping. Nobody can get near the well.",
        "the thing in the yard has stopped", ("a walled yard behind the bathhouse",
        "the courtyard of a shut-up college"), (
            "It's guarding something that fell down the well, by the last order it was given.",
            "One word stops it, and the wizard has forgotten it; it's in his old diary."), "clockwork"),
    Job("leaflets", "A Kinder World to Come", "a priest",
        "My flock is going somewhere else on Thursday nights and coming back with shaved heads.",
        "the Thursday meetings are at an end", ("a tannery loft", "the crypt under a wine shop"), (
            "Most of them only come for the soup.",
            "The priest's own sister speaks there, and speaks well."), "cult"),
    Job("cave", "Blank on the Map", "a mapmaker",
        "Everything within ten miles is on my map but one cave. I've paid two men already. Paid them "
        "both in advance, too.",
        "the mapmaker has a true drawing of the cave", ("Whistling Hole", "the cave under Crow Tor"), (
            "The two men are living well in there and don't want to be found.",
            "The cave is a throat: the back wall is a door, and it's newer than the rest."), "vermin"),
    Job("egg", "One Egg, Unbroken", "a collector of curiosities",
        "The nest is on the ledge. She hunts at noon. You will want to be quick, and not at noon.",
        "an unbroken egg is in the collector's hands", ("the ledges of Mount Hask",
        "a broken tower on the cliffs"), (
            "The egg is about to hatch, and whatever hatches will take the hero for its mother.",
            "The collector means to eat it."), "nests", 2),
    Job("study", "Touch Nothing", "a wizard's housekeeper",
        "He's away for one night. Sit in the hall. If the study door speaks to you, don't answer.",
        "the night is over and the house still stands", ("a crooked tower in town",
        "a house with a green copper roof"), (
            "The wizard isn't away: he's in the study, very small, and shouting.",
            "What's behind the door tells the truth about everything, as long as it's let out."),
        "fiends"),
    Job("miners", "Knocking in the Dark", "a mine foreman's wife",
        "The roof came down on six of them. We hear knocking. The company says it's the rocks.",
        "the trapped miners are out, or she knows there's no hope", ("the Low Candle mine",
        "the old tin workings"), (
            "The knocking isn't the miners. They're alive, and being very quiet.",
            "The company brought the roof down to hide what was found there."), "goblins", who="f"),
    Job("outlaw", "Wanted: Red Annis", "a town reeve",
        "Alive pays the same as dead, and saves me the digging. She has friends.",
        "Red Annis is handed to the reeve or will never be seen here again", ("a hunting lodge "
        "nobody owns", "the charcoal burners' camp"), (
            "She robs the reeve's tax carts and gives the money back to those who paid it.",
            "She has a sick child with her, and will bargain."), "raiders", 2, foe="Red Annis"),
    Job("beast", "Bigger Than a Horse", "the head of a village",
        "It took a cow over a fence. Not through: over. We've put together what we have.",
        "the beast is dead or gone from here", ("the beech woods", "the gravel hills"), (
            "It has young, and hunts for them.",
            "It escaped from a traveling show, and the owner wants it back alive and pays as well."),
        "beasts", 2),
    Job("taxes", "Nobody Likes a Tax Collector", "a tax collector",
        "One village, one day, one bag. You come with me, stand behind me and look tall.",
        "the collector is back in town with the bag", ("the village of Nether Wallop",
        "the village of Sour Ditch"), (
            "The collector takes a third more than is owed, and writes it nowhere.",
            "The village has already paid somebody else, in a very good uniform."), "raiders"),
    Job("ferry", "No Lamp, No Questions", "a ferryman",
        "One passenger, over the river, tonight. I row. You keep whatever's in the water in the water.",
        "the passenger stands on the far bank", ("the wide water below the weir",
        "the black ferry"), (
            "The passenger casts no reflection, and pays in coins two hundred years old.",
            "The passenger is a judge in a servant's coat, running from a verdict."), "deep"),
    Job("quarrel", "Two Farms and a Ditch", "a village elder",
        "Gaffer Pike and Dunn Hollis have stopped speaking. Now they've started digging. Settle it before harvest.",
        "Pike and Hollis agree on the ditch", ("the farms at Long Furrow", "two farms with one well"), (
            "The ditch has uncovered a stone lid, and each of them wants what's under it.",
            "Their children are secretly engaged and have moved the boundary stones to meet."), "", 0),
    Job("well", "Something in the Water", "a physician",
        "Everyone who drinks from the north well dreams the same dream. I would like it to stop.",
        "the north well is clean", ("the north well", "the cistern under the market"), (
            "They all dream of a door, and one of them has begun to build it.",
            "A tanner upstream has been dumping his vats at night, on top of something asleep."),
        "swamp"),
    Job("portrait", "Hold Still, Please", "a celebrated painter",
        "I paint from life. My next subject is large, wild and doesn't take direction. You will stand "
        "between us.",
        "the painting is finished and the painter alive", ("a sunny gorge", "a sandbank at low "
        "water"), (
            "The painter is as good as he says: the beast falls asleep, and then his easel falls over.",
            "The one who ordered the painting wants to know exactly where the beast sleeps."),
        "wyrms", 2),
    Job("theater", "The Ghost Wants a Part", "the manager of a playhouse",
        "Every opening night somebody dies in the third act who isn't supposed to. The ghost has notes.",
        "a play has been played to the end", ("the Rose and Rudder playhouse",
        "a theater built over a prison"), (
            "The ghost was the first leading lady, and wants to finish the scene she died in.",
            "The ghost is a stagehand on a rope; the deaths are real, and pay off old scores."),
        "haunted"),
    Job("cistern", "Under the Bathhouse", "a bathhouse keeper",
        "We broke through a wall and there's another bathhouse. The water's warm. Nobody lit the fire.",
        "the old baths are safe or sealed", ("the sunken baths", "a tiled hall under the street"), (
            "The bathers are still there, and have been waiting for fresh towels for six hundred years.",
            "The fire is a creature, bound to the boiler, and would like to be asked nicely."), "bones"),
    Job("recipe", "Grandmother's Ginger Cake", "a baker",
        "Dorcas Plum stole my grandmother's recipe. I only want to read it once. Through a window. At night.",
        "the baker has the recipe", ("a bakery across the square", "a pastry shop with a very good "
        "lock"), (
            "It was the other baker's grandmother first; the two were sisters.",
            "There's a dog. It loves ginger cake."), "", 0),
    Job("crate", "It Isn't Heavy", "a man who gives no name",
        "From this door to that one. Don't shake it. If it hums, hum back.",
        "the crate has been handed over", ("a boathouse at midnight", "the back door of an "
        "embassy"), (
            "The crate holds a child's toy that belongs to somebody terrible, who wants it back.",
            "The town guard knows about the crate, and has been told to let it through and follow."),
        "soldiers", who="A stranger", gives="humming crate"),
    Job("ring", "Kindly Take It Back", "a pawnbroker",
        "I bought a ring on Monday. It's Thursday, and I've been married to it twice. Please.",
        "the ring has been laid back in the place it was taken from", ("a burial mound", "a dry fountain in a dead garden"), (
            "Whoever carries it is courted by its owner, with great politeness and rising impatience.",
            "The thief who sold it is dead, and still following it."), "bones", gives="twice-wed ring"),
    Job("apprentice", "Followed the Music", "a harp maker",
        "My apprentice, Robin, heard music in the woods and went to look. That was at midsummer.",
        "Robin is home, or has truly chosen to stay", ("the singing wood",
        "a ring of white birches"), (
            "To Robin it's been one evening. He'll leave if somebody takes his place in the dance.",
            "Robin has learned to play better than his master, and doesn't want to come back to sweep."),
        "fey"),
    Job("toll", "Stones from Above", "a road warden",
        "Every cart that uses the pass gets a rock through the roof. Somebody up there is bored.",
        "the pass is safe to travel", ("Hammer Pass", "the road under the Shelves"), (
            "Nobody up there means harm: it's a game, and they'd stop for a better one.",
            "Somebody pays them by the cart, to send trade round by his own bridge."), "giants", 2),
    Job("inkwell", "The Clerk's New Friend", "a head clerk",
        "One of my clerks, Silas Nib, does the work of nine since Tuesday. He's thin, he smiles, and he smells of "
        "matches.",
        "Silas Nib is free of whatever helps him", ("the counting house", "the town archive"), (
            "Silas signed something. The clause that frees him is on the last page, in his own hand.",
            "The little helper hates the work, and would trade the contract for a good joke."),
        "fiends"),
    Job("rats", "Tails, a Copper Each", "a rat catcher",
        "I've done this for thirty years, and I'm not going down there again. Take the good lantern.",
        "the nest under the granary is cleared", ("the drains under the granary",
        "the undercroft of the corn exchange"), (
            "They've been trained: they carry off coins, and leave the grain.",
            "The rat catcher feeds them, or he'd be out of work."), "vermin"),
    Job("song", "A Song for a Hard Man", "a retired mercenary",
        "They say I ran at Harrow Bridge. Find me somebody who was there and will say it out loud.",
        "somebody who was there has told the truth in public", ("a veterans' tavern",
        "a farm with a black fence"), (
            "He did run. He ran to fetch the boy who's now the town's hero, and never told him.",
            "The only witness is dying, and wants to be forgiven for something first."), "", 0, who="m"),
)  # fmt: skip
BY_KEY = {job.key: job for job in JOBS}
