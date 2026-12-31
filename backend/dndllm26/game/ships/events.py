"""What happens at sea. Somewhere between two ports the wind changes, or somebody shouts from the masthead.

Every one of these has two or three ways to go about it: a check, or something that it costs. What follows is an
Effect: days won or lost, damage to the ship, cargo over the side, a happier or an angrier crew, coin, or a fight."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Effect:
    said: str
    days: int = 0  # lost, or won when it's below zero
    hull: str = ""  # dice of damage to the ship, before her threshold: "4d10"
    cargo: int = 0  # hundredths of the hold that go over the side
    crew: int = 0  # how they feel about it
    gold: int = 0  # times a hundred at the first levels, and more later
    hurt: str = ""  # dice of damage to the hero
    find: str = ""  # "map" or "magic"
    fight: str = ""  # a ladder of stories/shape.py
    boss: bool = False


@dataclass(frozen=True)
class Choice:
    label: str
    good: Effect
    skill: str = ""  # without one, it's simply done
    dc: int = 13
    bad: Effect | None = None


@dataclass(frozen=True)
class Event:
    key: str
    title: str
    told: str
    choices: tuple[Choice, ...]
    level: int = 1  # not before the hero is this strong
    air: bool = True  # whether an airship could meet with it


EVENTS = (
    Event("storm", "A Sky Like a Bruise",
          "To windward the sky has gone the colour of a bruise. The gulls have left, all at once, like guests who've heard the host sharpen a knife.", (
        Choice("Run before it, with everything up that will hold", Effect("She flies. Nobody sleeps, nobody eats, and in the morning you've made two days in one.", days=-1, crew=1), "Survival", 14,
               Effect("The topmast goes, with a noise like a gun, and takes half the rigging along.", hull="6d10", crew=-1)),
        Choice("Lash everything down and ride it out", Effect("It takes a day and a night. The cook makes soup, somehow, at an angle.", days=1)),
        Choice("Take the wheel yourself, bows on to every wave", Effect("Forty times she goes up like a stair and down like a stone. The crew will tell this one.", crew=2), "Athletics", 15,
               Effect("The forty-first wave comes over the bow, and takes what isn't nailed down, and some of what is.", hull="4d10", cargo=10, hurt="2d6")),
    )),
    Event("calm", "Nothing At All",
          "The wind drops, and doesn't pick itself up again. The sea's like a plate. Somebody's sneeze can be heard from one end of the ship to the other.", (
        Choice("Wait", Effect("Two days. Everybody learns to juggle.", days=2)),
        Choice("Put the boats out, and tow her", Effect("Hand over hand, song after song, until a ripple comes over the water like a cat.", days=1, crew=-1)),
        Choice("Whistle for a wind, as the old hands do", Effect("It's nonsense, of course. The sails fill in the middle of the second verse.", crew=1), "Performance", 15,
               Effect("The old hands look at each other. You were flat, and the sea heard it.", days=2, crew=-1)),
    ), air=False),
    Event("pirates", "A Black Speck",
          "There's a sail behind you that was a black speck at breakfast. By noon it has oars, and a flag that nobody needs to have explained.", (
        Choice("Outrun them", Effect("You throw the wind at them all afternoon. At dusk they shake their fists, quite small.", crew=1), "Survival", 14,
               Effect("They know these waters better than you do. A hook comes over the rail.", fight="raiders")),
        Choice("Let them come, and then change their minds", Effect("They come over the rail with knives in their teeth.", fight="raiders")),
        Choice("Talk: a captain always likes to talk", Effect("It turns out that you know the same tavern. He takes a barrel of something, for the look of it.", cargo=3), "Persuasion", 15,
               Effect("He listens to the end, and nods, and says: “Take it all.”", fight="raiders")),
    )),
    Event("fog", "The Bell That Isn't Yours",
          "Fog, so thick that the masthead has gone. There's a ship's bell in it, close, ringing every minute. When you ring yours, it stops.", (
        Choice("Steer by the sound of the water on the rocks", Effect("Rocks to the left, rocks to the right, and then swell, and light. Nobody talks about the bell.", crew=1), "Perception", 14,
               Effect("There's a grinding under your feet that everybody feels in their teeth.", hull="5d10")),
        Choice("Drop the anchor, and wait", Effect("In the morning it's clear, and there are eleven rocks round you like a crown.", days=1)),
        Choice("Call out, and ask who's there", Effect("“The Constance, of Gullhaven,” says a voice. “Would you take our letters?” A bag lands on the deck. It's sixty years old. There's money in it, for the post.", gold=1), "Religion", 14,
               Effect("The voice says your name. After that nobody will take the night watch alone.", crew=-2)),
    )),
    Event("stowaway", "Flour",
          "Somebody has been at the biscuits. There are footprints in the flour, small ones, and they end at a barrel that sneezes.", (
        Choice("Give her a hammock and a mop", Effect("She's eleven, she's called Tib, and she can go up a mast like a squirrel. By the third day she has everybody's knives sharpened.", crew=2)),
        Choice("Ask what she's running from", Effect("From an uncle, with a cargo that isn't in his books. She knows where he hides the key, and doesn't mind who has it.", gold=2, crew=1), "Insight", 13,
               Effect("“Nothing,” she says. She never says another word, and at the next port she's gone, and so is the silver spoon.")),
        Choice("Turn back, and put her ashore", Effect("It's the proper thing to do. The crew finds it a little too proper.", days=2, crew=-1)),
    )),
    Event("derelict", "Dinner for Nine",
          "A ship, drifting, with every sail set and nobody at the wheel. The table's laid for nine. The soup has been cold for a long time.", (
        Choice("Go aboard, and look in the hold", Effect("Nobody. Nothing. But the hold's full, and the sea gives no receipts.", gold=4, crew=-1), "Investigation", 14,
               Effect("The hold is full. It gets up.", fight="drowned")),
        Choice("Take her in tow: there's a law about salvage", Effect("She's heavy, and she groans at night. But the harbour master counts it out to you, coin by coin.", days=2, gold=5)),
        Choice("Leave her be", Effect("She turns in your wake, slowly, as if she were looking after you.")),
    )),
    Event("overboard", "One Hat, Floating",
          "“Man overboard!” There's a hat on the water, and farther off, a hand. The sea's running high, and she won't turn in less than a mile.", (
        Choice("Go in after him, with a rope round your waist", Effect("You get him by the hair. He's called Osk, he can't swim, he's been a sailor for thirty years, and he'd die for you now.", crew=3), "Athletics", 14,
               Effect("They pull you out blue. They don't pull him out.", crew=-1, hurt="3d6")),
        Choice("Bring her round, whatever it does to the rigging", Effect("Things snap that oughtn't to. But there he is, spitting, holding on to a hen coop.", hull="3d10", crew=2)),
        Choice("Throw him a barrel, and say a prayer", Effect("The barrel floats. You look back for a long time.", crew=-3)),
    )),
    Event("whale", "An Eye",
          "It comes up beside you without a sound, and it's longer than the ship. There's an old harpoon in its back. An eye the size of a plate looks at you, and goes on looking.", (
        Choice("Climb down, and cut the harpoon out", Effect("It holds quite still. Then it goes under you, and for a day and a night there's a current that isn't on any chart, and it goes your way.", days=-2, crew=2), "Animal Handling", 15,
               Effect("It shivers, once, the way a horse shivers off a fly.", hull="4d10", hurt="2d6")),
        Choice("Sail on, quietly", Effect("It sings, after dark. Everybody pretends that there's something in their eye.", crew=1)),
    ), air=False),
    Event("cards", "Five Aces",
          "There's a fight below: cards, a knife, and nineteen people who've taken sides. The first mate looks at you, and then quite hard at the ceiling.", (
        Choice("Walk in between them", Effect("You say one sentence, not loudly. Somebody gives somebody a coin back.", crew=2), "Intimidation", 14,
               Effect("Somebody's fist was already on its way.", hurt="1d6", crew=-1)),
        Choice("Sit down, and ask to be dealt in", Effect("Within the hour they're all losing to you, and there's nothing that brings a crew together like that.", crew=1, gold=1), "Deception", 14,
               Effect("You lose your boots. They like you better for it, in a way.", crew=1, gold=-1)),
        Choice("Double wages until the next port", Effect("Money does what money does.", crew=2, gold=-1)),
    )),
    Event("reef", "White Water",
          "“White water ahead!” The chart says forty fathoms. The chart was drawn by somebody's nephew.", (
        Choice("Thread her through", Effect("Left, left, right, hold it, now! She goes through like a letter through a door.", days=-1, crew=1), "Nature", 15,
               Effect("There's a sound that no captain forgets.", hull="8d10", crew=-1)),
        Choice("Go about, and take the long way", Effect("It's a very long way.", days=1)),
    ), air=False),
    Event("bottle", "Forty Years Late",
          "Something is knocking against the hull, politely. It's a bottle, with a cork in it and wax on the cork.", (
        Choice("Open it", Effect("It's half a map. The other half is on the inside of the label.", find="map"), "Investigation", 13,
               Effect("“Help,” it says. “I'm on the island with the two” - and then the ink has run.")),
        Choice("Throw it back, with a letter of your own", Effect("Everybody writes a line. It takes the whole evening, and three people cry.", crew=2)),
    )),
    Event("customs", "The Cutter",
          "A cutter with a lot of brass on it signals you to heave to. The officer has a list, a pencil and all day.", (
        Choice("Show him everything", Effect("He opens every crate, writes it all down, and finds that you owe him for a stamp.", days=1, gold=-1)),
        Choice("Ask after his mother", Effect("Her hip's much better. He waves you on.", crew=1), "Persuasion", 13,
               Effect("He hasn't got a mother. He opens the crates twice.", days=1, cargo=5)),
        Choice("Hoist a flag that he won't want to argue with", Effect("He salutes. He goes on saluting till he's out of sight.", crew=2), "Deception", 15,
               Effect("It's his own admiral's. There's a fine.", gold=-3, days=1)),
    )),
    Event("singing", "Somebody's Singing",
          "There's a rock, and there are voices on it, and the helmsman has started to smile. Nobody's hands are where they ought to be.", (
        Choice("Sing louder", Effect("It isn't better than theirs. But it has a chorus, and forty people know it.", crew=2), "Performance", 15,
               Effect("By the time that you've got the wax out, she's on the rocks to the knees.", hull="6d10")),
        Choice("Candle wax, in every ear", Effect("For an hour you see their mouths move. One of them is weeping. Then it's just a rock.", ), "Wisdom", 13,
               Effect("You took yours out, to hear only the end of it. They come to meet you.", fight="fey")),
        Choice("Cut the lines, and drift", Effect("You drift past with your hands tied, all of you. It costs a day to sort it out.", days=1)),
    )),
    Event("rats", "The Good Cheese",
          "The rats have found the cargo. The ship's cat has found the rats, has counted them, and is sitting on the captain's table.", (
        Choice("Smoke them out", Effect("They leave in good order, by the anchor cable.", ), "Survival", 12,
               Effect("They leave. So does some of the cargo, as it was on fire.", cargo=10)),
        Choice("Roll up your sleeves, and help the cat", Effect("It's a long night's work, and nobody's proud of it.", cargo=3, crew=-1)),
        Choice("Come to an arrangement", Effect("One cheese, every evening, on the fourth step. They keep to it. Rats have honour.", crew=1), "Animal Handling", 14,
               Effect("They take the cheese, and everything beside it.", cargo=8)),
    )),
    Event("rival", "The Impatience",
          "The Impatience is a yard off your bow, loaded to the rails for the same port as you. Her captain takes off his hat, and bows, and puts up another sail.", (
        Choice("Race her", Effect("You go past the harbour light a length ahead, with your keel in the air. The first in gets the best prices.", days=-1, crew=2, gold=2), "Survival", 15,
               Effect("She's gone by dark. So is your second-best sail.", hull="2d10", crew=-1)),
        Choice("Invite the captain to supper", Effect("Three bottles later you've agreed on who'll sell what, and to whom.", gold=1), "Persuasion", 13,
               Effect("He's charming, eats for four, and knows by now exactly what's in your hold.", cargo=4)),
        Choice("Let her go", Effect("You see her again, two days on, tied up to a rock, with her captain sitting on it. He doesn't wave.")),
    )),
    Event("light", "Blue Fire",
          "It comes after midnight: blue fire on the masts, that doesn't burn. It sits on every rope's end, on the bell, on the tips of people's fingers.", (
        Choice("Tell them what it is", Effect("You explain it, slowly, from the beginning, until they're too bored to be afraid.", crew=1), "Arcana", 13,
               Effect("“So you don't know, either,” says the cook.", crew=-1)),
        Choice("Tell them that it's a blessing", Effect("It gets quiet. Then somebody takes his hat off. They'd sail over the edge for you, for a week or so.", crew=3), "Religion", 14,
               Effect("The old hands know better. It's the souls of the drowned, and they've come about something.", crew=-2)),
    )),
    Event("serpent", "The Rope That Breathes",
          "There's a rope over the rail that nobody has put there. It's as thick as a barrel, it's green, and it tightens.", (
        Choice("Axes!", Effect("It has a head as well.", fight="deep", boss=True)),
        Choice("Feed it", Effect("It takes four barrels and thinks about it. Then the rope slides away over the side, without any hurry.", cargo=12)),
        Choice("Oil, on everything it holds", Effect("It slips, and slips again, and goes down looking hurt.", crew=1), "Sleight of Hand", 15,
               Effect("Now it's holding on harder, and so are you, and you're sliding.", hull="4d10", fight="deep", boss=True)),
    ), level=3, air=False),
    Event("island", "Not on the Chart",
          "An island. It isn't on the chart, and it's got palm trees, a stream, and a door in the side of the hill.", (
        Choice("Go through the door", Effect("Nobody has lived here for a hundred years. They left in a hurry, and with only one pair of hands each.", days=1, find="magic", crew=1), "Investigation", 15,
               Effect("Somebody does live here.", days=1, fight="haunted")),
        Choice("Fill the barrels, and stretch your legs", Effect("Fruit, sweet water, and an afternoon without a deck under it. When you look back from the sea, there's no island.", days=1, crew=3)),
        Choice("Sail by", Effect("That night the lookout swears that it's following you.")),
    )),
    Event("ice", "Mountains",
          "Ice: whole mountains of it, blue at the foot, going the same way as you, and turning over in their sleep.", (
        Choice("Between them, with poles", Effect("You fend off a mountain with a boathook. That's something to have done.", days=-1, crew=1), "Athletics", 14,
               Effect("The mountain doesn't notice.", hull="6d10")),
        Choice("Stand off till they've gone by", Effect("It takes them a day and a half. One of them has a mammoth in it.", days=1)),
    ), air=False),
    Event("mutiny", "A Deputation",
          "Seven of them, hats in their hands. The one at the front has learned it by heart. It's about the wages, and the food, and it gets less polite as it goes along.", (
        Choice("Hear them out, and give way on the food", Effect("You eat what they eat, from that day. It turns out that they were right.", crew=3, gold=-1)),
        Choice("Ask who else would like to be captain", Effect("Nobody would, it seems. The one at the front puts his hat on again.", crew=2), "Intimidation", 15,
               Effect("Everybody would.", fight="raiders", crew=-1)),
        Choice("Remind them what you've come through together", Effect("Somebody laughs, at the bit with the whale. After that it's only a conversation.", crew=3), "Persuasion", 14,
               Effect("“We remember,” says the one at the front. That's the trouble.", crew=-1, days=1)),
    ), level=99),
    Event("merfolk", "Customers",
          "Heads in the water, green and grey, all round the ship. One of them holds up a pearl, and points at the cook's saucepan.", (
        Choice("Trade", Effect("One saucepan, eleven spoons and a weathercock. It's the best business that you've done all year, and theirs too.", gold=3, crew=1), "Persuasion", 13,
               Effect("The pearls are very fine, and turn back to sea foam at sunset.")),
        Choice("Ask them about the way ahead", Effect("They draw it on the deck with wet fingers: here a rock, there a current. It's dry before you've finished, but the mate has it by heart.", days=-1), "Nature", 13,
               Effect("They draw it on the deck. It's a very good drawing of the cook.", crew=1)),
    ), air=False),
    Event("drums", "Drums under the Water",
          "Drums, down there, keeping time. Then they stop. Webbed hands come over the rail, on both sides at once, very quietly.", (
        Choice("Beat to quarters", Effect("They're already on the deck.", fight="deep")),
        Choice("Lamps! All of them, at once", Effect("There's a hiss like a cat's, and the rail's empty again. One of them has left a spear.", crew=1), "Perception", 14,
               Effect("There weren't enough lamps.", fight="deep")),
    ), level=2, air=False),
    Event("wedding", "The Cook and the Carpenter",
          "The cook and the carpenter want to be married, today, before the weather changes. A captain can do that. Everybody's looking at you.", (
        Choice("Do it properly", Effect("You say the words. The bosun plays something on a saw. Nobody will ever be able to say that this isn't a happy ship.", crew=3), "Performance", 12,
               Effect("You marry the cook to the bosun, by mistake. It takes till evening to sort out, and it's still the best day of the voyage.", crew=2)),
        Choice("Give them the good wine as well", Effect("A barrel of the good wine, and tomorrow nobody will be able to hear a bell.", cargo=2, crew=3)),
    )),
    Event("roc", "A Shadow with Edges",
          "A shadow goes over the deck, and it's bigger than the ship. It comes round again, and lower.", (
        Choice("Hold your fire. Hold it. Hold it", Effect("It was after the whale behind you.", crew=1), "Insight", 14,
               Effect("It wasn't.", fight="nests", boss=True)),
        Choice("Every bow and every gun", Effect("That got its attention.", fight="nests", boss=True)),
        Choice("Throw it something to eat", Effect("There goes the livestock.", cargo=6)),
    ), level=5),
)  # fmt: skip
EVENT = {one.key: one for one in EVENTS}
