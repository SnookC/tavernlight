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
    foe_is: str = "f"  # "herself" or "himself"
    alive: bool = False  # the notice pays half as much again for them alive
    by_force: bool = False  # done when what waits there is beaten: nothing else has to be found out or brought (what_waits.py)
    wants: str = ""  # the thing it's all about, which lies at the place and has to be brought back (wanted.py)


WOMEN = (
    "Marta Quill", "Bettany Rook", "Ysolde Crane", "Gudrun Ashby", "Ines Valdry", "Dagny Holt",
    "Nessa Underhill", "Sabine Thorne", "Rufina Dell", "Greta Moss", "Thora Millway", "Calla Wren",
    "Mirabel Finch", "Runa Skarsgate", "Tilda Brand", "Wenna Hale",
)  # fmt: skip
MEN = (
    "Osric Tannen", "Gil Merriweather", "Linus Fennel", "Perrin Harrow", "Corwin Slate", "Edric Voss",
    "Brock Larkin", "Wat Pickering", "Jorun Keel", "Lorcan Blythe", "Tobias Gray", "Piet Oster",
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
            "keep quiet."), "vermin", by_force=True),
    Job("fold", "Wolves at the Fold", "a shepherd",
        "Eleven sheep in nine nights. The dogs are dead too. Come before the moon is full.",
        "the pack is dead or driven off for good", ("the high pasture an hour north",
        "the stone fold on the moor road"), (
            "The pack was driven out of its woods by something worse, and is starving.",
            "One of the wolves wears a leather collar with a nobleman's crest."), "wolves", by_force=True),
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
            "A street child has him, loves him, and can't pay for his seed."), "", 0, who="f", wants="green parrot"),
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
        "bones", by_force=True),
    Job("house", "Nobody Sleeps There", "a landlord",
        "Good roof, dry walls, and four tenants gone in a month. Stay one night and tell me why.",
        "the house can be slept in", ("the narrow house on Candle Row", "a tall house with one "
        "bricked-up window"), (
            "What walks there only wants its bones moved from under the hearth.",
            "The landlord knows exactly who is buried there."), "haunted", by_force=True),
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
            "A rival has cut most of it already and is stuck on a sinking tussock."), "swamp", wants="moonwort"),
    Job("bridge", "A Toll Nobody Voted For", "a carter",
        "They've put a chair in the middle of the bridge and want a silver for every wheel.",
        "carts can cross the bridge for nothing", ("the mossy bridge", "the ford by the split oak"), (
            "They hold the bridge for somebody bigger, who wants to know who comes to complain.",
            "They mended that bridge themselves and feel it's theirs; they can be bargained with."),
        "goblins", by_force=True),
    Job("bride", "To the Church on Time", "a nervous groom",
        "My bride, Elsbeth, rides in from her father's farm tomorrow, and the farm has enemies.",
        "Elsbeth has reached the church", ("the hollow road", "the forest road"), (
            "Elsbeth has hired the ambush herself: she doesn't want to marry.",
            "Elsbeth's cousin leads them and wants her dowry chest."), "raiders", who="m"),
    Job("strongbox", "The Box That Walked", "a goldsmith",
        "A strongbox the size of a pig, and it's gone. I want the box. I don't care about the pig.",
        "the strongbox is back with the goldsmith", ("a boathouse", "the ruins of a dye works"), (
            "It holds letters, not gold, and the goldsmith turns pale if asked about them.",
            "The thieves can't open it and offer the hero half to try."), "raiders", wants="goldsmith's strongbox"),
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
            "The coiner is a brilliant old engraver, held there against her will."), "raiders", by_force=True),
    Job("second", "A Second at Dawn", "a young gentleman",
        "I have been challenged. I have a cough. Would you be so good as to stand in my place?",
        "the duel has been fought or honorably called off", ("a meadow outside the walls",
        "the old tiltyard"), (
            "He gave the insult on purpose and never meant to turn up.",
            "The other side has sent a stand-in as well, and theirs is better than anyone said."),
        "soldiers", who="m", by_force=True),
    Job("wreck", "What the Tide Left", "a salvager",
        "She broke on the reef last night. Two hours at low water, and then the sea wants her back.",
        "the salvager has the ship's chest", ("the wreck of the Amity", "the wreck of the Gray "
        "Gannet"), (
            "There's one survivor aboard, and he isn't glad to see anybody.",
            "The chest is chained to somebody who died guarding it, and hasn't stopped."), "deep", wants="ship's chest"),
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
            "One word stops it, and the wizard has forgotten it; it's in his old diary."), "clockwork", by_force=True),
    Job("leaflets", "A Kinder World to Come", "a priest",
        "My flock is going somewhere else on Thursday nights and coming back with shaved heads.",
        "the Thursday meetings are at an end", ("a tannery loft", "the crypt under a wine shop"), (
            "Most of them only come for the soup.",
            "The priest's own sister speaks there, and speaks well."), "cult", by_force=True),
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
            "The collector means to eat it."), "nests", 2, wants="unbroken egg"),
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
        "beasts", 2, by_force=True),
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
        "swamp", by_force=True),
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
            "The fire is a creature, bound to the boiler, and would like to be asked nicely."), "bones", by_force=True),
    Job("recipe", "Grandmother's Ginger Cake", "a baker",
        "Dorcas Plum stole my grandmother's recipe. I only want to read it once. Through a window. At night.",
        "the baker has the recipe", ("a bakery across the square", "a pastry shop with a very good "
        "lock"), (
            "It was the other baker's grandmother first; the two were sisters.",
            "There's a dog. It loves ginger cake."), "", 0, wants="ginger cake recipe"),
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
            "Somebody pays them by the cart, to send trade round by his own bridge."), "giants", 2, by_force=True),
    Job("inkwell", "The Clerk's New Friend", "a head clerk",
        "One of my clerks, Silas Nib, does the work of nine since Tuesday. He's thin, he smiles, and he smells of "
        "matches.",
        "Silas Nib is free of whatever helps him", ("the counting house", "the town archive"), (
            "Silas signed something. The clause that frees him is on the last page, in his own hand.",
            "The little helper hates the work, and would trade the contract for a good joke."),
        "fiends", by_force=True),
    Job("rats", "Tails, a Copper Each", "a rat catcher",
        "I've done this for thirty years, and I'm not going down there again. Take the good lantern.",
        "the nest under the granary is cleared", ("the drains under the granary",
        "the undercroft of the corn exchange"), (
            "They've been trained: they carry off coins, and leave the grain.",
            "The rat catcher feeds them, or he'd be out of work."), "vermin", by_force=True),
    Job("song", "A Song for a Hard Man", "a retired mercenary",
        "They say I ran at Harrow Bridge. Find me somebody who was there and will say it out loud.",
        "somebody who was there has told the truth in public", ("a veterans' tavern",
        "a farm with a black fence"), (
            "He did run. He ran to fetch the boy who's now the town's hero, and never told him.",
            "The only witness is dying, and wants to be forgiven for something first."), "", 0, who="m"),
    Job("wyvern", "Milk of Wyvern", "an apothecary with a scar",
        "I need one flask of wyvern's venom. For medicine. Mostly for medicine. Bring the flask, not the wyvern.",
        "the flask is on the apothecary's counter", ("the crags above the old quarry", "a ruined watchtower with bones on "
        "the roof"), (
            "It's an old one, half blind, and the shepherds leave it a goat every month and get left alone.",
            "The apothecary means to use it on the first buyer who asks for poison and names a child."),
        "nests", wants="flask of wyvern venom"),
    Job("bells", "The House with Bells", "a healer",
        "Eleven people laughing behind a barred door, and no food since Sunday. Get this basket in, and come out clean.",
        "the basket is inside and the hero is out again", ("a tenement with a cross chalked on the door",
        "the old rope works by the river"), (
            "It's cackle fever, and one of the eleven isn't ill: he's hiding there from the watch.",
            "The street means to burn the house tonight, with everybody in it."), "", 0, gives="basket of bread and herbs"),
    Job("lockmaker", "My Finest Work", "a locksmith",
        "I've made a strongbox nobody can open. I've also lost the key. Laugh when you're finished.",
        "the box is open and its maker has what's inside", ("the locksmith's attic", "the cellar of the Assay Office"), (
            "There's a poisoned needle in the lock. The locksmith remembers it a moment too late.",
            "What's inside is a letter to the locksmith's wife, never sent, thirty years old."), "", 0),
    Job("icehouse", "Winter in July", "a wine merchant",
        "I sell ice in summer. My ice house is thirty feet deep, and something in it has started to breathe.",
        "the ice house is quiet and the ice is still ice", ("the ice house on the north slope", "a lake cave the "
        "merchant rents"), (
            "It was frozen into a block cut from a lake far up north, and it only wants to go home.",
            "The merchant's rival put it there, and is watching from the trees."), "wolves", by_force=True),
    Job("scales", "Weights and Measures", "a grain dealer",
        "Every sack I buy at the mill weighs less when it gets here. Ride with the cart and tell me where it shrinks.",
        "the dealer knows where the grain goes", ("the mill road and its three gates", "the river barge from the upper "
        "mill"), (
            "The sacks are honest; it's the dealer's own scale, and his daughter who has set it.",
            "Each gatekeeper takes one scoop, as their fathers did, and none of them knows of the others."), "", 0),
    Job("duel_portrait", "The Second Best Swordsman", "a fencing master",
        "I'm to fight the best blade in the province on Friday. I'd like you to be him until then.",
        "the master has had his three days of practice", ("a fencing hall above a bakery", "a barn with a sprung floor"), (
            "He doesn't expect to win. He wants one good bout to be remembered by.",
            "The best blade in the province hears of it, and comes to watch, and then to help."), "", 0, who="m"),
    Job("sleepwalker", "Where She Goes at Night", "a worried father",
        "My girl gets up at midnight, walks out, and comes home with wet feet. Follow her. Don't wake her.",
        "the father knows where she goes and she's safe", ("the mill pond", "the standing stones over the fen"), (
            "She's dancing with something that lives in the water. It's lonely, and it means to keep her at midsummer.",
            "She's wide awake. There's a boy, and her father would never have him in the house."), "fey", who="m"),
    Job("ledger_job", "Both Sets of Books", "a guild auditor",
        "The guild keeps two ledgers. I've seen one. Bring me the other, and don't tell me how.",
        "the second ledger is in the auditor's hands", ("the guildhall after hours", "the treasurer's house during his "
        "own dinner party"), (
            "The second ledger shows money going to widows the guild pretends it can't help.",
            "The auditor is in it, under another name, with a sum beside it."), "", 0, wants="second ledger"),
    Job("sandglass", "Water for Forty", "a caravan master",
        "The next well is dry, and I've forty people. There's another, a day off the road. Find out why nobody uses it.",
        "the caravan has filled its skins", ("a walled well in the dunes", "a cistern under a fallen temple"), (
            "It's guarded, by order of a queen dead for centuries, and the guard would accept a proper receipt.",
            "The water's good. It's the bucket that kills people: the rope is a snake's favorite place."), "desert"),
    Job("chimney", "Something in the Flue", "a chimney sweep",
        "I've been up four hundred chimneys, and none of them ever pulled back.",
        "the chimney draws and the sweep has got his brush back", ("the great kitchen of a shut-up manor", "the baker's "
        "oldest oven"), (
            "A small fire spirit is stuck there, frightened of the rain, and would like a lantern to live in.",
            "It's a burglar, stuck since Tuesday, too proud to call for help."), "fire", wants="sweep's brush"),
    Job("choir", "One Voice Too Many", "a choirmaster",
        "I have twelve singers. For a week I've been hearing thirteen. It's the best voice of them all. Please stop it.",
        "the choirmaster knows who the thirteenth is", ("the choir loft", "the crypt under the altar steps"), (
            "She sang here a century ago and died the night before her solo. One proper hearing would do.",
            "It's the deaf sexton's boy, up in the bell tower, who thinks that nobody can hear him."), "", 0),
    Job("mapmaker", "Here Be Something", "a mapmaker",
        "I drew a dragon on an empty corner of a map, to fill it. Now people write to me and say that they've seen it.",
        "the mapmaker knows what's really there", ("the empty corner, two days into the hills", "a valley with no name on "
        "any other map"), (
            "It's there because it read the map, and liked the look of the place.",
            "Someone has built a dragon out of canvas and lamps, to keep people away from a silver mine."), "wyrms"),
    Job("nets", "Everything but Fish", "a fishwife",
        "Three days running: a boot, a crown, and a hand that waved. I want herring. See to it.",
        "there are herring in the nets again", ("the bank off Gull Point", "the drowned village at low tide"), (
            "The drowned village is holding its yearly market, and throws its rubbish upwards.",
            "A wreck has shifted, and what was in its hold is climbing out."), "drowned", who="f", by_force=True),
    Job("twins", "Which One of You", "a lawyer",
        "Twin brothers, one will, one honest man. The will says that the elder gets the farm. Both say that they are.",
        "the farm goes to the right one", ("a farmhouse divided by a chalk line", "the midwife's cottage on the hill"), (
            "The midwife knows, and has been paid for forty years, by both, to say nothing.",
            "Neither wants the farm. Each thinks the other does, and is ashamed to say so."), "", 0),
    Job("statue_job", "The Founder Has Moved", "a mayor",
        "Our founder's statue used to face the river. This morning it faces my window. It's holding out its hand.",
        "the statue stands still and the mayor knows why", ("the market square before dawn", "the founder's tomb under "
        "the town hall"), (
            "It wants the town's charter read aloud, all of it, and the mayor knows what's in clause nine.",
            "Under its empty plinth is a stair nobody has walked down since the founding."), "clockwork"),
    Job("honey", "Bees Don't Do That", "a beekeeper",
        "They've built a door. My bees have built a door, and there's somebody behind it, knocking.",
        "the beekeeper can go back to the hives", ("the orchard behind the abbey", "a hollow oak as wide as a cottage"), (
            "A tiny fey knight is on the other side, bringing a formal complaint about the clover.",
            "Something bigger has found the smell of honey, and is using the door to get in."), "fey", by_force=True),
    Job("tontine", "The Last of Nine", "an old soldier",
        "Nine of us put gold in a pot, last one alive to have it. We were eight at Harvest. We're two now. I don't like it.",
        "the old soldier has lived through the week", ("a hut full of old banners", "the veterans' table at the Lame "
        "Drummer"), (
            "The other one left is just as frightened, and just as sure that it's his old friend.",
            "The pot was spent years ago by the one who kept it. He'd rather kill than say so."), "raiders", who="m"),
    Job("fog", "The Fog Took the Post", "a postmistress",
        "Two riders went into the fog on the low road, and one horse came out. The post isn't late in my district.",
        "the post has come through", ("the low road through the fen", "the ferry landing, which nobody can see"), (
            "The fog is a shy old creature, and it can't read, and has been trying to learn from the letters.",
            "Somebody lights lamps in the fog to lead riders wrong, and wears their coats."), "swamp", who="f"),
    Job("taster_job", "Take One Bite", "a nervous baron",
        "My cook has been with us for twenty years. My wife's brother came to stay last week. Sit beside me at dinner.",
        "the baron has survived his dinner", ("a manor with too many candles", "a hunting lodge deep in the woods"), (
            "The brother means to poison him with a slow powder, and the cook knows, and has been emptying it out.",
            "Nobody is poisoning him. He's been eating the wallpaper paste, for his nerves."), "", 0, who="m"),
    Job("kite", "The Highest Kite", "a child with a heavy jar",
        "It's on top of the Old Finger. It's red. The whole street has put something in my jar, and there's a good knife in it too.",
        "the kite is in the child's hands", ("a rock spire above the sheep path", "the last standing tower of a burnt "
        "castle"), (
            "Something nests up there, and has lined the nest with the kite, and with three others.",
            "From up there one can see smoke, where there ought to be a village."), "nests", wants="child's kite"),
    Job("snowed", "Last Cart Over the Pass", "a tinker",
        "Everyone says that the pass is shut. My daughter is having a baby on the other side of it, tomorrow or the day after.",
        "the tinker is over the pass", ("a high frozen pass", "the old giants' road through the snow"), (
            "There's a hut halfway, with a fire, and a host who hasn't noticed that he froze years ago.",
            "Wolves follow the cart, but not to eat: they're keeping something else off it."), "wolves", who="m"),
    Job("gambler", "Win It Back", "a ruined gentleman",
        "I lost my house at cards to a man who never blinks. Here's the last of what I had. You look as if you can lie.",
        "the deed is back in the gentleman's hands", ("a card room behind a barber's", "a riverboat with blue lamps"), (
            "He never blinks since his eyes are glass. His dog tells him the cards, with its tail.",
            "The gentleman has lost that house before, to four people, and all of them are at the table."), "", 0, who="m", wants="lost deed"),
    Job("mushroom", "The Cellar Crop", "a mushroom farmer",
        "They used to be this big. Now they're that big, and yesterday one said good morning.",
        "the farmer can go into the cellar again", ("the tunnels under the brewery", "an old salt mine"), (
            "They're a colony of gentle folk, new to talking, and terrified of soup.",
            "Something dead lies under the beds, and is waking up along with them."), "vermin", by_force=True),
    Job("pilgrim", "Barefoot to the Shrine", "a penitent knight",
        "I swore to walk there barefoot, unarmed, and in silence. I didn't swear that nobody would walk beside me.",
        "the knight has reached the shrine", ("the white road over the downs", "the forest way with nine chapels"), (
            "The man the knight wronged is walking the same road, a day behind, with a sword.",
            "The shrine has been empty for years. The hermit there would like the knight to stay."), "raiders"),
    Job("clocktower", "Thirteen O'Clock", "a night watchman",
        "The town clock struck thirteen, and for a whole hour nobody was in the streets but me. And them.",
        "the clock strikes twelve and no more", ("the clock tower", "the clockmaker's locked workshop"), (
            "The clockmaker built the hour for his dead wife. They dance in it, and he's running out of spring.",
            "'They' are the town, as it'll be if nobody repairs the dam."), "haunted", who="m"),
    Job("menagerie", "One Is Missing", "a circus owner",
        "Everything's in its cage but one. I shan't say which. If I say which, there'll be a panic.",
        "the missing one is back in its cage, or somewhere better", ("the fairground after rain", "the gardens of the rich"), (
            "It opened the lock itself. It can also read, and has left a letter of resignation.",
            "The owner let it out, for the insurance, and is sorry now."), "beasts"),
    Job("inheritance", "Everything in Room Nine", "a niece in mourning",
        "My uncle left me a room at an inn, paid up for a hundred years. The landlord won't go in. Will you?",
        "the niece has her uncle's things", ("an inn on a crossroads nobody uses", "the third floor of the Weathercock"), (
            "The room has a second door, and behind it is the same room, with her uncle in it.",
            "Her uncle was a trap maker. He's left her everything, and he's guarded it like a man who loved his work."),
        "haunted", who="f"),
    Job("millstone", "The Miller's Wager", "a miller",
        "I bet the smith my mill that somebody could stay awake three nights at the old grindstone. It was the ale talking.",
        "three nights are over", ("the old mill on the hill", "a windmill without sails"), (
            "Each night the stone turns by itself, and grinds out one true thing about whoever is watching.",
            "The smith means to win, and has hired people to see to it."), "raiders", who="m"),
    Job("orchard", "The Tree That Bled", "an orchard keeper",
        "I put my axe to the old pear tree, and it bled, and it said a name. It said yours.",
        "the tree has been answered", ("a walled orchard gone wild", "the hill where they used to hang people"), (
            "Somebody was buried there who knew the hero's family, and has a message two generations late.",
            "A hag planted it. It says everybody's name, sooner or later, and they all come."), "fey"),
    Job("bell_job", "Bring Down the Bell", "a bell founder",
        "It cracked when they rang it for the old king, and it has hummed ever since. Get it down before it finishes the tune.",
        "the bell is on the ground and silent", ("the leaning belfry", "a chapel on a sea stack"), (
            "The hum is a warning, and it stops being one when what's below the chapel wakes.",
            "The bell is hollow twice over, and between its walls is the old king's real will."), "bones"),
    # Notices with a face on them. Each pays half as much again when they come in on their own feet.
    Job("wanted_ship", "Wanted: Black Tom Harker", "a harbor master",
        "He cut the chain and sailed off with nobody aboard but the cook. I want the ship and I want him. I want the "
        "cook most of all. Half as much again if he's alive.",
        "Black Tom is handed over, or the ship is back at her chain", ("a cove behind the Teeth", "a reed-choked "
        "river mouth"), (
            "The cook is his sister, and it was her plan.",
            "There were people in the hold, bound for sale. They're free now, and they'd die for him."),
        "raiders", 2, foe="Black Tom Harker", foe_is="m", alive=True),
    Job("wanted_widow", "Wanted: The Widow Skane", "a guild treasurer",
        "Four husbands, four funerals, four inheritances. The fifth is my brother. Half as much again if she can "
        "still answer questions.",
        "the Widow Skane is handed over, or the brother is safe from her", ("a tall house with new curtains",
        "a spa town out of season"), (
            "She never touched them. Their heirs did, one after another, and let her take the blame.",
            "The brother knows. They change their wills every Sunday, as a game, and are very happy."),
        "soldiers", 2, foe="The Widow Skane", alive=True),
    Job("wanted_corporal", "Wanted: Corporal Nye", "a colonel with one glove",
        "He walked off with the pay chest of three hundred men, the night before pay day. Alive, mind: half as much "
        "again. The men want a word with him.",
        "Corporal Nye is handed over, or the pay chest is accounted for", ("an abandoned mill on the army road",
        "a winter camp above the snow line"), (
            "The chest was empty when he took it. The colonel had seen to that.",
            "He goes from house to house and pays the widows first. He has a list, and it's nearly done."),
        "soldiers", 2, foe="Corporal Nye", foe_is="m", alive=True),
    Job("wanted_meg", "Wanted: Sweet Meg Larkrise", "a magistrate",
        "She stops coaches, kisses the gentlemen's hands and keeps the rings. My wife laughed when she told me. Half "
        "as much again for her alive, and for hearing no more about it.",
        "Sweet Meg is handed over, or no coach is stopped on that road again", ("the toll road through Gallows Wood",
        "a coaching inn with two back doors"), (
            "The magistrate's wife tells her when the coaches run.",
            "She sells none of the rings. She's looking for one with three words cut inside it, and a dead man's name."),
        "raiders", 2, foe="Sweet Meg Larkrise", alive=True),
    Job("wanted_hangman", "Wanted: Hob Tallow", "a prison governor",
        "Our own hangman. He let eleven out by the back door and locked us in by the front. Half as much again "
        "alive: he's the only one who knows how the scaffold works.",
        "Hob Tallow is handed over, or the governor stops looking for him", ("a bell tower with the ladder pulled up",
        "a farm where eleven strangers help with the harvest"), (
            "The eleven were all innocent, and he can prove it: he kept the letters the governor burned.",
            "One of the eleven wasn't innocent, and he has begun to understand which."),
        "raiders", 2, foe="Hob Tallow", foe_is="m", alive=True),
    Job("wanted_frost", "Wanted: Doctor Quillon Frost", "a professor of the university",
        "He digs them up. For years we thought that it was for the teaching. Half as much again if he can still hold "
        "a pen.",
        "Doctor Frost is handed over, or his work is at an end", ("an ice house on a dead lord's estate", "the "
        "lower theater of the old anatomy school"), (
            "What he has made is gentle, plays the harpsichord, and takes him for its father.",
            "He's bringing back one person only, a little at a time, and the professor signed her away."),
        "cult", 2, foe="Doctor Quillon Frost", foe_is="m", alive=True),
    Job("wanted_saint", "Wanted: Saint Barnaby Crumb", "a bishop's clerk",
        "He sells pardons signed by a god. The trouble is that they work. Half as much again alive: we have "
        "questions, and so does the bishop, privately.",
        "Barnaby Crumb is handed over, or no more pardons are sold", ("a pilgrims' road, in a painted cart",
        "a fair that nobody admits to having been at"), (
            "The god does sign them. It thinks that he's funny.",
            "Each pardon moves the guilt onto somebody else, and one child in the next village has most of it."),
        "cult", 2, foe="Saint Barnaby Crumb", foe_is="m", alive=True),
    # --- At home in one kind of place only: see _NEEDS in jobs.py ---
    Job("snow_bell", "The Bell on the Saddle", "a bell warden",
        "That bell rings when the snow is about to come down. Somebody rings it on clear days, and now nobody runs any more.",
        "the bell rings only when it should", ("the bell frame on the saddle", "the warden's hut above the tree line"), (
            "Somebody has put salt on the rope for the goats: he wants the village empty for one night.",
            "The bell is right. Something is turning over in its sleep under the old ice."), "wolves"),
    Job("bellwether", "Old Duke Went Over the Top", "a herder",
        "My bellwether went over the top, and forty head went after him, because that's what sheep are like. Bring him down and they'll come.",
        "Old Duke and the flock are down again", ("the scree above the black tarn", "a hanging valley with one way in"), (
            "Old Duke is standing guard: there's a lost child asleep among the sheep, and it's warm there.",
            "Something up there has been calling them by name. It has most of the voices right."), "nests"),
    Job("footprints", "Somebody Else's Footprints", "a trapper",
        "There's a second line of footprints beside mine. They start where I stopped to eat. They don't start anywhere else.",
        "nobody walks beside the trapper any more", ("the trapline north of the pass", "a cabin snowed in to the eaves"), (
            "It's the partner he left behind in a storm nine winters ago, and he only wants his half of the lunch.",
            "The prints are newer than his, and they're going the other way: somebody walks in front of him, backward."), "haunted"),
    Job("kiln", "Charcoal and Silence", "a charcoal burner",
        "My kiln has gone out three nights running, and there's a handprint on it. A small one. Wet.",
        "the kiln burns through the night", ("the burners' clearing", "the old kiln by the brook"), (
            "A child of the wood folk puts it out: her own tree is marked for Thursday.",
            "The hand is his own. He walks in his sleep, and there's something in that kiln he doesn't want burned."), "fey"),
    Job("hind", "Gone, I Said, Not Dead", "a forester",
        "There's a white hind in the wood, and the duke hunts on Saturday. I want her out of here by then. Gone, I said. Not dead.",
        "the white hind is out of the duke's wood", ("the beech hangers at first light", "a clearing that isn't on the forester's map"), (
            "From midnight to one she's somebody's daughter, in a wet cloak, and would like to be told what year it is.",
            "The forester's own arrow killed her mate. She has led four hunters into the bog since."), "beasts"),
    Job("forty_keys", "Forty Keys and No Address", "a landlady",
        "My lodger left owing nothing, and left these. One of them opened my pantry this morning. From the inside.",
        "the keys are with whoever they belong to", ("the third-floor back room", "the left-luggage cellar by the coach yard"), (
            "The lodger was a burglar who never took a thing: he only liked to know that he could.",
            "Thirty-nine fit doors in this town. The fortieth fits the same door every night, and it's never where it was."),
        "haunted", gives="ring of forty keys"),
    Job("cats", "Eleven Cats, in Parts", "a judge",
        "Eleven cats on one wall, every night, in parts. I hang people in the morning, and I would like to be fair about it.",
        "the judge has slept a night through", ("the wall behind the law courts", "a fishmonger's yard at midnight"), (
            "They sing for an old woman who used to feed them. She's dead, and she's conducting.",
            "A boy puts herring there for a copper a night. The man who pays him has a brother up before the judge on Monday."), "", 0),
    Job("trunk", "One Trunk, Sea-Green", "a coach master",
        "One trunk, sea-green, and a lady who has asked for it every morning since spring. I gave it to the wrong man.",
        "the green trunk is back with the coach master", ("a pawnshop with its shutters down", "the attic of a traveling actor"), (
            "The man who has it can't open it either, and hasn't slept since: it's packed from the inside.",
            "The lady packed it forty years ago. She hasn't got a day older since, and would like to start."), "raiders", wants="sea-green trunk"),
    Job("sow", "The Sow and the Ring", "a farmer with a fine sow",
        "My prize sow has eaten my wife's ring, and the fair is tomorrow. I can't open the sow. I can't tell my wife.",
        "the ring is in the farmer's hand", ("a sty as clean as a parlor", "the fairground pens"), (
            "The sow never ate it. His wife sold it, to pay for the sow, and can't tell him either.",
            "The man in the next pen has a very good idea of what's in the sow, and a knife, and no patience."), "", 0, who="m", wants="swallowed wedding ring"),
    Job("echo_well", "The Well That Answers Back", "a caravan guide",
        "You shout your name in, and it shouts back another. My camel boy has been Yusra ever since, and he comes when you call it.",
        "the boy has his own name back", ("the well at Third Camp", "a dry cistern among the tamarisks"), (
            "Yusra fell in as a girl, and has waited sixty years for somebody to go home in her place.",
            "It gives back whatever name you were nearly given. The guide hasn't dared to shout, and asks the hero what they'd do."), "desert"),
    Job("salt", "A Debt of Salt", "a salt trader",
        "Nine bars, white as teeth, under the fourth dune from the red rock. I've been back. The dune has moved.",
        "the nine bars of salt are with the trader", ("the walking dunes", "a buried caravanserai with one chimney showing"), (
            "The dune walks because somebody under it turns over. The salt is what keeps him there.",
            "The trader buried more than salt, and he'd rather be told about the other thing in private."), "desert", wants="nine bars of salt"),
    Job("figurehead", "She Was Smiling When I Carved Her", "a figurehead carver",
        "I carved her for the Constancy, and now the crew won't sail, because she's frowning. I carved her smiling. I swear it.",
        "the Constancy has put to sea", ("the Constancy, at the end of the long quay", "a dry dock with one lamp"), (
            "She has seen the rot under the waterline. So has the owner, and he's insured.",
            "The second mate takes a little off every night with a penknife. He's in love, and doesn't want to leave."), "", 0),
    Job("sand_door", "Somebody Sweeps the Step", "a cockle woman",
        "There's a door in the sand that shows at the lowest tide. I've known it forty years. Since spring, somebody sweeps the step.",
        "the cockle woman knows who sweeps the step", ("the flats at lowest water", "the sandbar beyond the last stakes"), (
            "They're getting ready for a visitor, and she's the only one they have ever seen up here.",
            "The crew of a ship that went down with all hands keep house there. They're short of soap, and of news."), "drowned", who="f"),
    Job("river_toll", "The River Has Changed Its Mind", "a miller's widow",
        "The river left its bed on Sunday night. It's in my neighbor's field now, going uphill. I have a mill, and no river.",
        "the river runs past the mill again", ("the dry bed below the mill", "the neighbor's field, which is wet"), (
            "The neighbor asked it nicely, and left a bowl of cream. Nobody has asked it anything in a hundred years.",
            "It's going round something that lies across its bed since Sunday, and hasn't woken up yet."), "swamp", who="f"),
)  # fmt: skip
BY_KEY = {job.key: job for job in JOBS}
