"""The beasts that have a name. Each is a creature of the book, grown old and set in its ways: it has one thing that
makes it worse than its kind, and one thing that it minds, and whoever finds out about the second is rid of the first."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Edge:
    """What an old one has over its kind."""

    key: str
    said: str  # as a line about it, for the card


EDGES = {
    "hide": Edge("hide", "Nothing gets through its hide (+3 AC)"),
    "swift": Edge("swift", "It's always there first (+10 initiative, +1 to hit)"),
    "venom": Edge("venom", "What it bites goes bad (more damage with every hit)"),
    "old": Edge("old", "It's been killed before, and got over it (a quarter more hit points)"),
    "ward": Edge("ward", "Blades and arrows only half bite (resists weapons)"),
    "wits": Edge("wits", "It thinks things over (+4 on saving throws)"),
}


@dataclass(frozen=True)
class Beast:
    key: str
    name: str
    kind: str  # whom it fights as
    land: str  # one of journeys/lands.py
    what: str  # what it is, and how big
    told: str  # what's written on the board
    edge: str
    minds: str  # what rids it of its edge, once somebody knows
    eats: str
    sleeps: str
    signs: tuple[str, str, str]  # far off, nearer, here
    trophy: str
    end: str  # when it's down for good


BEASTS = (
    # --- For whoever has a sword and has hardly used it ---------------------------------------------------
    Beast("margery", "Grey Margery", "dire_wolf", "grassland", "a she-wolf the height of a pony, lame in one foot",
          "Takes sheepdogs. Not sheep: only the dogs, and only the good ones. The shepherds would like it to stop. So would the dogs.",
          "swift", "two notes on a shepherd's whistle. A shepherd brought her up, and she still looks round",
          "mutton fat, from the hand of somebody who isn't afraid",
          "an old fold on the down, with the gate still shut, and she shuts it after her",
          ("A paw print, a paw print, a paw print, and a hole where the fourth one hurts.",
           "A dog's collar hangs on a thorn, at the height of a wolf's mouth. There are eleven more along the hedge, in order of size.",
           "She's on the far side of the dew pond, drinking, with her bad foot in the water. She hasn't seen you. She's smelled something, and is thinking about it."),
          "a grey ear with a shepherd's notch in it", "She lies down as she'd lie down by a fire. In the fold behind her the gate swings to."),
    Beast("bishop", "The Bishop", "giant_boar", "hills", "a white boar with a red hump like a cope, and a temper",
          "Has been into three chapels for the wafers. In the third there was a service going on. It stayed for the sermon, and then it went for the font.",
          "hide", "the place behind its left shoulder, where the smith's spear went in eleven years ago and never came out",
          "communion wafers, or failing that a really good apple",
          "a hollow under the roots of a yew, in a churchyard that lost its church",
          ("A field, ploughed. Nobody ploughed it. It's been done very thoroughly, and in a bad mood.",
           "A pew, out here, halfway up a hill. It's been sat on.",
           "There's a white back in the bracken, going up and down like something at sea. It's eating windfalls, one at a time, and grumbling."),
          "a yellow tusk with a spear's rust in it", "It goes down on its knees first, which people will talk about."),
    Beast("lodger", "The Long Lodger", "giant_constrictor", "swamp", "a snake as thick as a miller, and longer than the mill",
          "Lives under the mill at Sallow Weir. Pays no rent. Since midwinter we've lost nine geese, a goat, and the man who came to see about the geese.",
          "old", "cold. Get its blood cold, with wet sacking or a wind off the water, and it's no more than any other snake",
          "geese, and it wants them to walk in by themselves",
          "in the race under the wheel, wound three times round the axle, which is why the flour's late",
          ("The reeds lie flat in a line, as if somebody had pulled a very long sack through them, and then gone back for the sack.",
           "A skin. You pace it out. You pace it out again, and decide not to tell the others.",
           "The log you were going to sit on breathes in."),
          "a yard of patterned skin", "It takes a long time to be sure that all of it knows."),
    Beast("nobody", "Old Nobody-Home", "owlbear", "forest", "an owlbear as big as a hay cart, white round the eyes",
          "It knocks. Then it waits, politely, the way you would. Then it comes in. Four farms so far. We've stopped answering, and it's started trying the windows.",
          "swift", "being hooted back at. In thirty years nobody's ever answered it, and it doesn't know what comes next",
          "honey, bread, and the milk that's put out for the cat",
          "in a barn at Hob's End, on a heap of other people's front doors",
          ("Feathers in a hedge, as long as your arm. Below them there's a footprint with a chicken in it. The chicken's all right. It's just very quiet.",
           "A door stands in the middle of the wood, in its frame. There are scratches on it, at the height where you'd knock.",
           "Tock, tock, tock. It's trying a hollow tree. It puts its great round head on one side, and listens."),
          "a brass door knocker, worn thin", "It puts out one paw, and knocks on the ground, twice. Nobody says anything on the way back."),
    Beast("clatter", "Mother Clatter", "giant_scorpion", "desert", "a scorpion you could stable a horse under, with her children on her back",
          "The caravans hear her before they see her: a sound like somebody putting plates away. She counts them, at night. The children. If the number's wrong, she comes to look for it among your things.",
          "venom", "being counted at, out loud and wrong. She has to begin again, and forgets her sting",
          "camels, but only the ones at the back",
          "in the dry well at Three Palms, with her tail up, like a bucket somebody forgot",
          ("Small holes in the sand, two by two by two by two. Far too far apart.",
           "A camel, sitting up very straight. There's nothing in it.",
           "Clatter, clatter. It comes over the next dune, stops, and somebody very large is counting under her breath."),
          "a sting as long as a sickle", "The children get down, one after another, and walk off in a line. There were thirty-one, after all."),
    # --- For people who've done this before -----------------------------------------------------------------
    Beast("toll", "The Toll-Taker", "bulette", "grassland", "a landshark, grey as a gatepost, with a fin like a church door",
          "It takes every second cart at the Four Arms crossroads. Only ever the second. So everybody waits for somebody else to go first, and nobody's moved for nine days.",
          "hide", "the soft place under the plate on its back, which it lifts when it's surprised by a drum",
          "horses, with the cart as a sort of crust",
          "forty feet under the milestone, and that's why the milestone's crooked",
          ("The road has a wave in it. It wasn't there this morning. You're nearly sure of that.",
           "Half a cart. It's been cut as you'd cut cheese. The horse's bridle is still ringing.",
           "The gravel at your feet begins to dance, very lightly, all the little stones at once."),
          "a grey plate the size of a table", "It goes under one last time, and stops halfway. They'll have to build the road round it."),
    Beast("quiet", "Big Quiet", "invisible_stalker", "hills", "nobody's ever seen it, and that's the trouble",
          "You notice that the birds have stopped. Then you notice that Tom has. We'd describe it, if we could. We've drawn a picture, below. [Below, there's a frame with nothing in it.]",
          "ward", "flour. A baker threw a bag of it once, out of sheer fright, and hit it with a rolling pin until it left",
          "nothing, as far as anybody knows. It's got something against whistling, though",
          "in a sheepfold with no sheep, where the grass lies flat in the shape of somebody very tall",
          ("There's no birdsong. You hadn't noticed that there was any until it wasn't there.",
           "Footprints come up the path towards you, one after another, while you look at them. Then they stop to look at you.",
           "It's raining. In one place it isn't."),
          "a jar with nothing in it, that's a little too heavy", "The birds begin again, all of them at once, like an audience."),
    Beast("bells", "The Bell-Thief", "wyvern", "mountains", "a wyvern, black, with verdigris in its teeth",
          "Seven bells, from seven steeples. It's got a nest of them up there. The whole valley's been late since spring, and there've been two weddings where nobody could prove that they'd happened.",
          "venom", "a cracked bell. It can't bear the note, and its tail goes down like a scolded dog's",
          "sheep, and it likes them ringing",
          "on the Tooth, in a nest of seven bells, and it turns over in the night, and the whole valley sits up",
          ("Bong, says the mountain, a long way up. It's twenty past three.",
           "There's a clapper in the grass, as long as your leg, and licked quite clean.",
           "It's on a rock across the gorge, with the sun behind it, polishing something with its chin."),
          "a black sting with a bell's green on it", "It falls through its own nest, and for a full minute it's noon in the whole valley."),
    Beast("nine", "Old Nine", "hydra", "swamp", "a hydra. It had five heads, and then people began to help",
          "NOTICE. Whoever is cutting off the heads is asked to STOP. It is not helping. There were five. It is Old Nine now and they have started to disagree with each other.",
          "old", "a hot iron on the stump, the way you'd seal a letter. It's no use growing one if there's nowhere to put it",
          "whatever the head on the left says. They take turns",
          "round an island in the Lower Fen, with one head awake. It's always the same one, and it's furious about it",
          ("Bite marks in a willow, of nine sizes. They seem to have been having a discussion.",
           "The mist is coming from nine places, close together, in and out. Two of them are snoring.",
           "Eight heads are asleep in the rushes. The ninth looks straight at you, opens its mouth, and yawns."),
          "nine teeth on a string, none of them alike", "They go one after another, from the right. The last one's the one that never slept. It looks relieved."),
    Beast("coat", "The Old Coat", "tyrannosaurus_rex", "grassland", "a great lizard on two legs, with half a circus tent on its back",
          "It came through the fair on the Saturday. It's still wearing the tent. There may be somebody in the tent. The brass band would like its tuba back.",
          "swift", "standing still. It sees what moves, and nothing else, and it has to start over",
          "oxen, off the spit or on it",
          "in the quarry at Long Barrow, under the canvas, and on windy nights it flaps",
          ("Three toes, in the mud, with a duck swimming in the middle one.",
           "There's a ticket on a bramble. ADMIT ONE. The bramble's been trodden into the ground, along with an oak.",
           "Something says OOMPAH, faintly, each time it breathes out."),
          "a tooth like a ploughshare", "The canvas comes down over it, quite slowly, with the stripes outermost."),
    # --- For names that are known in other towns ------------------------------------------------------------
    Beast("red_road", "The Red Road", "remorhaz", "arctic", "a remorhaz, a hundred legs and a furnace with a mouth at one end",
          "It melts its way. There's a road through the glacier now, as straight as a rule and as smooth as a bottle, and at night it glows. Do NOT use the road.",
          "ward", "the hour before dawn. It banks its fire down then, and the plates go dull, and iron bites",
          "mammoth, cooked, though it doesn't think of it as cooking",
          "at the end of the road. It's always at the end of the road. That's what makes it a road",
          ("There's a warm wind out of the ice. It smells of hot pennies.",
           "The road. You could shave in it. Far down in the walls, a mammoth goes by, very slowly, on its way to the sea.",
           "The ice in front of you turns pink, then orange. There's a sound like a kettle that means it."),
          "a plate that's never gone cold", "It goes out from the tail to the head, a leg at a time, like lamps along a street."),
    Beast("evening", "Thunder-in-the-Evening", "behir", "mountains", "a behir, blue-black, that goes up a cliff the way other things go down one",
          "Every evening at six there's thunder, and it hasn't rained since June. The goats go up at five and there are fewer at seven. We set the clocks by it.",
          "swift", "copper, driven into the rock with a wire on it. The lightning goes home, and it stands there with its mouth open",
          "goats, at six, and it doesn't care to be kept waiting",
          "in a crack in the Widow's Face, folded eleven times, like a letter",
          ("The goats all look at the same rock. Then they all look at you, and you feel that you've been compared.",
           "HOLD ON, somebody has scratched into the cliff. Further up, in worse handwriting: HOLD.",
           "It's five to six. Your hair stands up, one at a time, beginning with the left side."),
          "a blue horn that hums before rain", "It's a quarter past six, and quite clear, and nobody in the valley knows what time it is."),
    Beast("ladyship", "Her Ladyship", "roc", "coast", "a roc, with a ship's flag round her neck, and airs",
          "She nests in masts. She prefers a three-master, and she likes the crew off first, and shakes it till they are. The Admiralty has asked us to say that she is not theirs.",
          "wits", "a mirror. She's never seen anybody she'd rather look at",
          "whales. The rest is only for the look of the table",
          "on the Needle, in the rigging of eleven good ships, in a westerly you could lean on",
          ("It's got dark. It gets light again. It's got dark. There isn't a cloud in the sky.",
           "A figurehead sits on the beach, sound as a bell, with her arms folded. There's a feather in her lap that you could thatch with.",
           "She comes in over the sea with something in her claws. It's waving. It's a jib."),
          "a pinion as long as a rowing boat", "She folds her wings, first one and then the other, as if she'd been shown to a chair."),
    Beast("sexton", "The Sexton", "purple_worm", "desert", "a purple worm. The front half has been seen, and one was enough",
          "It buries people. Whole caravans, very tidy, in one row, and it smooths the sand over afterwards. If you can hear digging, it isn't too late, but it's getting that way.",
          "hide", "the ring behind the third row of teeth, where there's no plate. It shows when it swallows, so it needs something to swallow",
          "whatever walks in step. Break step. For heaven's sake, break step",
          "it doesn't. It lies down now and then, and the dune on top of it gets a name",
          ("There's a row of small, neat mounds. On the last one somebody has put a hat.",
           "You could swear that that dune was behind you.",
           "The sand's running, all of it, very quietly, towards a place about as wide as a market square."),
          "a tooth you could use for a gravestone", "The sand comes back in, from all round, and smooths itself over. It's very tidy."),
    Beast("dusk", "Auntie Dusk", "adult_black_dragon", "swamp", "a black dragon, very old for her age, with a basket",
          "She came to the naming feast. Nobody'd asked her. She was very nice about it, and gave the baby a spoon. She says that she'll be back for the baby when it can hold the spoon.",
          "wits", "being thanked. It's in some old bargain or other: thank her properly, and by name, and for that hour she can't think straight",
          "children, she says, and laughs, and you laugh too. It's sheep, mostly. It's mostly sheep",
          "in the drowned chapel at Nether Willow, with her chin on the altar, and all the spoons laid out",
          ("There's a light, going along between the alders, at the height of somebody's hand. There isn't a hand.",
           "On a stump, a plate of gingerbread, still warm. Everybody looks at everybody else. Nobody's hungry.",
           "“I can hear you, dears,” says the dark. “I'm only pretending that I can't. It's more fun for you.”"),
          "a small silver spoon", "“Well,” she says, “that wasn't very nice.” It's the last thing that she says, and it's quite true."),
    Beast("iron", "The Foreman", "iron_golem", "hills", "an iron man, twelve feet tall, with a whistle",
          "The mine closed in my grandfather's time. Nobody told him. If he finds you he puts a pick in your hand. If you put it down, he picks YOU up. He's got forty people down there, and they'd like to go home.",
          "ward", "the whistle, blown for the end of the shift. He stops, and wipes his hands, and looks for his coat",
          "coal, two buckets, at seven sharp",
          "standing up, in the lamp room, with a hand out for your token",
          ("Boot prints, two feet long, exactly a yard apart. They don't go round things.",
           "Somebody's put up a board. DAYS WITHOUT AN ACCIDENT, it says, and a number so long that it goes round the back.",
           "Clank. Clank. Clank. A lamp comes round the hill, twelve feet up. “You there,” it says. “You're late.”"),
          "a tin whistle on a chain", "He looks at the clock. It says six. He puts his hand up to his cap, and doesn't take it down again."),
    # --- For the stories themselves ----------------------------------------------------------------------------
    Beast("under_ice", "The King Under the Ice", "ancient_white_dragon", "arctic", "a white dragon, so old that the glacier has a crick in it where he lies",
          "He turned over last winter, and the harbour froze, and it's August. If he wakes up properly there won't be another one. We've a collection going. It isn't much. There's a goose in it.",
          "old", "his own reflection, dead ahead, in good black ice. He's lost to it once already, and he remembers",
          "ships, with the ice still on them",
          "under nine hundred feet of ice. You can see him from above, like a coin in a well",
          ("Your breath falls. It makes a small sound when it lands.",
           "There are birds in the air here, quite a lot of them. They aren't moving. You walk round one.",
           "Far below your boots, in the green, something the length of a street opens an eye. It's the colour of the moon, and about as interested."),
          "a scale of ice that will not melt", "There's a crack, and it goes from there to the sea. On the way home it rains, and people stand out in it with their mouths open."),
    Beast("silence", "The Green Silence", "ancient_green_dragon", "forest", "a green dragon. You've been walking on her for some time",
          "NOBODY WHO GOES INTO THE WOOD SAYS ANYTHING BAD ABOUT HER. They come out again. They're very happy. They'd like you to go in too. My wife wants me to go in. I'm writing this quickly.",
          "wits", "a lie that's better than hers. She collects them, and she'll stop to write it down",
          "good opinions. Also stags",
          "in the heart of the wood, and the wood's arranged round her like skirts",
          ("The path's very well kept. There are benches. On each one there's somebody's name, and TRULY HAPPY HERE.",
           "The trees lean in, a little. It's what you do when somebody at the next table has said something interesting.",
           "“You came,” says the wood. “They said that you would. They said such nice things.”"),
          "a leaf that's made of emerald, or the other way about", "All through the wood, people sit up, and look at their hands, and ask each other what year it is."),
    Beast("harvest", "The End of the Harvest", "tarrasque", "grassland", "the tarrasque. There's one. This is the one",
          "It comes when the barns are full. It's in the parish book: 1041, 1141, 1241. The writing's different each time, and says the same thing. THIS IS THE YEAR. We've had a very good summer.",
          "old", "the scar under its jaw, where somebody very nearly managed it. Three hundred years ago she carved on the church wall where to look, and ran out of room for her name",
          "counties",
          "under Harrow Hill. Harrow Hill is its shoulder",
          ("The rabbits are leaving. So are the foxes, beside them. Nobody's looking at anybody.",
           "There's a village, and then there's half a village, and then there's a valley that isn't on the map.",
           "It stands up. It goes on standing up. The sun goes behind it, and it's evening, and a cow bell rings somewhere, once."),
          "a splinter of its shell that nothing scratches", "Everybody waits for it to get up again. They wait all night. In the morning somebody, very carefully, starts on the barley."),
)  # fmt: skip
BEAST = {one.key: one for one in BEASTS}
# Whose head it lifts. A beast is an it, to a hunter; some of them would have something to say about that.
OWN = {
    "margery": "her",
    "clatter": "her",
    "ladyship": "her",
    "dusk": "her",
    "silence": "her",
    "iron": "his",
    "under_ice": "his",
}
