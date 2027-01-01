"""Everybody who'd like a word with whoever holds the land. Each comes with a hat in both hands, a letter, or a pig."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class So:
    """What comes of it. Gold is counted in weeks of taxes, folk in hundredths."""

    said: str
    love: int = 0
    order: int = 0
    grain: int = 0
    gold: float = 0
    folk: int = 0
    fight: str = ""  # one of the ladders in stories/shape.py: it comes to blows
    gift: str = ""  # something for the hero's own pack
    then: str = ""  # a petition that comes of this one, a few weeks on


@dataclass(frozen=True)
class Way:
    label: str
    good: So
    skill: str = ""
    dc: int = 13
    bad: So | None = None
    costs: float = 0  # weeks of taxes, out of the coffers


@dataclass(frozen=True)
class Petition:
    key: str
    title: str
    who: str
    told: str
    ways: tuple[Way, ...]
    season: str = ""  # only then
    work: str = ""  # only when this stands
    low: str = ""  # only when this is nearly gone: it's a crisis, and doesn't wait its turn
    only_then: bool = False  # it comes of another one, and never by itself


PETITIONS = (
    Petition("pig", "Two Women and a Pig", "Marl Tanner and Joan Tanner, no relation",
             "Each says that the pig's hers. The pig has been asked to stand in the middle. It's eating your carpet.", (
        Way("Let the pig decide", So("It walks straight past both of them, and lies down on a small boy called Wat. Nobody had asked Wat.", love=1), "Animal Handling", 13,
            So("It decides on you. It's a very affectionate pig, and it's a long afternoon.", order=-1)),
        Way("Cut it in half", So("“Done,” they say, both at once. It turns out that they'd wanted ham all along, and nobody had liked to begin.", grain=1)),
        Way("Keep the pig", So("They leave arm in arm, united at last. You've got a pig.", love=-1, gold=.5)),
    )),
    Petition("well_side", "The Wrong Side of the Well", "two headmen, standing exactly four feet apart",
             "The stream moved in the night, by about the width of a cow. The well used to be in one village. Now it's in the other one, and they're charging.", (
        Way("Move the stream back", So("Forty people with shovels, from both sides. By the evening they've stopped throwing the mud at each other, and started throwing it in general.", love=1, order=1), "Survival", 13,
            So("The stream has thought about it, and goes through the headman's kitchen.", love=-1), costs=1),
        Way("The well belongs to whoever is thirsty", So("They write it on a board. They can't agree on the spelling, so there are two boards.", love=1, order=-1)),
        Way("The well belongs to you, and so do the pennies", So("It's remarkable how quickly they agree with each other about you.", love=-2, order=1, gold=2)),
    )),
    Petition("pond", "The Tax Collector Is in the Pond", "the tax collector, dripping",
             "He's been in it since ten. He'd like it written down that it was the third time, and that the ducks have begun to expect it.", (
        Way("Go round with him yourself", So("You knock at every door. They pay. One old man pays twice, to have seen it.", order=2, gold=1), "Intimidation", 13,
            So("The pond's colder than it looks.", order=-1, love=1)),
        Way("Ask them what's wrong with him", So("It's his whistle. He whistles while he counts. You take away the whistle.", love=1, order=1), "Insight", 12,
            So("Nobody'll say. They look at the pond.", order=-1)),
        Way("Drain the pond", So("You've made an enemy of everybody under twelve. At the bottom there are two tax collectors' hats, and a third, older.", love=-2, order=2), costs=.5),
    )),
    Petition("troll", "A Troll With Papers", "Grumbold, a bridge troll, in spectacles",
             "He's got a contract. It was signed by whoever had the chair before whoever had the chair before you. One goat a month, and the right to say “Who goes there?” It's perfectly legal.", (
        Way("Honour it", So("He shakes your hand, with two fingers, so as not to break it. Nobody robs anybody on that road again. He's always asking who goes there.", order=2, grain=-1)),
        Way("Read it more carefully than he has", So("Page nine: “or a reasonable supply of riddles.” He's delighted. Goats were only ever something to do.", order=2), "Investigation", 15,
            So("Page nine: “or the holder's own left boot.” You hadn't noticed page nine. He had.", order=1, gold=-.5)),
        Way("Tear it up", So("He takes his spectacles off, folds them, and puts them in a case. “Well,” he says.", fight="giants", love=1)),
    ), work="bridge"),
    Petition("saint", "A Saint, Possibly", "a boy who has run all the way",
             "There's a hermit in the old lime kiln who takes warts off by being rude to them. There are two hundred people outside. The Abbess has written to say that he isn't one of hers.", (
        Way("Put up tents, and sell soup", So("By the end of the month there's a street. It's called Wart Street. They're very proud of it.", folk=6, gold=2, order=-1), costs=.5),
        Way("Ask him whether he's a saint", So("“No,” he says, “I'm just annoyed.” You have it carved over the kiln. Twice as many come.", love=2, folk=4), "Religion", 13,
            So("“Who wants to know?” he says, and there goes the freckle that you were fond of.", love=1)),
        Way("Send him over the border to the Abbess", So("She sends back a very short letter, and a jar of honey, without a label.", love=-2, order=1, gift="jar of the Abbess's honey")),
    )),
    Petition("hayloft", "Twelve Men in the Hayloft", "a farmer, whispering",
             "They walked out of somebody else's war in the rain, and into his hay. The youngest is fifteen, and has asked whether they can stay until it stops. The war, he means.", (
        Way("They were never here. Nor's the hay", So("In spring there are twelve new hands at the plough. One of them's very good with bees.", love=2, folk=2, then="asked_for")),
        Way("Give them bread, and a night, and a road", So("They're gone by morning. They've mended the roof, as well as they could, in the dark.", love=1, grain=-1)),
        Way("Give them back to whoever they ran from", So("The officer counts them, and signs for them, like flour. The farmer doesn't take his hat off to you again.", love=-3, order=2, gold=1)),
    )),
    Petition("asked_for", "The Officer Has a List", "an officer with a list, and forty men who'd rather be in bed",
             "There are twelve names on it. He reads them out very slowly in the market, and nobody looks at anybody. One of the names is that of the man who's holding his horse.", (
        Way("Lie to his face", So("“What a shame,” you say. He looks at you, and at the man with the horse. “Yes,” he says, after a while, and folds up the list. “It is, isn't it.”", love=3), "Deception", 15,
            So("He counts the ploughmen, twice. He's good at counting. He takes eleven, and doesn't say which one he's missed.", love=-1, folk=-2)),
        Way("Buy them out", So("Twelve names, so much a name. He gives you a receipt, and the boy of fifteen puts it in a frame.", love=2), costs=3),
        Way("Close the gate", So("“I see,” he says. Behind him forty men get down from their horses, without much hurry.", love=2, fight="raiders")),
    ), only_then=True),
    Petition("sedge", "Nobody Has Died in Nether Sedge", "the gravedigger of Nether Sedge",
             "Not for four years. He isn't complaining. He only points out that he's paid by the grave.", (
        Way("Go and see why", So("There's an old woman who plays cards with somebody, every Thursday, on her doorstep. She's very good. You sit in for a hand, and have the sense to lose.", love=2, folk=3), "Perception", 14,
            So("You ask about a bit. Everybody's very well, thank you. On the Thursday somebody tall lifts his hat to you in the lane.", love=1)),
        Way("Pay him to dig something else", So("He digs a cellar, a duck pond, and the foundations of a good deal of happiness.", love=1, grain=1), costs=1),
        Way("Leave it exactly as it is", So("“Right you are,” says the gravedigger, and goes fishing.", order=1)),
    )),
    Petition("forge", "The Schoolmistress and the Smith", "the schoolmistress and the smith, not looking at each other",
             "He needs the boys at the forge by eight. She needs them at their desks by eight. It's been pointed out to both of them that they're married.", (
        Way("School in the mornings, and the forge after", So("They learn to weigh iron in the morning, and to spell it in the afternoon. By winter there's a horseshoe over every door, with the owner's name on it, spelled right.", love=1, folk=2)),
        Way("Ask the boys", So("They want to be pirates. So that's settled: reading, for the maps, and iron, for the hooks.", love=2), "Persuasion", 13,
            So("They all want to be you. It's an awkward supper in that house.", order=-1)),
        Way("Let them fight it out", So("She wins. She'd have won anyway. The whole street comes to watch, and somebody sells nuts.", order=-1, gold=.5)),
    ), work="school"),
    Petition("heir", "The True Lord of All This", "a young man in somebody else's boots",
             "He says that his grandmother was put out of this very house in a snowstorm, with the baby under her shawl. He's got the shawl. He cries very well.", (
        Way("Look at the seal on his letter", So("It's a good seal. It's a very good seal: it's from a cheese. He asks whether he might at least stay to lunch.", order=2), "Investigation", 14,
            So("It looks real to you. It looks real to everybody you show it to, and there's talk.", order=-2, then="heir_again")),
        Way("Ask after his grandmother", So("He forgets the shawl. She's well. She's in Market Street. She's very angry with him, and comes to fetch him by the ear.", love=1, order=1), "Insight", 14,
            So("He tells you about her until two in the morning, and by the end you're both in tears.", gold=-.5)),
        Way("Give him a job", So("It turns out that what he's best at is talking to people who've come about their taxes.", gold=1, love=1)),
    )),
    Petition("heir_again", "The True Lord, With Friends", "a young man in better boots",
             "He's back. It seems that a neighbour of yours has always believed in him. There are some twenty men behind him who've been paid to believe in him as well.", (
        Way("Offer him the chair, and the accounts", So("He reads the accounts. He reads the letter from the eel farmers. He gets as far as the drains. “I may have been mistaken,” he says.", order=2, love=1), "Persuasion", 15,
            So("He sits down in it. It takes you a fortnight, and a lawyer, to get him up again.", order=-2, gold=-2)),
        Way("Pay his friends more than your neighbour does", So("They believe in you now. It's wonderful what a fresh mind can do.", order=1), costs=3),
        Way("Turn him out, and them with him", So("“I'd hoped that you'd say that,” says the largest of them.", order=2, fight="raiders")),
    ), only_then=True),
    Petition("barrel", "A Barrel on the Doorstep", "nobody. It was just there, this morning",
             "It's very good brandy. There's a note: SAME TIME NEXT MONTH, IF IT'S ALL THE SAME TO YOU. Down at the landing everybody's very well dressed this year.", (
        Way("It's all the same to you", So("It comes on the first of the month, as regular as rent.", gold=2, order=-2, love=1)),
        Way("Find out whose it is", So("It's the miller's, the ferryman's, the priest's, and, you learn with some interest, your steward's. They pay a duty on it now. They're almost relieved.", gold=2, order=1), "Investigation", 14,
            So("You sit in a bush all night. In the morning there's a barrel in front of the bush.", order=-1)),
        Way("Pour it out in the square", So("Grown men cry. Somebody brings a sponge.", love=-2, order=2)),
    )),
    Petition("book", "The Book of Complaints", "your steward, with a book in both arms",
             "There are forty-one complaints in it this month. Thirty-eight of them are by the same man, and thirty of those are about the book.", (
        Way("Have him round to supper", So("He's called Edwin. Nobody's asked him round since his wife died. He complains about the soup. He comes every Thursday after that.", love=2)),
        Way("Answer all of them", So("It takes you four nights. He answers the answers. But the other three were about the same rotten stile, and it gets mended.", order=1, love=1), "History", 12,
            So("By the third night you've complained about the book yourself.", order=-1)),
        Way("Put him in charge of the book", So("There are no complaints next month. He won't have them. They aren't written properly.", order=1)),
    )),
    Petition("wedding", "A Wedding Nobody Will Come To", "a girl from one end, and a boy from the other",
             "Her village hasn't spoken to his since the business with the bell. They'd like to get married on the border. They'd like somebody to come.", (
        Way("Marry them yourself, and invite everybody", So("They come, to see who else will. By midnight there are forty people on the bridge, singing two different songs at once, and neither side will stop first.", love=3), "Performance", 13,
            So("They come, and stand on the two sides of the road. It's the quietest dance that you've ever seen. But they came.", love=1), costs=1),
        Way("Ask about the business with the bell", So("There were two bells. They'd been swapped by mistake, a hundred years ago, on the same cart. You've never heard such a silence, or such a noise afterwards.", love=3, order=1), "History", 15,
            So("Everybody tells you about it, at the same time. It's a bad moment to be standing in the middle.", order=-1)),
        Way("Tell them to run", So("They send you a card each year, from a little further off.", love=1, folk=-1)),
    )),
    Petition("stick", "The Giant Wants His Stick Back", "a giant, sitting down so as not to loom",
             "He put it down for a moment, over a river, when his grandson was born. That was a while ago. He sees that you've been walking on it. He doesn't want to be any trouble.", (
        Way("Give it back, and build another", So("He picks it up, and it fits his hand like a cup. He puts four stones in the river, in passing. They're exactly where you'd have put them.", love=1, order=1), costs=2),
        Way("Ask about the grandson", So("He's got pictures. They're carved on a cliff. It takes the whole day. In the evening he says that he'd only lose it again, and that you'd better keep it.", love=2), "Insight", 13,
            So("The grandson isn't speaking to him. Oh dear. It rains for a week, and it isn't rain.", grain=-1)),
        Way("It's a bridge now", So("“Is it?” says the giant sadly, and lifts one end to see. There's a cart on the other.", fight="giants")),
    ), work="bridge"),
    Petition("play", "A Play About You", "a company of players, already in their costumes",
             "It's called The Lord of Little. The one who plays you has a cushion up his front, and a very good likeness of your walk.", (
        Way("Sit in the front row", So("You laugh first, and you laugh longest. By the third act they've let him win the sword fight.", love=2), "Performance", 12,
            So("You're a good sport. You're a very bad actor, and everybody can see that you mind.", love=1, order=-1)),
        Way("Ask to play yourself", So("You forget the words, and say what you think instead. People talk about it for years.", love=3, order=-1), "Persuasion", 15,
            So("You get the part of the cushion.", love=1)),
        Way("Close it", So("By Sunday there are six versions, none of them as kind.", love=-3, order=1)),
    )),
    Petition("silver", "Silver Under the Chapel", "a miner, trying not to smile",
             "It's as thick as your arm, and it goes straight in under the altar. He can have it out by winter. The chapel'd be a little lower by then, of course. By about a chapel.", (
        Way("Dig", So("It's good silver. There's a service in the field, every week, in all weathers, and they make a point of singing so that you can hear it.", gold=6, love=-3)),
        Way("Prop it up, and dig slowly", So("It takes twice as long and pays half as much, and the saint in the window only tilts. They say that he looks more interested.", gold=3), "Investigation", 15,
            So("There's a noise like a sigh. Nobody was in it. That's the best that can be said.", gold=1, love=-3)),
        Way("Leave it where it is", So("“God's silver,” says the miner, and shakes his head. But he tells everybody, and they tell everybody.", love=2)),
    )),
    Petition("eels", "Paid in Eels", "the tax collector, at arm's length",
             "They say that they've no coin. They say that an eel's as good as a penny. There are four thousand of them in the hall, and they're getting about.", (
        Way("Sell them in the city", So("It turns out that there's a duke who can't sleep without them.", gold=2), "Persuasion", 13,
            So("It turns out that it's a long way to the city, and that it's a warm week.", gold=-1)),
        Way("Smoke them, for the winter", So("The whole land smells of it until spring. Nobody goes hungry, and nobody's asked to dance.", grain=2)),
        Way("Coin is coin", So("They find some. It was under the eels.", gold=1, love=-1, order=1)),
    )),
    Petition("gallows", "They've Already Built the Gallows", "a crowd, and a man in the middle of it",
             "There was a fire, and somebody died in it. He'd quarrelled with them. That's all that they've got, and they've brought a rope.", (
        Way("Go and look at the ashes", So("It began in the chimney, and on the inside. You make them all put their hands in and feel the soot. Nobody looks at him on the way home. They take the gallows down that night, and use it for a shed.", love=1, order=2), "Investigation", 14,
            So("You can't tell. You say so, and stand there, until it's dark and they've gone home. In the morning he's gone as well.", order=-2)),
        Way("Stand next to him", So("You don't say anything. After a while somebody's wife goes home, and then they all remember something they'd left on the stove.", order=1, love=1), "Intimidation", 15,
            So("It was close. They've seen that it can be done, now: to shout at you.", order=-3)),
        Way("Let them", So("It's very quick. The next spring somebody sweeps that chimney, and finds the jackdaw's nest, and comes to tell you.", order=1, love=-4)),
    )),
    Petition("barge", "A Barge With a Yellow Flag", "the ferryman, from the far side of the door",
             "There are nineteen people on it, and six of them can't stand. Two towns have sent them on. They've got as far as you.", (
        Way("Take them in, and keep them apart", So("You lose three of them, and nobody else. The sixteen stay. They plant something by your gate that never stops flowering.", love=3, folk=3), "Medicine", 14,
            So("You lose nine, and two of your own. But nobody says that you should have done anything else. You ask them.", folk=-3, love=1), costs=1),
        Way("Leave them food and blankets on the landing", So("In the morning there's only the barge. It's been swept.", grain=-1)),
        Way("Push them off", So("It goes round the bend with the flag up. For a long time nobody fishes there.", love=-3)),
    )),
    Petition("cows", "The Neighbour's Cows", "a hundred and forty cows",
             "They're in your barley. They've been there before. So has the letter that says how sorry he is. He's had it printed.", (
        Way("Milk them, and send them home", So("He writes to ask what's wrong with his cows. You write back that you're so sorry. You've had it printed.", grain=2), "Animal Handling", 12,
            So("You've been kicked by eleven cows, all of the same opinion.", grain=-1)),
        Way("Send a bill", So("He pays it! He pays it late, and short, and in buttons. But he pays it.", gold=1)),
        Way("Keep the cows", So("They're yours now. Everybody has butter. He's stopped writing, and that isn't a good sign.", grain=3, order=-1, then="neighbour")),
    )),
    Petition("neighbour", "He Is Only Passing Through", "a herald with a very good voice",
             "Your neighbour's taking three hundred men for a walk. They'll be going through the middle of you. He wouldn't dream of stopping. He asks what you've got in the way of beds.", (
        Way("Meet him at the border, with lunch", So("It's a very good lunch. It goes on until it's too dark to invade anybody. He says that you must come to him next time.", love=1, order=1), "Persuasion", 15,
            So("He eats the lunch. Then he goes through the middle of you.", grain=-3, folk=-2), costs=1),
        Way("Turn all the signposts round", So("He's seen, over the next few days, in several places, always from the same hill. He goes home by way of somebody else.", love=2), "Deception", 14,
            So("He asks a child the way. Children are so honest.", grain=-2, order=-1)),
        Way("Stand in the road", So("“Well,” says your neighbour, and looks at his three hundred, and then at you. “My champion, then. It's cheaper.”", love=2, order=1, fight="raiders")),
    ), only_then=True),
    Petition("ford", "Riders at the Ford", "a boy on a lathered horse",
             "There are thirty of them, and they've burned a barn to show that they can. They'd like a word with whoever's in charge, and a year's taxes.", (
        Way("Go down and have the word", So("It's short.", order=3, love=1, fight="raiders")),
        Way("Fill their boots while they sleep", So("In the morning they've got thirty left boots, full of eels, and no horses. They walk home, in the direction of the laughter.", order=2, love=2), "Stealth", 15,
            So("Somebody treads on an eel.", grain=-2, love=-1)),
        Way("Pay", So("They're polite about it. They say that they'll be back. They say it as you'd say it about a good inn.", order=-2), costs=4),
    )),
    Petition("barn", "The Empty Barn", "nobody says anything. They've just brought you to look at it",
             "There's the floor, and a broom, and a cat that hasn't got anything to do. Spring's a good way off.", (
        Way("Buy grain, wherever there is any", So("It comes in on forty carts, in the snow. Nobody cheers. They take their hats off, and hold the horses.", grain=4, love=2), costs=4),
        Way("Share out what there is, yourself included", So("You eat what they eat. By the end of it you know what a turnip can do, and so do they, and they know that you know.", grain=2, love=2, folk=-2), "Persuasion", 13,
            So("There are two sets of scales. Somebody's always got two sets of scales.", grain=1, order=-2, folk=-4)),
        Way("Everybody for himself", So("In spring there are fewer chimneys smoking. You can count them from the window, so you don't.", folk=-12, love=-2, grain=1)),
    ), low="grain"),
    Petition("nobody_pays", "Nobody Pays", "your steward, turning an empty box upside down",
             "It began with one of them. Nothing happened to him. It's the nothing that did it.", (
        Way("Go from door to door until it's done", So("It takes eleven days. You eat in every house. On the twelfth they come to you, one after another, a bit red in the face.", order=4, love=1), "Persuasion", 14,
            So("They're very friendly. You come home with a hat full of apologies, and a hen.", order=2)),
        Way("Hire some large men with sad faces", So("They don't do anything. They stand about, sadly. It's extremely expensive, and it works like a charm.", order=4, love=-1), costs=2),
        Way("Let a year's taxes go, and begin again", So("The bells ring, by themselves, as far as anybody will admit. The next year they pay in the first week.", order=3, love=2, gold=-3)),
    ), low="order"),
    Petition("pitchforks", "Pitchforks", "everybody",
             "They've got torches, although it's noon. At the front there's an old woman with a list. It's a good list. You'd have signed it yourself, a year ago.", (
        Way("Ask her to read it out, and sit down on the step", So("It takes an hour. You write it all down. At the end she folds her paper up and says, “Well. You might have asked before.”", love=4), "Insight", 13,
            So("You sigh, at the wrong moment. Somebody throws a cabbage. It's an honest sort of cabbage.", love=2, order=-2)),
        Way("Give them the keys of the barn", So("They look at the keys. They hadn't thought past the gate. They take exactly what's fair, and bring the keys back.", love=4, grain=-3)),
        Way("Shut the door", So("It holds until about four.", love=1, order=-4, gold=-3, folk=-5)),
    ), low="love"),
    Petition("ghost", "The Ghost Votes", "the mayor of a very small place",
             "They elect a beadle every year. Old Humphrey's voted in every election since 1180. He died in 1179. The vote was tied this time, except for Humphrey.", (
        Way("It counts", So("The dead are for lower taxes, it turns out, and drier ground.", love=2)),
        Way("Ask him to stand down", So("“I thought you'd never ask,” says something by the stove. “My feet are killing me.” It's the last time that anybody hears from him. They keep the chair free.", love=1, order=1), "Religion", 13,
            So("The ballot box rises, slowly, and goes round the room twice. They count again. It's unanimous.", order=-1)),
        Way("Make him the beadle", So("Nobody's ever been as thorough about the night watch.", order=3, love=-1)),
    )),
    Petition("goblins", "Goblins Who Want to Pay Rent", "nine goblins in their best clothes. The clothes are yours, you think",
             "They've heard that if you pay rent nobody can chase you out of the wood. They've brought it. It's forty-one buttons, a live frog, and a silver spoon with your initials on.", (
        Way("Write out a lease", So("They frame it. They can't read it. They read it aloud every night. Nothing's ever stolen in that wood again. Things are stolen everywhere else.", love=-1, order=1, folk=2, gold=.5)),
        Way("A lease, and a few house rules", So("No setting fire to things. No setting fire to *people*. They argue about it for an hour, and give you that one in the end. They turn out to be very good at drains.", order=2, folk=3), "Persuasion", 15,
            So("There's been a misunderstanding about the word “house”.", order=-2)),
        Way("Take back the spoon, and chase them out", So("The smallest one leaves you the frog.", order=1, love=1, fight="goblins")),
    )),
    Petition("receipt", "It Wants a Receipt", "a shepherd with one eyebrow",
             "The dragon's only had nine sheep since spring. It's very correct. It'd like a receipt for each. It says that one hears such stories.", (
        Way("Write them out, in triplicate", So("It keeps them in a box. Somebody else's knights come by, in summer, and it shows them the box.", order=2, grain=-1)),
        Way("Propose a yearly sum", So("Nine sheep at Michaelmas, and it burns off the gorse for you on the day. There's a stamp. It did the stamp itself.", grain=1, order=2), "Persuasion", 16,
            So("It looks at you for a long time. “*Haggling*,” it says, and there goes the other eyebrow.", grain=-2, love=-1)),
        Way("Send it a bill instead", So("It's shocked. Then it pays: in gold, and a good deal more than nine sheep's worth. It asks for a receipt.", gold=4, love=1), "Intimidation", 18,
            So("It eats the bill. It eats the messenger's hat. It's thoughtful of it to stop there.", grain=-2, order=-1)),
    )),
    Petition("clock", "A Clock", "a clockmaker with something large under a sheet",
             "Nobody here has ever been late for anything. There's never been anything to be late by. He could change all that.", (
        Way("Put it up", So("By the end of the week everybody's in a hurry, and nobody knows where to.", order=2, gold=1, love=-1), costs=1),
        Way("Put it up, and stop it", So("It's always a quarter to four. They're delighted. There's always time for one more.", love=2), costs=1),
        Way("Ask him for something that only tells the season", So("He's never been asked. It's got a hand for the swallows, and one for the first frost. People come from the city to look at it, and go home quieter.", love=2, grain=1), "Persuasion", 14,
            So("He's offended. He leaves a small one behind, somewhere in the house. You never find it. It strikes.", love=-1)),
    )),
    Petition("fire", "Fire at the Mill", "the sky, which is the wrong colour",
             "It's the mill, and the wind's from there. There's one well, one pump, and eighty people who've all got a different idea.", (
        Way("Make a line, and be in it", So("It goes from the well to the wheel, hand to hand, until four in the morning. You lose the roof. Nobody can lift an arm for two days, and everybody's in a very good temper.", love=3), "Athletics", 13,
            So("You lose the roof, and the wheel, and the flour. You don't lose anybody, and you nearly did.", grain=-3, love=1)),
        Way("Pull down the three houses next to it", So("It stops there. The three families stand and look at it stopping.", love=-1, order=1)),
        Way("Somebody fetch a wizard", So("It rains, in one place, very hard, for nine minutes. There are frogs in it. Nobody says anything about the frogs.", love=1, grain=-1), "Arcana", 14,
            So("It rains everywhere, for a week, except there.", grain=-3)),
    ), work="mill"),
    Petition("door", "The Well-Digger Found a Door", "a well-digger, rather pale",
             "It's forty feet down. It's got a handle. Somebody's knocked on it: not him, and not from this side.", (
        Way("Knock back", So("There's a pause. Then a slip of paper comes out under the door. SORRY, it says. WRONG WELL. It's wrapped round something, for the trouble.", gift="small gold ring, very old", love=1), "Perception", 13,
            So("There's a pause. Then, all at once, there's a great deal of knocking.", order=-1)),
        Way("Open it", So("It opens inwards, and it's dark, and then it isn't.", fight="bones", gold=5)),
        Way("Fill it in, and dig somewhere else", So("The new one's sweet and deep. Now and then, on a still night, if you lean over the old one, somebody's humming.", order=1), costs=.5),
    )),
    Petition("twins", "Born Under the Wrong Star", "a midwife with a very straight back",
             "Twins. There's a star over the house, and it's red, and some fool has found a verse about it. There are people at the end of the lane. They've only come to look, they say. Some of them have sticks.", (
        Way("Name them yourself, in front of everybody", So("You call them Hope and Margaret. It's hard to be frightened of a Margaret.", love=2, order=1), "Performance", 13,
            So("You call them Doom and Margaret. It was a slip of the tongue. It was a long day.", love=1, order=-1)),
        Way("Find the rest of the verse", So("There's a second page. “…and great joy thereof, and a good year for plums.” It's a good year for plums.", love=1, grain=1, order=1), "History", 14,
            So("There's a second page, and it's worse.", order=-1)),
        Way("Send them away to be safe", So("They grow up by the sea. Nobody here ever quite looks at that house.", love=-2)),
    )),
    Petition("poacher", "Your Deer, Her Children", "a gamekeeper, and a woman he's holding by the sleeve",
             "It was your deer. There are six children. She isn't sorry, and she says so. She'd like to know what you'd have done with it, and how many of it you've got.", (
        Way("Make her the gamekeeper's assistant", So("There's nobody in the county who knows the wood better. By winter there are more deer in it, and she's the gamekeeper.", order=1, love=2)),
        Way("A fine, and then pay it for her", So("The law's been kept, and so has she. The gamekeeper thinks about it for a week, and takes his hat off to you.", love=1, order=1), costs=.5),
        Way("The law's the law", So("She does her thirty days. The village feeds the children, and doesn't feed you: there's a silence, when you come in, that you could hang a coat on.", order=2, love=-3)),
    )),
    Petition("census", "Everybody, in Columns", "a scholar with ink up to the elbow",
             "She'd like to count everybody. Nobody ever has. There may be more of them than you think, or fewer, and they may be anybody.", (
        Way("Let her", So("It takes a month. There are eleven more than anybody thought, in a house that nobody'd noticed. They'd thought that they were in the next county. They're so pleased.", gold=2, folk=4, love=-1), costs=.5),
        Way("Let her, if she tells them stories while she counts", So("She's asked to come back and count them again.", gold=2, folk=4, love=1), "Persuasion", 14,
            So("She tells them about the last place that was counted. It's history. It doesn't end well.", love=-2, gold=1)),
        Way("Some things are better not known", So("“That,” says the scholar, writing it down, “is one of you.”", love=1)),
    )),
    Petition("bees", "The Bees Have Left", "a beekeeper with an empty hat",
             "All of them, this morning, in a line. He says that it's because nobody told them that old Nan had died. You have to tell the bees. He thought that his brother had.", (
        Way("Go after them, and tell them", So("They're in a hollow oak, in the rain. You take your hat off, and tell them about Nan: the whole of it, with the business about the vicar. By evening they're home.", grain=2, love=2), "Animal Handling", 13,
            So("You tell them. They've heard it differently.", grain=-1, love=1)),
        Way("Send for other bees", So("They come from the south. They're very hard-working, and nobody understands a word they say.", grain=1), costs=1),
        Way("They're bees", So("There are no plums that year, and no apples. Nobody says anything. They just look at you, over the jam that there isn't.", grain=-3)),
    ), season="spring"),
    Petition("flood", "The River Has Come In", "water, to begin with",
             "It's in the kitchen, it's in the church, and it's in the tax collector, as far as the third button. There's a cow on a roof. It got up there by itself, and it's very calm about it.", (
        Way("Boats, and everybody who can row", So("You get them all. You get the cow. The cow goes last, like a captain.", love=3, grain=-1), "Athletics", 14,
            So("You get them all but two. Their names are on the bridge, and every year somebody does them again in white.", love=1, grain=-2, folk=-1)),
        Way("Open the sluices, and drown your own barley", So("It goes down in an hour, where your own fields were. People stand and look at it, and then at you.", love=3, grain=-3)),
        Way("Wait. Water goes", So("It does. It takes rather a lot with it.", grain=-3, folk=-3, love=-2)),
    ), season="spring"),
    Petition("drought", "It Hasn't Rained Since the Feast", "a farmer, with a handful of something that used to be a field",
             "He lets it run out through his fingers on to your desk. He doesn't say anything else. He's walked nine miles.", (
        Way("Carry water, all of you, at night", So("There's a moon. There are four hundred people with buckets, and nobody talks much. You save about half, and it's the right half.", grain=2, love=2), "Survival", 13,
            So("You water a great many stones.", grain=-1, love=1)),
        Way("Ask a druid nicely", So("She listens to the ground for a time. “It says that it's sorry,” she says. “It had a lot on its mind.” It rains on the Tuesday.", grain=3), costs=2),
        Way("Pray for rain, and take an umbrella", So("You're the only one who brought one. That's what people remember: that you brought an umbrella. It rains. It rains on everybody but you.", love=2, grain=2), "Religion", 15,
            So("It's a very fine evening.", love=1, grain=-2)),
    ), season="summer"),
    Petition("harvest_hands", "More Barley Than Hands", "a reeve who hasn't slept",
             "It's standing as high as a horse, and there's weather behind the hills. Three days, he says, and then it's soup.", (
        Way("Everybody, you too", So("You find out what a sickle is for. On the third evening the last cart goes in, and the first drop falls on the horse's nose. Nobody'll ever let you forget how you tied a sheaf.", grain=4, love=2), "Athletics", 12,
            So("You cut it, in a manner of speaking. Most of it. And the end of your boot.", grain=2, love=2)),
        Way("Hire every pair of hands on the road", So("They come from nine counties, and sing in six languages. A few of them stay.", grain=4, folk=2), costs=2),
        Way("Let the neighbours help, for a third", So("They bring their own carts. They bring rather a lot of their own carts.", grain=2, order=-1)),
    ), season="autumn"),
    Petition("frost", "The Long Frost", "a child, sent because it's harder to say no to a child",
             "The woodpiles are down to the last row. Your own wood's just over there. It was your grandfather's, or somebody's grandfather's. It's very beautiful. It'd burn very well.", (
        Way("Cut it", So("It lasts until the thaw. In spring there's a hillside of stumps, with primroses, and a great many people who are alive.", love=3, order=-1)),
        Way("Everybody into the hall, and one fire", So("Two hundred people and a horse. By the end of it you know everybody's songs, and everybody's feet. There are four weddings in April, and a christening in the autumn.", love=4, folk=2, order=-1), "Persuasion", 12,
            So("There's a fight about a blanket. It goes on for five weeks.", love=1, order=-2)),
        Way("Wood is wood, and it's yours", So("Some of them go, while they still can, with what'll go on a sledge. They wave. You'd rather that they hadn't.", folk=-8, love=-2)),
    ), season="winter"),
    Petition("wolves", "Something Is Scratching at the Byre", "three farmers, with one lantern between them",
             "It's been a hard winter for the wolves as well. They're down off the hill. They've stopped running when you shout.", (
        Way("Go out to them", So("It's very bright, with the snow, and very quiet.", order=2, love=2, fight="wolves")),
        Way("Bring the herds in, and leave a dead horse on the hill", So("They take the horse. You see them go, in a line, along the top, and the last one stops, and looks down for a while.", grain=-1, love=1), "Animal Handling", 13,
            So("They take the horse. Then they come down and take the other ones.", grain=-2)),
        Way("Fires, all night, every night", So("It costs you a wood and a good deal of sleep. In the third week they're gone.", order=1), costs=1),
    ), season="winter"),
    Petition("actor", "The Abbess Comes to Tea", "the Abbess of Cold Ash, and eleven nuns",
             "She's ninety. She's buried six holders of this land, and she says so, over the cake. She'd like the tithe barn back. She'd also like another slice.", (
        Way("Give her the barn", So("“Good,” says the Abbess. “Now I can leave it to you.” She does, too, and everything that's in it.", grain=2, love=1), "Insight", 14,
            So("“Good,” says the Abbess. That's all she says.", grain=-2, love=1)),
        Way("Play her at cards for it", So("She cheats. You let her see that you've seen. She laughs until a nun has to hold the cup. She sends you her best ram.", love=2, grain=1), "Sleight of Hand", 15,
            So("You lose the barn, the ram that you'd hoped for, and, somehow, your hat.", grain=-1, gold=-1)),
        Way("Another slice, and no barn", So("“I see,” she says, and puts down her fork. The bells at Cold Ash are a little louder after that, and a little earlier.", order=-1, love=-1)),
    )),
    Petition("statue_hat", "A Hat on the Statue", "a guard, at attention",
             "Somebody puts a hat on it every night. It's a different hat. He's taken down thirty. He'd like to know whether he should arrest anybody, or whether he could have the blue one.", (
        Way("Let him have the blue one", So("The next night it's got a scarf, too. By winter it's the best-dressed man in the county.", love=2)),
        Way("Sit up, and see who it is", So("It's everybody. There's a list. They take turns. You're down for the fourteenth.", love=3), "Stealth", 12,
            So("You fall asleep at the foot of it. In the morning you've got a hat on.", love=2)),
        Way("Hats are treason", So("There are no more hats. There's a very small moustache, done in chalk, and nobody can tell you who did it, and everybody would like to.", love=-2, order=1)),
    ), work="statue"),
    Petition("reader", "The Eleventh Book", "two people, each holding half a book",
             "It's the good one. They've both been waiting since March. It tore at the place where she finds out about the twin.", (
        Way("Read it aloud, to everybody, a chapter a night", So("By the third night there's nowhere left to sit. By the last one nobody's talking about anything else. Somebody's asked whether there are any more like it.", love=3, order=1), "Performance", 12,
            So("You do the voices. You needn't have done the voices. But they come.", love=2)),
        Way("Have it copied", So("Forty copies, in four different hands. In one of them it ends well.", love=2), costs=1.5),
        Way("Tell them how it ends", So("It's very quiet. It's the quiet before something.", love=-3)),
    ), work="library"),
    Petition("well_wish", "Somebody Has Been Wishing", "the well-keeper, with a bucket of pennies",
             "They throw them in. He fishes them out. He reads the wishes, too: people will write them down. He's brought you one, because it's about you.", (
        Way("Read it", So("It says: I WISH SOMEBODY WOULD ASK HOW WE ARE. So you go round and ask. It takes a week, and it's the best week's work you've done here.", love=3)),
        Way("Put it back, unread", So("“Ah,” says the well-keeper, and looks at you for a while, and nods.", love=1, order=1)),
        Way("Put the pennies towards the roof", So("It's a good roof. Nobody's wish comes true for a year, and they all know why.", gold=1, love=-2)),
    ), work="well"),
)  # fmt: skip
PETITION = {one.key: one for one in PETITIONS}
