"""What happens on the way. Every one of these has two or three ways to go about it: a check, or something that it
costs. What comes of it is an Effect: miles won or lost, a wound, coin, food, a guide, a fight, or a good night."""

from __future__ import annotations

from dataclasses import dataclass

ANY = "any"


@dataclass(frozen=True)
class Effect:
    said: str
    days: int = 0  # lost
    miles: int = 0  # won, or lost when it's below zero
    hurt: str = ""  # dice of damage to the hero
    gold: int = 0  # times what a hero of this level calls money; below zero it's paid
    food: int = 0  # rations found, or lost below zero
    find: str = ""  # "map" or "magic"
    fight: str = ""  # a ladder of stories/shape.py
    tired: bool = False  # a level of exhaustion
    guide: bool = False  # somebody who knows the way, till the end of this road
    heart: bool = False  # Heroic Inspiration


@dataclass(frozen=True)
class Choice:
    label: str
    good: Effect
    skill: str = ""
    dc: int = 13
    bad: Effect | None = None


@dataclass(frozen=True)
class Event:
    key: str
    title: str
    lands: str
    told: str
    choices: tuple[Choice, ...]
    level: int = 1


EVENTS = (
    Event("river", "No Bridge", "grassland forest hills mountains swamp",
          "There was a bridge. You can see both ends of it. In the middle there's a good deal of river, brown and busy, with a tree going by in it.", (
        Choice("Swim it with a rope, and bring the others over", Effect("You come out on the far bank a long way down, with the rope still in your teeth.", miles=4), "Athletics", 14,
               Effect("The river has other plans, and shows you several of them.", hurt="2d6", miles=-4)),
        Choice("Look for a ford upstream", Effect("Where the cattle cross, people can. It takes the morning.", miles=-3), "Survival", 12,
               Effect("There's no ford. There's a very nice waterfall.", miles=-10)),
        Choice("Go round by the ferry", Effect("The ferryman counts your heads, and then your purses.", gold=-1)),
    )),
    Event("tracks", "Going the Same Way", ANY,
          "There are fresh tracks in front of you, a dozen people, going your way. One of them limps. One of them's being dragged.", (
        Choice("Go after them", Effect("They hear you too late.", fight="raiders"), "Survival", 13,
               Effect("They were waiting. The one who limped isn't limping.", fight="raiders")),
        Choice("Cut the prisoner loose while they sleep", Effect("He's called Aldo, he's a surveyor, and he knows every path in this country. He'd like to show you, quickly.", guide=True), "Stealth", 15,
               Effect("A twig. It's always a twig.", fight="raiders")),
        Choice("Give them a wide berth", Effect("You go round by the ridge. You look back more often than you need to.", miles=-6)),
    )),
    Event("crossroads", "Four Ways", ANY,
          "A crossroads, with a signpost, and all four arms of it say the same thing: NOT THIS WAY.", (
        Choice("See which arm has been put back on crooked", Effect("Three were moved, and one wasn't. Somebody's idea of a joke, or of a trap.", miles=5), "Investigation", 13,
               Effect("You choose with great confidence. By evening you're at a crossroads with a signpost.", miles=-10)),
        Choice("Go by the sun", Effect("The sun's never told you a lie yet.", miles=2), "Survival", 12, Effect("It clouds over.", miles=-8)),
        Choice("Ask the man who's hanging there, in the cage", Effect("“Left,” he says. “It's always been left.” He's been dead a while, but he's quite right.", miles=6), "Religion", 14,
               Effect("“Right,” he says, and laughs until something falls off.", miles=-8)),
    )),
    Event("inn", "The Inn That Isn't on the Map", ANY,
          "There's a light, and under it an inn, warm and loud, a day from anywhere. The sign's freshly painted. There are no tracks in or out.", (
        Choice("Go in, and be good company", Effect("You sleep like children. In the morning you wake in long grass, rested, with your purse where you left it and a bun beside it.", heart=True), "Performance", 13,
               Effect("The landlord asks what you'll pay with. He doesn't mean coins. You leave by a window.", hurt="1d10")),
        Choice("Pay before you sit down, and thank them twice", Effect("“Manners,” says the landlord, to somebody behind him, and it's just an inn.", gold=-1, heart=True)),
        Choice("Walk on", Effect("It keeps up with you for a mile or so, on the left, and then it gives up.")),
    )),
    Event("sick_village", "A Yellow Rag", "grassland forest hills coast swamp",
          "There's a yellow rag on the first gate, and on the second. A woman on a doorstep holds up her hand: no nearer. Then she looks again, at your packs.", (
        Choice("Stay a day, and do what you can", Effect("It was the well. You show them how to boil it. They've got nothing, and they give you half of it.", days=1, food=4, heart=True), "Medicine", 13,
               Effect("You do what you can. It's the washing and the carrying, mostly. By the end you're grey yourself.", days=1, tired=True)),
        Choice("Leave them food, and go on", Effect("You put it down on a stone, half way. When you look back it's gone, and she's still holding up her hand, but differently.", food=-3, heart=True)),
        Choice("Go round", Effect("It's sensible. Nobody says anything for some miles.", miles=-3)),
    )),
    Event("bear", "Breakfast", "forest hills mountains arctic",
          "You wake because something large is breathing on your boots. It's a bear. It has found the bacon.", (
        Choice("Lie very still", Effect("It eats the bacon, the cheese and one boot, sighs, and goes."
                                        , food=-2), "Insight", 10, Effect("You sneeze.", hurt="2d8", food=-2)),
        Choice("Get up slowly, and explain to it that this is yours", Effect("You could swear that it says sorry."), "Animal Handling", 14,
               Effect("It doesn't see it that way.", hurt="3d8", food=-2)),
        Choice("Bang two pots together", Effect("It goes through the tent, and takes the tent along."), "Intimidation", 12,
               Effect("It's a very old bear. It's quite deaf.", hurt="2d8", food=-2)),
    )),
    Event("fog_bells", "Bells in the Fog", "swamp coast hills forest",
          "The fog comes up to your chin. Somewhere in it there are bells, small ones, going round you in a ring. They get slower when you walk, and stop when you stop.", (
        Choice("Walk towards them", Effect("Goats. Forty goats, and a boy who's been lost since noon. He isn't lost, he says: he just doesn't know where you are. He knows everywhere else.", guide=True), "Perception", 13,
               Effect("There aren't any goats.", fight="fey")),
        Choice("Sit down, back to back, until it lifts", Effect("It lifts towards evening. There's a hoofprint a yard from your foot.", miles=-12)),
        Choice("Ring one of your own", Effect("There's a silence, as if somebody had been corrected. Then one bell goes off to the east, clear as a pointing finger, and you follow it out.", miles=4), "Performance", 14,
               Effect("They like it. They come closer.", fight="fey")),
    )),
    Event("rockfall", "Loose", "mountains hills",
          "One pebble comes down past you, tick, tick, tick, as if somebody up there were trying to attract your attention. Then the whole slope starts to talk.", (
        Choice("Run", Effect("You feel the wind of it on the back of your neck.", miles=2), "Acrobatics", 14, Effect("You outrun most of it.", hurt="3d10")),
        Choice("Get under the overhang, all of you, and hold on to somebody", Effect("It goes on for a very long time. Afterwards the path has gone, and the view's much better.", miles=-5)),
        Choice("See what it's uncovered", Effect("Under the slope there was a door, and behind the door somebody's savings. They've got no more use for them.", gold=3), "Investigation", 14,
               Effect("It wasn't finished.", hurt="4d10")),
    )),
    Event("pass", "The Last House Before the Pass", "mountains arctic",
          "There's a hut, and in it an old couple who've put three people to bed and have two blankets left. “It'll shut tonight,” says the old man, and nods at the pass.", (
        Choice("Cross it now, before the snow does", Effect("You're over the top as the first flakes come. Behind you the pass closes like a book.", miles=10), "Survival", 15,
               Effect("It shuts with you in the middle of it.", tired=True, hurt="2d6", miles=-4)),
        Choice("Stay, and shovel for your supper", Effect("Two days of soup, cards and shovelling. He cheats. She tells you how.", days=2, food=3, heart=True)),
        Choice("Pay the old man to come along", Effect("He goes up it like a goat, talking all the way. She's packed him two lunches.", gold=-2, guide=True)),
    )),
    Event("lights", "Somebody With a Lantern", "swamp",
          "It's getting dark, and there's a light ahead, at about the height of a hand. It waits for you. When you come up to it, it's a little further on.", (
        Choice("Follow it", Effect("It takes you, dry-shod, straight across the worst of it, and bobs once, and goes out. Perhaps it was bored.", miles=9), "Insight", 15,
               Effect("You find out how deep it is.", hurt="2d6", food=-2, miles=-6)),
        Choice("Tie yourselves together, and go by the reeds", Effect("Slow, wet and right. The light looks almost sad.", miles=-2), "Survival", 12, Effect("The reeds are floating.", miles=-9, tired=True)),
        Choice("Make camp on the only dry hump, and don't look at it", Effect("It comes to the edge of the firelight, and stays there till morning, like a dog.", miles=-6)),
    )),
    Event("leeches", "Company", "swamp",
          "You stop at noon to empty your boots. There's more in them than water.", (
        Choice("Salt, and patience", Effect("Eleven. You bury them, and nobody says a few words."), "Medicine", 11, Effect("You miss the twelfth. It's a big one.", hurt="2d6")),
        Choice("Sell them to the next barber", Effect("He counts them twice. He's thrilled.", gold=1), "Persuasion", 12, Effect("He's got his own.", hurt="1d6")),
        Choice("Pull them off and walk on", Effect("It stings for the rest of the day.", hurt="1d8")),
    )),
    Event("mirage", "The Blue Lake", "desert",
          "There's a lake. There are palms by it, and somebody waving. Two of you can see it, and one can't.", (
        Choice("Trust the one who can't", Effect("By and by the lake goes up into the sky, palms, waver and all, and folds itself away.", miles=3), "Insight", 12,
               Effect("You keep looking back at it. It costs you the afternoon.", miles=-6)),
        Choice("Go and see", Effect("It's there. It really is. The woman who waved has been waving for a week, and she's got dates.", food=6, heart=True), "Nature", 16,
               Effect("There's nothing. There's rather a lot of nothing, and you've walked into the middle of it.", miles=-14, tired=True)),
    )),
    Event("sandstorm", "The Brown Wall", "desert",
          "The horizon's got closer. It's brown, and it goes all the way up.", (
        Choice("Dig in, cloaks over your heads", Effect("Nine hours. When you stand up you're the only dunes for miles that say anything.", miles=-10)),
        Choice("Race it to the rocks", Effect("You get there with a yard to spare, and find that everybody else had the same idea: two foxes, a snake and a carpet seller.", miles=2, gold=1), "Athletics", 14,
               Effect("You don't.", hurt="4d6", tired=True)),
        Choice("Let the camel decide", Effect("There's no camel. There is now. She lies down behind you, like a wall with opinions, and in the morning she comes along.", guide=True), "Animal Handling", 15,
               Effect("She decides for herself.", hurt="3d6")),
    )),
    Event("ice", "It Talks", "arctic",
          "You're out on the ice before you know that it's ice. It says so itself: a long, low note, from under your feet, that runs away to the shore and comes back.", (
        Choice("Flat on your bellies, and spread out", Effect("It takes an hour to do a hundred yards. It mutters the whole time.", miles=-2), "Acrobatics", 13,
               Effect("It opens like a mouth.", hurt="3d6", food=-3, tired=True)),
        Choice("Back, the way that you came, in your own footprints", Effect("You go round. It's eight miles, and every one of them's lovely and solid.", miles=-8)),
        Choice("Run lightly", Effect("There's a line behind you like a zip.", miles=6), "Athletics", 16, Effect("It isn't a matter of lightness.", hurt="4d6", food=-3)),
    )),
    Event("tide", "Quick Water", "coast",
          "The sand's hard and flat and much quicker than the cliff path. The gulls are all standing on the rocks. It strikes you that they're all looking the same way.", (
        Choice("Run for the next headland", Effect("You go round it with wet knees, and three miles to the good.", miles=6), "Athletics", 13, Effect("The sea gets there first.", hurt="2d10", food=-2)),
        Choice("Up the cliff, now", Effect("It's all handholds, if you don't look at them too closely."), "Athletics", 14, Effect("You looked.", hurt="3d6")),
        Choice("Back to where the path was", Effect("It's a long way back. The gulls look a little let down.", miles=-7)),
    )),
    Event("wreckage", "What the Sea Didn't Want", "coast",
          "It must have been a big ship. She's all along the beach, for a mile, in no order. There's a sea chest, and a crab sitting on it who's got the look of an owner.", (
        Choice("Open the chest", Effect("Shirts, and shirts, and under the shirts what he'd saved for a house.", gold=3), "Sleight of Hand", 13, Effect("It's the lock that's got the needle in it.", hurt="2d8")),
        Choice("Bury those who're here", Effect("Seven. You put a plank up, and the name of the ship. It feels like enough, and then the tide comes in, very gently.", miles=-6, heart=True)),
        Choice("Look for whoever's behind the footprints", Effect("There's a second line of wreckage further on, and it's quite fresh, and so are they.", fight="raiders"), "Perception", 13,
               Effect("They're looking for you, too.", fight="raiders")),
    )),
    Event("wolves", "Pairs of Eyes", "forest hills arctic grassland mountains",
          "They've been there since noon, on both sides, in no hurry. After dark they're pairs of eyes. You count nine pairs. Then one closes, and you count eight.", (
        Choice("Build up the fire, and sing till morning", Effect("Around three they join in. By dawn they've gone. Nobody's ever going to believe the harmonies.", heart=True), "Performance", 14,
               Effect("They know that one. They don't like it.", fight="wolves")),
        Choice("Leave them the dried meat, and walk", Effect("There's some growling about the shares. It's behind you, and then it's a long way behind you.", food=-3)),
        Choice("Go for the big one", Effect("They scatter from the rush, and then remember that there are nine of them.", fight="wolves")),
    )),
    Event("toll", "A Reasonable Man", "hills forest grassland mountains",
          "A rope across the road, and a table with a cloth on it. The man behind it has a ledger, spectacles, and thirty archers in the trees. “Good morning,” he says. “It's a tenth.”", (
        Choice("Pay it", Effect("He gives you a receipt. It turns out to be good for a year, on all the roads in this country, and he's drawn you a map on the back.", gold=-3, guide=True)),
        Choice("Ask to see the ledger", Effect("“Nobody ever asks,” he says, very moved. You find a mistake in his favour. He waves you through.", heart=True), "Investigation", 15,
               Effect("You find nothing. He takes a fifth, for the time.", gold=-5)),
        Choice("Tell him what happened to the last man who said that to you", Effect("He takes his spectacles off, and thinks about it, and unties the rope."), "Intimidation", 15,
               Effect("He sighs, and shuts the ledger. It seems to be a signal.", fight="raiders")),
    )),
    Event("barrow", "A Door in the Grass", "grassland hills forest",
          "It's raining, and there's a door in the side of a long green mound, standing a hand's breadth open. It's dry in there. You can hear how dry it is.", (
        Choice("Sleep by the door, and touch nothing", Effect("Around midnight somebody comes and tucks the blanket in. You don't open your eyes. You sleep wonderfully.", heart=True), "Religion", 14,
               Effect("You touch nothing. You just lean on something.", fight="bones")),
        Choice("Go further in", Effect("He's been a king, once, and he's let go of what he was holding.", find="magic"), "Investigation", 15, Effect("He hasn't let go.", fight="bones")),
        Choice("Stay out in the rain", Effect("In the morning the door's shut, and the grass over it hasn't been cut in years.", tired=True)),
    ), level=3),
    Event("pilgrims", "Two Hundred Boots", "grassland hills desert coast mountains",
          "Pilgrims, a hundred of them, singing, with a cart of drums. They're going your way, and they've got a great deal of soup.", (
        Choice("Walk along with them", Effect("You learn four songs and forget three. The miles go by like nothing.", food=3, miles=6), "Religion", 11, Effect("You ask which god it is. It takes them until evening to agree.", miles=-3)),
        Choice("Carry the old woman's drum", Effect("She tells you every turning on the road, and who's buried at each.", guide=True)),
        Choice("Trade news with their captain", Effect("The road's bad after the mill. He tells you which stones not to stand on.", miles=5), "Persuasion", 12, Effect("He trades you his. It's all about drums.")),
    )),
    Event("statue", "The One Who's Pointing", "desert grassland mountains hills",
          "A statue, waist-deep in the ground, ten times as tall as you, with its arm out. It's pointing the other way from where you're going. When you've gone by it's still pointing at you.", (
        Choice("See what's at its feet", Effect("You dig till noon. It's a boot, it's a box in the boot, and it's a very old map in the box.", days=1, find="map"), "Athletics", 14, Effect("You dig till noon. It's a boot.", days=1)),
        Choice("Go where it's pointing", Effect("Over the rise there's a road, a real one, paved, that nobody's used for a thousand years, and it goes just where you're going.", miles=14), "History", 14,
               Effect("Over the rise there's another statue. It's laughing.", miles=-10)),
        Choice("Walk on, and don't look round", Effect("You look round.")),
    )),
    Event("tinker", "Pots, Pans, Secrets", ANY,
          "You hear him an hour before you see him. He's got everything on that donkey: kettles, a birdcage, half a door. “I sell, I mend, I listen,” he says. “The listening's free.”", (
        Choice("Buy provisions", Effect("Sausage, hard bread and an onion that he's fond of.", gold=-1, food=8)),
        Choice("Tell him a thing that you've never told anybody", Effect("He nods, for a while, and mends the strap on your pack. It's lighter after that. So's the pack.", heart=True)),
        Choice("Ask what's in the birdcage", Effect("“The way to the coast,” he says, and lets it out. It's a very small bird, and it knows.", guide=True), "Insight", 14, Effect("“A bird,” he says.")),
    )),
    Event("fire", "A Smell of Smoke", "grassland forest hills",
          "The deer go by first, and don't look at you. Then the hares. Then it's quite warm.", (
        Choice("Through the stream, and lie down in it", Effect("It goes over you, roaring, like a cart over a bridge. You come up black, all of you, with white eyes, and start to laugh.", miles=-4)),
        Choice("Burn a patch, and stand in it", Effect("You learned it from a book, and it works, and the fire goes round you like a crowd round a drunk.", miles=2), "Nature", 14, Effect("You learned it from a book.", hurt="4d6")),
        Choice("Go back for the farm that you passed", Effect("A family of five, and a pig. The pig's carried. They've got cousins all along this road, and all of them are going to hear about it.", heart=True, guide=True), "Athletics", 15,
               Effect("You get them out. It takes some skin.", hurt="4d6", heart=True)),
    )),
    Event("stars", "Too Many Stars", ANY,
          "It's a clear night, the clearest that you've ever seen. After a time one of you says it: there's one too many in the Plough. It's looking for somebody.", (
        Choice("Wave", Effect("It dips. It stays over you all night, and in the morning there's dew everywhere but on your blankets.", heart=True)),
        Choice("Steer by it", Effect("It goes along ahead of you like a lad with a torch.", miles=10), "Arcana", 15, Effect("It's not looking for you. It's looking for the sea.", miles=-8)),
        Choice("Pull your blanket over your head", Effect("Very wise.")),
    )),
)  # fmt: skip
EVENT = {one.key: one for one in EVENTS}


def fitting(land: str) -> list[Event]:
    return [one for one in EVENTS if one.lands == ANY or land in one.lands.split()]
