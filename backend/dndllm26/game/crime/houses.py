"""Houses that somebody might like to visit when nobody's looking, and what stands between the street and the strongbox.

A house has five things in the way: a wall, a yard, a floor, a lock and the way out again. Each of them can be taken in
three ways. Which ones a house has is settled when the week begins, and whoever looks at it by day can learn what's there."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Way:
    label: str
    skill: str
    dc: int
    good: str
    bad: str


@dataclass(frozen=True)
class Obstacle:
    key: str
    name: str  # what's learned by casing the place
    told: str
    ways: tuple[Way, ...]


@dataclass(frozen=True)
class House:
    key: str
    name: str
    owner: str
    look: str
    prizes: tuple[str, ...]  # what's worth taking, the best of it first
    rich: float = 1.0
    hard: int = 0


HOUSES = (
    House("spice", "the House with Blue Shutters", "Osric Pell, spice merchant", "Four floors, blue shutters, and a smell of cloves that you can follow in the dark.",
          ("a saffron box in chased gold", "a set of scales with silver pans", "a ledger that somebody would pay to have back")),
    House("judge", "the Judge's Lodging", "Justice Amity Crowe, who has never let anybody off", "A thin grey house that seems to be looking at you over its spectacles.",
          ("a gavel with an opal in the handle", "a portrait of a stern man with a lazy eye", "a drawer of confiscated rings"), 1.1, 1),
    House("widow", "Widow Marchbanks's", "the Widow Marchbanks, four times a widow", "Roses, lace curtains, and four brass plates by the door, one for each husband.",
          ("a necklace that all four of them paid for", "a silver tea service, engraved “To Humphrey”", "a very good wig")),
    House("painter", "the Studio on Pickle Stairs", "Ilario Fontane, painter to people who can't say no", "All glass on the north side, and a skylight that somebody has propped open with a brush.",
          ("a small, dark painting of a bright, large pear", "a jar of ground lapis", "a sketchbook of the best families, not at their best"), 0.9, -1),
    House("alchemist", "Vessel and Daughter", "Miriam Vessel, alchemist, and her daughter", "The chimney smokes green on weekdays. There's a sign: “Please Do Not Touch”, and another, newer: “Really”.",
          ("a flask of quicksilver that rolls uphill", "a set of platinum crucibles", "a recipe for something that isn't soup"), 1.1, 1),
    House("bank", "the Counting House in Eel Lane", "Garrick & Garrick, moneylenders", "No sign. No windows below the second floor. One door, and it opens inwards.",
          ("a bag of uncut stones", "a pair of bearer bonds", "forty years of other people's wedding rings"), 1.4, 2),
    House("captain", "Anchor Rest", "Captain Boll, retired, mostly", "A house built like a ship, with a mast in the garden and somebody on watch, out of habit.",
          ("a jewelled sextant", "a parrot cage in solid silver", "a map case, sealed")),
    House("priest", "the Dean's Garden House", "Dean Ormond, who has given up everything but the best", "A modest little door in a high wall. Behind it, seven kinds of marble.",
          ("a chalice that belongs in the temple", "a prayer book with gold clasps", "a case of the communion wine, the other one"), 1.2, 0),
    House("clock", "Tock's", "Barnaby Tock, clockmaker", "It ticks. All of it does: the door, the gutters, the cat.",
          ("a clock no bigger than a walnut", "a mechanical nightingale", "a drawer of jewels for the bearings"), 1.0, 1),
    House("general", "Victory House", "General Sir Percy Blunt, hero of a battle that he slept through", "Two cannon by the door, polished daily, and a flagpole that you could see from the sea.",
          ("a diamond star, Order of the Something", "a campaign chest in rosewood and silver", "a set of dessert spoons, captured")),
    House("oracle", "the Seventh Floor", "Madame Zephyrine, who knew that you'd come", "A tower between two houses that don't touch it. The light on the seventh floor is always on.",
          ("a scrying glass on a stand of electrum", "a deck of cards with gilt edges, two missing", "an envelope with your name on it, and money inside"), 1.2, 1),
    House("collector", "the Cabinet of Lord Finial", "Lord Finial, who collects", "Every window has something looking out of it: a mask, a skull, a stuffed bear with a tray.",
          ("the left hand of a jade emperor", "a unicorn's horn, or a very old narwhal's", "a tray of coins from cities that aren't there any more"), 1.3, 1),
)  # fmt: skip
HOUSE = {one.key: one for one in HOUSES}

WALL = (
    Obstacle("spikes", "a wall with spikes on it", "The wall is twice your height, and somebody has put iron spikes along the top, and then, for good measure, sharpened them.", (
        Way("Up and over, with a folded blanket", "Athletics", 12, "The blanket takes it. So does the wall, without a word.", "The blanket tears, very slowly, from end to end."),
        Way("There's always a drain", "Investigation", 12, "There's a drain. You'll want to burn these clothes.", "There's a drain, and a grating over it, and it rings like a gong."),
        Way("Knock, with a parcel under your arm", "Deception", 14, "“Round the back,” says a yawn, and leaves the gate open.", "“At this hour?” says somebody who's a good deal more awake than you'd like."))),
    Obstacle("watchman", "a watchman who walks round it", "A watchman walks round the place with a lantern, singing under his breath. It takes him as long as four verses, and he knows five.", (
        Way("Go in the fourth verse", "Stealth", 12, "You're over before the chorus.", "He stops singing. There's nothing so loud as somebody who has stopped singing."),
        Way("Ask him the way to somewhere far away", "Persuasion", 13, "He walks you to the corner, to show you. It's a very long corner.", "He holds up the lantern to see your face, and takes his time."),
        Way("Throw a bottle into the next street", "Sleight of Hand", 12, "He goes to look. They always go to look.", "It lands on a roof, rolls all the way back, and falls at his feet."))),
    Obstacle("ivy", "old ivy, up to the second floor", "There's ivy up to the second floor. It's a hundred years old, and it looks as if it would hold a person, and it's thinking about it.", (
        Way("Climb it", "Athletics", 12, "It holds. A family of sparrows looks at you with contempt.", "It lets go of the wall, a yard at a time, like somebody taking off a glove."),
        Way("Climb it lightly", "Acrobatics", 12, "You go up it like a rumour.", "A flowerpot goes the other way."),
        Way("Talk the sparrows round first", "Animal Handling", 13, "Not a cheep. One of them moves over.", "Forty sparrows have something to say about it."))),
    Obstacle("dinner", "a dinner party, with a great many coaches", "Lights, music and coaches: they've got guests tonight. It's the best night of the year to come in by the front door, if one looks as if one ought to.", (
        Way("Walk in as if you were late", "Performance", 13, "You hand somebody your hat. It's a lovely party.", "“And you are?” says the hostess, with all of her teeth."),
        Way("Come in with the oysters", "Deception", 12, "Nobody has ever looked twice at somebody who's carrying oysters.", "The cook counts his people. He counts them again."),
        Way("Over the roofs, from next door", "Acrobatics", 13, "Under you they're dancing. You're keeping time without meaning to.", "The skylight is just where they've put the harp."))),
    Obstacle("alley", "an alley, and a gate with an old lock", "There's a gate in the alley, and a lock on it that was old when your grandmother was young.", (
        Way("Pick it", "Sleight of Hand", 12, "It opens as if it had been waiting to be asked.", "It screams. There's no other word for it."),
        Way("Lift the gate off its hinges", "Athletics", 13, "Up, across, down. You even put it back.", "Up, across, and then all of it, down."),
        Way("The baker's boy has a key. Everybody knows that", "Persuasion", 13, "It costs you a bun, and your promise to bring it back.", "He has a key. He also has a mother, who sleeps lightly."))),
)  # fmt: skip
YARD = (
    Obstacle("dogs", "two dogs, and they aren't the friendly kind", "Two dogs. They don't bark. They've got up, that's all, and they're looking at you with their heads on one side.", (
        Way("Sit down, and let them come", "Animal Handling", 13, "They're called Duchess and Knife. Knife likes to have his stomach scratched.", "Duchess wags her tail. Knife hasn't got one."),
        Way("A sausage for each, thrown well", "Sleight of Hand", 12, "One left, one right. You'll never get them back, and you never had them.", "Both to the left. Knife is on the right."),
        Way("Along the top of the fence", "Acrobatics", 13, "They walk along under you, all the way, politely.", "The third board was only leaning there."))),
    Obstacle("gravel", "fresh gravel, raked every evening", "Gravel. Fresh, deep, raked into a pattern, from the wall to the house. It was put there by somebody who knew what he was doing.", (
        Way("One step for every breath of wind", "Stealth", 13, "It takes a quarter of an hour. You've never known a garden so well.", "The wind stops. You don't."),
        Way("Along the flower bed, on the edging stones", "Acrobatics", 12, "You don't so much as bend a tulip.", "Those weren't stones. They were hedgehogs."),
        Way("Take the gardener's rake, and rake", "Deception", 13, "Somebody looks out, sees somebody raking, and goes back to bed.", "“Tom?” says a voice. “Tom's here in the kitchen.”"))),
    Obstacle("peacock", "a peacock, awake", "There's a peacock on the lawn, and it's awake. It has seen you. It opens its beak, slowly, like somebody who is about to give a speech.", (
        Way("Look away first", "Insight", 13, "It has won, and it knows it. It goes to tell the pond.", "It wasn't about that."),
        Way("Throw your cloak over it", "Athletics", 13, "The cloak walks away across the lawn, in silence.", "The cloak has a great deal to say."),
        Way("Bow", "Performance", 14, "It bows back. It would never have expected this from a burglar.", "It thinks that you're making fun of it. You were, a little."))),
    Obstacle("maze", "a garden maze, and it's the only way", "Hedges, twelve feet high. It isn't a garden, it's a maze, and the house is somewhere in the middle of it.", (
        Way("One hand on the hedge, and walk", "Survival", 12, "Left, left, right, bench, left, house.", "Left, left, right, bench, left, bench."),
        Way("From the top of the first hedge you can see it all", "Athletics", 13, "It's a lovely maze. From up here it's a corridor.", "The hedge is fifty years old, and only the outside of it is hedge."),
        Way("Ask yourself where a rich man would want to be found", "Insight", 13, "There's a second way in, for the owner, behind the statue with the grapes.", "There are eleven statues with grapes."))),
    Obstacle("statue", "a statue that isn't always in the same place", "There's a stone knight beside the path. There's a mark in the grass where he stood this morning, and it's over there.", (
        Way("Walk when he isn't looking", "Stealth", 14, "You get as far as the door. When you look round, he's facing the wall, counting.", "He's quicker than he looks. He's a good deal quicker."),
        Way("Read what it says on the plinth", "Arcana", 13, "“Good evening, Sir Humphrey” is the word. He salutes, and sinks back into stone.", "It says: “Do not read aloud.” You've read it aloud."),
        Way("Hang your lantern on his sword, and go the other way round", "Deception", 13, "He's very taken with the lantern.", "He holds it up, to see you better."))),
)  # fmt: skip
FLOOR = (
    Obstacle("stairs", "a staircase that creaks", "The stairs creak. They creak when nobody's on them. Up on the landing there's a door ajar, and behind it somebody's snoring, in a good steady rhythm.", (
        Way("On the snores", "Stealth", 12, "Step, snore. Step, snore. On the last one they turn over, and you wait, on one leg, for as long as it takes.", "Step, snore. Step."),
        Way("Up the banister", "Acrobatics", 13, "It's better than stairs. You wonder why people use anything else.", "The knob at the end was only resting there."),
        Way("Count which ones creak", "Investigation", 12, "Two, five, six, and eleven, but only on the left.", "And seven."))),
    Obstacle("child", "a child who doesn't sleep", "There's a small person on the landing, in a nightgown, with a rabbit by one ear. She looks at you with interest. “Are you a burglar?” she says.", (
        Way("“I'm the tooth fairy's cousin”", "Performance", 13, "She thinks about it. Then she shows you a tooth, and where Papa keeps the key.", "She thinks about it. “MAMA,” she says."),
        Way("“Yes”", "Persuasion", 13, "“Oh,” she says. “Mind the third step.” And she goes back to bed.", "“Oh,” she says. “PAPA.”"),
        Way("Tell her a story, a short one", "Insight", 12, "She's asleep before the dragon.", "She has questions about the dragon. She has a great many questions about the dragon."))),
    Obstacle("bells", "threads across the corridor, with bells on", "Something shines in the corridor, at the height of your shin, and at the height of your knee, and at the height of your neck: threads, and on every thread a little silver bell.", (
        Way("Over, under, over", "Acrobatics", 13, "You come out at the other end with your arms over your head, like somebody who has won something.", "Ting."),
        Way("Cut them, one after the other, and hold the bells", "Sleight of Hand", 13, "Eleven bells, in your pocket, wrapped in a sock.", "Ten bells, in your pocket."),
        Way("See where they lead", "Perception", 13, "All of them go to one hook. You unhook it.", "All of them go to one hook, and one goes to the cook."))),
    Obstacle("butler", "a butler who's still up", "A door opens. It's the butler, in his shirtsleeves, with a candle and a glass of what isn't his. The two of you look at each other for some time.", (
        Way("“I won't tell if you won't”", "Persuasion", 13, "He raises the glass. “The study is on the left,” he says.", "He puts down the glass. He's a very honest man, it turns out, after the first one."),
        Way("“There you are! The master's asking for you”", "Deception", 13, "He goes. He goes at some speed.", "“The master,” says the butler, “is at sea.”"),
        Way("“Sit down. How long has it been going on?”", "Insight", 14, "It has been going on since the war. When he's finished he feels much better, and gives you the key.", "He cries, quite loudly."))),
    Obstacle("portrait", "a portrait whose eyes move", "The portrait at the end of the corridor is of a lady with a fan. The fan has moved. So have her eyes.", (
        Way("Say good evening, and ask how she's been hung", "Performance", 13, "“Crooked,” says the portrait. You straighten her. She looks the other way.", "“HUMPHREY,” says the portrait, in a voice like a hunting horn."),
        Way("There's somebody behind it. Go round", "Perception", 13, "There's an old uncle behind it, on a stool, fast asleep, with his eyes against the holes.", "There's an old uncle behind it, and he's been waiting for this for thirty years."),
        Way("Break the spell from the back of the frame", "Arcana", 13, "The lady freezes, with one eyebrow up. She'll be cross about that eyebrow.", "The lady steps out of the frame."))),
)  # fmt: skip
LOCK = (
    Obstacle("strongbox", "a strongbox with three keyholes", "A strongbox, black, as big as a pig, with three keyholes in it. Two of them are lying.", (
        Way("Listen to it, and take your time", "Sleight of Hand", 14, "The middle one. It sighs when it opens.", "A needle comes out of the middle one, and a little hammer hits a little bell."),
        Way("Look for the scratches", "Investigation", 13, "There are scratches round the left one, where somebody has come home late.", "There are scratches round all of them."),
        Way("Pick up the whole thing", "Athletics", 15, "You'll open it at home. It's only a matter of the knees.", "It was standing on something. The something clicks."))),
    Obstacle("bookcase", "a door behind a bookcase", "There's no safe. There's a library, and one shelf with no dust on it.", (
        Way("Which book has been read to pieces?", "Investigation", 13, "“A History of Drains”, volume two. The bookcase swings like a gate.", "It was “A History of Drains”, but volume one is wired to the kitchen."),
        Way("There's a draught. Follow it", "Perception", 13, "It comes from behind the atlas. So does the wall.", "It comes from the door, that has just been opened."),
        Way("What would a person like that be ashamed of having read?", "Insight", 14, "“Only a Milkmaid.” It opens at once.", "They weren't ashamed of it at all. They're holding the next volume, in the doorway."))),
    Obstacle("ward", "a magic lock that asks a question", "There's a brass face on the door of the vault. It opens one eye. “Whose house is this?” it says.", (
        Way("“Mine”, in the owner's voice", "Performance", 14, "“Quite right, sir,” says the brass face.", "“You've got a cold, sir,” says the brass face. “I'll wake somebody.”"),
        Way("Find where the spell was joined, and press there", "Arcana", 13, "It yawns, and goes on yawning, and you walk in through the yawn.", "It sneezes. All the lamps in the house go on."),
        Way("“Whose do you think?”", "Persuasion", 14, "Nobody has ever asked it. It would like the owner to be you. It lets you in.", "“I'm not paid to think, sir,” it says, and rings."))),
    Obstacle("bed", "the key, on a string, round somebody's neck", "The box is under the bed. The key's on a string. The string's round a neck, and the neck is asleep, on its back, with its mouth open.", (
        Way("The scissors, and then the string", "Sleight of Hand", 14, "Snip. The neck smiles about something, and turns over.", "Snip. One eye opens. Only the one."),
        Way("Whisper, and see what it says", "Deception", 14, "“Is that you, Mother?” it says. It is, for a minute. Mother needs the key.", "“Is that you, Mother?” it says. Mother, it seems, has been dead for years."),
        Way("Bring the box to the key", "Stealth", 14, "On your stomach, an inch at a time, till the key hangs down into the lock by itself.", "It turns out that there's a cat under there, too."))),
    Obstacle("window", "a glass case under the only lamp", "It's not in a box at all. It's on a velvet cushion, under glass, in the middle of the room, with a lamp over it. That's much worse.", (
        Way("Take it, and put something as heavy in its place", "Sleight of Hand", 14, "One pear, slightly bruised. Nothing happens. You find that you've been holding your breath since the garden.", "The pear is a little lighter than you thought."),
        Way("See what's under the cushion first", "Investigation", 13, "A spring, a wire and a crossbow, and a label with the maker's name. You unhook the spring.", "A spring."),
        Way("From above, by a rope", "Athletics", 14, "Head down, one hand, and you even close the lid.", "Head down, one hand, and then the lamp."))),
)  # fmt: skip
OUT = (
    Obstacle("dawn", "it'll be getting light", "It's later than you thought. There's a line of grey over the roofs, and under it the milkman, the lamplighter, and somebody with a broom.", (
        Way("Take the broom that's leaning by the door", "Deception", 12, "“Morning,” says the milkman. “Morning,” you say. You sweep yourself round the corner.", "“That's my broom,” says somebody."),
        Way("Over the roofs", "Acrobatics", 13, "The sun comes up. From here you can see the whole town, and it can't see you.", "A slate goes, and then its friends."),
        Way("In the milk cart", "Stealth", 12, "It's a slow ride, and a cold one, and nobody looks into a milk cart.", "The milkman looks into the milk cart."))),
    Obstacle("patrol", "the watch, changing over", "The watch is changing over, right in front of the gate: six of the old ones, six of the new ones, and a sergeant who likes to talk.", (
        Way("March out with the old ones", "Performance", 13, "Left, right, left, right. At the corner somebody wishes you good night, by a name that isn't yours.", "“You,” says the sergeant. “Since when have we been seven?”"),
        Way("Wait till he's told the one about the goat", "Stealth", 12, "Everybody knows the one about the goat. Everybody shuts their eyes at the end.", "You laugh. Everybody else has heard it."),
        Way("There was a cellar with a coal hole", "Survival", 12, "It comes out in the next street. You come out a different colour.", "It comes out between the sergeant's boots."))),
    Obstacle("neighbour", "a neighbour who can't sleep", "There's an old lady at the window across the street, in a nightcap, with a cup of tea. She's looking straight at you. She raises the cup.", (
        Way("Raise your hat", "Persuasion", 12, "She draws the curtain, with tact. She never liked them.", "She rings for her maid, and the maid rings for somebody else."),
        Way("Be a drunk who has got the wrong house", "Performance", 12, "You sing. You fall over a bush. She shakes her head, and shuts the window.", "You sing. Lights go on, in all the houses, one after the other."),
        Way("Back in, and out by the kitchen", "Stealth", 13, "The cat holds the door for you, more or less.", "The cook gets up early."))),
    Obstacle("friend", "somebody else, with the same idea", "There's somebody on the wall, coming the other way, with a sack. An empty one. He looks at yours, and he isn't pleased.", (
        Way("“Third floor's still full. Mind the bells”", "Persuasion", 13, "Honour among thieves: he gives you a leg up.", "“Halves,” he says, a great deal too loudly."),
        Way("Show him what you've got in your other hand", "Intimidation", 13, "He remembers that he's left the kettle on, and goes back the way that he came.", "He's got one, too, and drops it, on a greenhouse."),
        Way("Be quicker", "Athletics", 13, "You're over, down, and in the crowd before he's finished being surprised.", "Both of you go over. The wall comes too."))),
)  # fmt: skip
ZONES: tuple[tuple[str, tuple[Obstacle, ...]], ...] = (
    ("The wall", WALL), ("The yard", YARD), ("The house", FLOOR), ("The lock", LOCK), ("The way out", OUT),
)  # fmt: skip
OBSTACLE = {one.key: one for _zone, them in ZONES for one in them}
TRINKETS = (
    "a silver candlestick", "a pair of opera glasses", "a gold thimble", "a snuffbox with a hunting scene", "a jade frog", "a signet ring",
    "a purse left on a chair", "a pearl button, and then eleven more", "a small bronze horse", "a crystal stopper",
)  # fmt: skip
