"""The other worlds: what's there, what the law is, and what anybody can bring home. The laws are the ones that the
Dungeon Master's Guide suggests for each plane, or near enough that they'd know each other in the street."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class End:
    """What comes of it. A mark is a coin of that world: a favour, a feather, a good opinion."""

    said: str
    marks: int = 0
    strand: int = 0  # -1 is a strand of the thread home, gone
    hurt: int = 0  # d10s for a hero of the first levels, and more later
    gold: float = 0  # in hundredths of the purse
    fight: str = ""
    gift: str = ""  # something small for the pack


@dataclass(frozen=True)
class Turn:
    label: str
    good: End
    skill: str = ""
    dc: int = 14
    bad: End | None = None


@dataclass(frozen=True)
class Scene:
    key: str
    title: str
    told: str
    ways: tuple[Turn, ...]


@dataclass(frozen=True)
class Gift:
    marks: int
    label: str
    kind: str  # "charm", "magic", "blessing", "pearl", "wish", "shop"
    said: str


@dataclass(frozen=True)
class World:
    key: str
    name: str
    level: int
    door: str  # where it opens, in any town
    look: str
    law: str
    law_said: str
    scenes: tuple[Scene, ...]
    heart: str
    gifts: tuple[Gift, ...]
    home: str
    lost: str  # when the thread breaks
    sky: str  # for the drawing


def _a(said: str, **more: object) -> End:
    return End(said, marks=1, **more)  # type: ignore[arg-type]


def _no(said: str, **more: object) -> End:
    return End(said, strand=-1, **more)  # type: ignore[arg-type]


WORLDS = (
    World("bright", "the Bright Wood", 5,
          "There's a door in the hedge behind the Fat Goose. It wasn't there on Tuesday. It's got a brass fox for a knocker, and the fox is watching you.",
          "It's always just after rain here, and just before something. The colours are a bit too loud. Somebody has been singing, and stops, so as to hear what you'll say.",
          "hours", "An hour here isn't an hour at home. It may be a minute, or a month. You only find out at the door.", (
        Scene("name", "May I Have Your Name?", "A lady with moths for eyebrows holds out a small silver box. “May I have your name?” she says. She's got the lid open.", (
            Turn("“You may hear it. You can't have it.”", _a("She shuts the box, with a click. “Oh, *well* brought up,” she says, and kisses you on the forehead, and it stays cold until evening."), "Insight", 14,
                 _no("You've said it before you think. It goes into the box. For the rest of the day everybody calls you “you there”, and you turn round.")),
            Turn("Give her somebody else's", _a("You give her Duke Osbert's. She's delighted. Somewhere a duke stops in the middle of a sentence."), "Deception", 15,
                 _no("“That's not *yours*,” she says, and all the moths take off at once.")),
            Turn("Ask whether she'd swap", End("She gives you hers. It's nine syllables long and has a bell in it. You mustn't ever say it, she says, except once.", gift="name with a bell in it, in a silver box")),
        )),
        Scene("dance", "The Dance", "There's a ring of them on the grass, going round. They open it, just there, just wide enough for you.", (
            Turn("Dance, and keep counting", _a("You count all the way through, out loud, and get out on a hundred. They clap. They're a little annoyed."), "Performance", 14,
                 _no("It was only the one dance. Your shoes are worn through. There are leaves on the ground that weren't there.")),
            Turn("Stand outside, and play for them", _a("They go round you, now. When you stop, they stay as they were, one foot up, until you say that they may put it down."), "Performance", 13,
                 _no("You've played it too fast. One of them falls over. They all look at you, smiling, and the smiling goes on a long time.")),
            Turn("Cut in with something from home", _a("It's the one about the goat. It's got a great deal of stamping in it. By the third verse nobody's glowing any more, and everybody's very red in the face."), "Athletics", 15,
                 _no("It's the one about the goat. They hadn't known that there *were* songs about goats. Somebody's crying.")),
        )),
        Scene("fox", "The Trial of a Hen", "Foxes, in wigs. There's a hen in the dock. She's charged with being delicious. They're short of somebody for the defence.", (
            Turn("Defend her", _a("You call the egg as a witness. It's a sensation. She's acquitted on every count but one, and for that one she gets a medal."), "Persuasion", 15,
                 _no("“Would the learned friend like the leg,” says the judge, “or the breast?”")),
            Turn("Object to the wigs", _a("Under the wigs they're rather small foxes. They hadn't thought that anybody would mention it. The case falls through."), "Intimidation", 14,
                 _no("You're found guilty of contempt. Somebody makes you wear a wig. It won't come off until Thursday.")),
            Turn("Run off with the hen", _a("You've never seen a hen so surprised. She lays something for you, at the edge of the wood. It's gold. It's only gilt, but it's a nice thought.", gift="gilt egg"), "Athletics", 14,
                 _no("They're foxes. It's what they *do*.", hurt=1)),
        )),
        Scene("river", "A River That Goes Uphill", "It goes past you, up over the hill, in no hurry. There's a boat on it, and a toad in the boat. “Hop in,” says the toad. “Or do you people not?”", (
            Turn("Get in, and don't row", _a("It knows where it's going. So does the toad. All you had to do was not to help."), "Survival", 13,
                 _no("You helped.")),
            Turn("Pay the toad in gossip", _a("You tell it about the miller's wife. It laughs till it has to be held. It takes you twice as far."), "Deception", 13,
                 _no("It's heard that one. It's *in* that one. It takes you halfway.")),
            Turn("Walk along the bed", _a("It's dry underneath, and rather well furnished. Somebody has left a lamp on."), "Athletics", 15,
                 _no("It comes down.", hurt=1)),
        )),
        Scene("table", "A Table for One Too Many", "It's laid under the oak, with everything that you've ever wanted to eat. There's a place with your name on it. There's a fly on the butter, and it's shaking its head.", (
            Turn("Say grace until it's cold", _a("You thank everybody, by name, and the cow. By the time you've done, it's leaves and acorns, and they're looking at their shoes."), "Religion", 14,
                 _no("You only had a *crumb*. It was the best thing that you'll ever taste, and now you know that.")),
            Turn("Eat your own sandwich", _a("You unwrap it. Cheese. There's a terrible silence, and then somebody very beautiful asks whether she could possibly have a bite."), "Insight", 13,
                 _no("It's turned into a better sandwich. It was too late by the time you noticed.")),
            Turn("Set a place for the fly", _a("“At *last*,” says the fly, and takes off its coat, and it's a prince, and he's been on that butter for eleven years."), "Nature", 15,
                 _no("It's just a fly. It's very moved.")),
        )),
        Scene("hunt", "Somebody Else's Hunt", "Horns. Here they come, all silver, on things that aren't horses. They've lost the stag. They look at you in a considering way.", (
            Turn("“It went that way”", _a("It was a good way: there's a bog in it. You hear them for quite some time."), "Deception", 14,
                 _no("They go that way. They come back from that way. They've got a dog who doesn't like you.", hurt=1)),
            Turn("Be a stag at them", _a("You lower your head and *bell*. It's the finest thing that they've ever seen. They take off their hats, and ride on, looking thoughtful."), "Animal Handling", 15,
                 _no("It's too good. They're very impressed. They blow the horns.", hurt=2)),
            Turn("Stand, and draw", End("“Oh, *good*,” says the one in front.", fight="fey", marks=1)),
        )),
    ), "At the middle of it there's a pool, with a queen sitting on the edge, trailing her hand. She's the colour of June. “You've been such fun,” she says. “What would you like? Don't say nothing. I knew somebody who said nothing, and he got it.”", (
        Gift(1, "A charm, please", "charm", "She breathes on your hand, and closes it."),
        Gift(3, "Something useful", "magic", "She feels about in the pool, up to the shoulder. “This was somebody's,” she says. “He isn't using it.”"),
        Gift(5, "Whatever you'd choose for me", "blessing", "“*Oh*,” says the queen, and looks at you for the first time. She says a word. It goes in like warm milk."),
    ), "The fox on the door shuts one eye as you go by.",
       "There's no wood. There's a field, and a cow, and a dreadful smell of cabbage. Somewhere, quite close, somebody's laughing behind a hand.", "meadow"),
    World("grey", "the Grey", 7,
          "There's a door in the churchyard wall, painted the same grey as the wall. Nobody remembers it. Nobody can say when they began not to.",
          "It's the town that you've just left. It's only that nobody's washed it, or lit it, or come home to it. In the window of your own room there's somebody who looks up.",
          "weight", "It weighs on you. After everything that happens here there's a Wisdom save, and whoever fails it finds the next thing harder.", (
        Scene("lamplighter", "The Lamplighter", "He's going along the street with a long pole, and putting them out. “Evening,” he says. He's been doing it for some time. He's nearly done.", (
            Turn("Go along behind him, and light them", _a("He hears it, after a while. He doesn't turn round. But he walks slower, and at the last one he stands there with the pole up, and lets it be."), "Sleight of Hand", 14,
                 _no("They don't catch. There's nothing in there to catch.")),
            Turn("Ask him who told him to", _a("He opens his mouth. He stands there with it open. Then he sits down on the kerb, and puts the pole across his knees."), "Insight", 15,
                 _no("“You did,” he says.")),
            Turn("Carry the pole for him a bit", _a("It's very heavy. “Ah,” he says, and stretches his back. It's the first time that anybody has."), "Athletics", 13,
                 _no("It's heavier than that.")),
        )),
        Scene("post", "Letters Nobody Sent", "The post office is open. It's full to the ceiling. They're all the letters that somebody wrote, and then thought better of. There's one with your name on.", (
            Turn("Read it", _a("It's from somebody you'd stopped expecting anything from. It isn't long. You read it standing up, and then you read it again. You put it inside your shirt.", gift="letter that somebody nearly sent you"), "Insight", 13,
                 _no("You know the handwriting. You get as far as your name.")),
            Turn("Take one and post it", _a("You don't look whose it is. Somewhere at home, a week from now, somebody'll hear the flap go."), "History", 14,
                 _no("It's addressed to this town. There's only the one postman, and it's you.")),
            Turn("Write one", _a("You know very well to whom. It takes the whole of a candle. The clerk stamps it, and, for a moment, the stamp's red."), "Performance", 14,
                 _no("You write *Dear*. You look at it.")),
        )),
        Scene("bell", "The Bell That Counts", "It strikes: one for each person who's ever said goodbye to you. You find that you're counting along. You find that you know which one's which.", (
            Turn("Name them as it goes", _a("You say each one aloud. It's odd: by the end it's nearly a tune."), "History", 14,
                 _no("You miss one. You know who it'll have been.")),
            Turn("Climb up and hold the clapper", _a("It swings with you on it. It's like holding an old dog. In the quiet you hear a bird, and everybody in the street looks up."), "Athletics", 15,
                 _no("It gets you on the ear.", hurt=2)),
            Turn("Count the ones who said hello", _a("It's the same number. You hadn't thought of that. You shout it up at the tower, and the bell misses a stroke."), "Persuasion", 15,
                 _no("It's fewer. It's only fewer because you've stopped counting.")),
        )),
        Scene("child", "A Child With No Shadow", "She's sitting on the step. She isn't crying, she's just finished. “It went in there,” she says, and points at a cellar.", (
            Turn("Go down and fetch it", _a("It's behind the coal. It's only frightened. You carry it up in your coat, and it weighs about as much as a cat."), "Stealth", 15,
                 _no("It isn't her shadow that's behind the coal.", hurt=2)),
            Turn("Lend her yours for a bit", _a("She puts it on, and it's miles too long, and she laughs: a real one. You get it back a little creased."), "Persuasion", 14,
                 _no("She runs off with it round the corner. You wait for quite some time.")),
            Turn("Tell her a story until it comes back to listen", _a("It comes up at the bit with the bear. Then a good many others do. You finish to a full house."), "Performance", 14,
                 _no("It's the wrong story. It's got a cellar in it.")),
        )),
        Scene("mirror", "Somebody in Your Room", "He's got your face. He's sitting on your bed in your other shirt. “I only wondered,” he says, “what you did instead.”", (
            Turn("Tell him", _a("You leave nothing out. He nods at some of it, and winces at some. “Yes,” he says at the end. “I'd rather have had that.” He hands you your other shirt."), "Insight", 15,
                 _no("You tell him. You hear how it sounds.")),
            Turn("Ask him what *he* did", _a("He stayed at home. He's got two children, and a bad knee, and he makes chairs. You sit in one. It's a very good chair."), "Persuasion", 13,
                 _no("“I'm still here,” he says.")),
            Turn("Ask for your shirt back", End("“No,” he says, and gets up.", fight="bones", marks=1)),
        )),
        Scene("ferry", "The Ferry Home", "There's a boat, and people in it, sitting very upright, with their hats on their knees. There's one seat left. They all look as though they'd budge up.", (
            Turn("Stay on the landing, and wave", _a("One of them waves back. Then another. It's only a hand at a time, but there are a lot of them, and it goes on until they're out of sight."), "Religion", 13,
                 _no("You've got one foot in it. You don't remember lifting it.")),
            Turn("Row them over, and come back alone", _a("Nobody says a word, there or back. But it's lighter, coming home, and not only the boat."), "Athletics", 15,
                 _no("You row them over. It's a long way, and it's harder to leave than you'd thought.")),
            Turn("Ask whether anybody'd like to get out", _a("There's a stir. An old woman gets up, and puts on her hat. “Do you know,” she says, “I believe I've left something on the stove.”"), "Persuasion", 16,
                 _no("They look at you kindly. They pat the seat.")),
        )),
    ), "Under the town hall there's a cellar, and in the cellar there's a candle, and round the candle there are some people warming their hands. They've been keeping it in. “You've brought a bit of wind,” says one of them. “That's good. It's been burning very straight.” They let you take a light from it.", (
        Gift(1, "A light, to go", "charm", "They cup their hands round it while you get it going."),
        Gift(3, "What somebody left behind here", "magic", "“He said that he'd be back for it,” they say. “He said it very nicely.”"),
        Gift(5, "A seat by the candle, for a while", "blessing", "You stay until your hands are warm all the way through. You find that they stay that way."),
    ), "Colour comes back all at once: a red cart, somebody's blue door. You stand in the road and look at a cabbage.",
       "You're sitting on the churchyard wall. It's raining. You don't know how long you've been sitting there, and your tea's gone cold, and you weren't drinking any tea.", "street"),
    World("works", "the Works", 9,
          "There's a hatch in the floor of the clockmaker's. MIND THE TEETH, it says. He's never noticed it, he says, at exactly four o'clock, for the ninth day running.",
          "Wheels. One the size of a county turns another the size of a coin. Everything fits, everything ticks, and a small brass person with a clipboard is looking at your boots.",
          "tens", "There's no luck here. Every d20 is a 10. What you can do you can do, and what you can't you can't, and it's all written down.", (
        Scene("queue", "Window Four", "There's a queue. At the end of it there's a window. Over the window it says: FORM 9, FOR PERMISSION TO QUEUE.", (
            Turn("Fill in Form 9", _a("You fill it in so well that they use it as the example. It's hung up. People point at it."), "Investigation", 14,
                 _no("You've used the wrong black.")),
            Turn("Go round behind the window", _a("There's nobody there. There's a hand, on a spring, with a stamp. You give it your arm."), "Stealth", 14,
                 _no("There's a queue behind the window, too.")),
            Turn("Explain to the queue that it's a circle", _a("It is. They look at each other. They look at Window Four. It's four hundred years since anybody laughed in here, and it puts out a small wheel."), "Persuasion", 15,
                 _no("“Yes,” they say. “We know. It's a very *good* one.”")),
        )),
        Scene("tooth", "A Missing Tooth", "Tick, tick, tick, and then nothing, and then tick. It's a big wheel, and it's lost a tooth, and nobody's got the right form to notice.", (
            Turn("Cut a new one", _a("It's oak. Everything else here is brass. It goes *tock*. They all stop, and listen to it, and write it down twice."), "Sleight of Hand", 15,
                 _no("It's a beautiful tooth. It's a sixteenth too wide, and that goes all the way up.")),
            Turn("Stand in for it", _a("Every ninety seconds you're a tooth. It isn't a bad life. At the end of the shift there's a small pension."), "Athletics", 15,
                 _no("You missed one.", hurt=2)),
            Turn("Take out the tooth opposite", _a("Now it limps evenly. There's a hush, and then a whole floor of them begins to clap, in time."), "Arcana", 15,
                 _no("It limps evenly, in the other direction.")),
        )),
        Scene("inspector", "An Inspector of You", "He's got a ruler. You're four inches out. He doesn't say in which direction. “It can be *corrected*,” he says, and looks for his other ruler.", (
            Turn("Ask to see *his* certificate", _a("It ran out in the spring. He goes the colour of tin. You lend him a pencil."), "Insight", 14,
                 _no("It's in order. It's in alphabetical order.")),
            Turn("Hold still, and be exactly right", _a("You breathe out. You think of nothing. “Well I never,” says the inspector, and ticks you."), "Acrobatics", 15,
                 _no("You've sneezed. It'll be in the file for good.")),
            Turn("Measure him back", End("He's a quarter of an inch short. He can't be. He *can't* be. Something behind him begins to unfold, with a good deal of steam.", fight="clockwork", marks=1)),
        )),
        Scene("bird", "The Thing That Doesn't Fit", "There's a bird in the machinery. It isn't brass. It's made a nest in the escapement, out of forms. All the clocks on this floor are late, and nobody has told anybody.", (
            Turn("Move the nest without waking her", _a("You put it in the twelve. Once a day, now, all the clocks wait for a moment before they strike, and nobody can say why, and everybody rather likes it."), "Animal Handling", 15,
                 _no("She wakes. She tells everybody.")),
            Turn("Change the clocks instead", _a("You move every one of them by as much as she's made them late. So they aren't. “Oh, that's *neat*,” says a small brass person, and hides it in her hat."), "Investigation", 16,
                 _no("You've moved them the wrong way. It's yesterday on the third floor.")),
            Turn("Fill in a form for the bird", _a("Occupation: bird. Purpose: bird. It's approved. She's given a small desk."), "History", 14,
                 _no("Under *Next of kin* you have to put something.")),
        )),
        Scene("lift", "Going Up", "There's a lift. There are no buttons. There's a speaking tube, and it says: STATE THE SUM OF YOUR PARTS.", (
            Turn("Work it out", _a("You do it in your head, with the buckles. It's correct to the ounce. The lift plays four notes of something."), "Arcana", 14,
                 _no("YOU HAVE FORGOTTEN THE HAT, says the tube. It was a hat that you lost years ago.")),
            Turn("“More than that”", _a("There's a very long pause. GO ON, says the tube. You talk all the way to the top."), "Performance", 15,
                 _no("SHOW YOUR WORKING, says the tube.")),
            Turn("Climb the cable", _a("At every floor there's somebody at a desk who doesn't look up. On the ninth, one of them does."), "Athletics", 14,
                 _no("It's going down.", hurt=2)),
        )),
        Scene("lunch", "Nine Minutes for Lunch", "A whistle goes. They all sit down where they are, and open identical tins. There's nothing in the tins. They look into them for nine minutes.", (
            Turn("Share yours out", _a("There are forty of them, and one sausage. You cut it very evenly. “What is it *for*?” one of them asks, with its mouth full."), "Medicine", 14,
                 _no("You've cut it unevenly. There's an inquiry.")),
            Turn("Teach them a song", _a("They've got it by the second time. They've got it in forty parts by the third. The whistle goes, and, for a second, nobody moves."), "Performance", 15,
                 _no("They've written it down. They've filed it under *Noise, Sausage*.")),
            Turn("Look at what's stamped on the tins", _a("It's a date. It's the same one on all of them, and it's tomorrow's. You're careful who you tell."), "Perception", 14,
                 _no("It's a date. It's today's.")),
        )),
    ), "At the middle of everything there's a small room with a small wheel, and somebody's turning it by hand. He's been meaning to get that seen to. “I can let you have one thing out of stores,” he says. “I'll need you to sign for it.”", (
        Gift(1, "Something small, and in order", "charm", "He counts it out on to your palm, and has you count it back."),
        Gift(3, "Something from the third shelf", "magic", "It comes in a box, in a box, with the instructions. They're excellent instructions."),
        Gift(5, "May I turn it for a bit?", "blessing", "He looks at you. He gets up. His knees crack, both at once. You turn it. Everything, everywhere, goes on, and for as long as it lasts that's you."),
    ), "The clockmaker hasn't moved. It's exactly four o'clock.",
       "You come out of the hatch feet first, and stamped. RETURN TO SENDER, it says. It's very neatly done.", "gears"),
    World("hall", "the Loud Hall", 9,
          "There's a door at the back of the boxing tent, and there's a great noise behind it, and every so often somebody comes flying out of it, and gets up, and goes back in.",
          "A hall with a mountain in it. Ten thousand people are eating, singing, or hitting each other with benches, and all of them are having the best night of their lives. They've had it every night.",
          "again", "Nobody stays down here. Whatever goes wrong, you wake at dawn without a scratch, and can try the same thing again. It costs a day.", (
        Scene("boast", "The Boast", "Somebody bangs on a shield. It goes quiet, more or less. “NEW ONES!” roars somebody. “WHAT HAVE YOU EVER DONE?” They really do want to know.", (
            Turn("Tell it bigger than it was", _a("It's got a second dragon in it by the end. Everybody knows that there wasn't one. They love the second dragon."), "Deception", 15,
                 End("You've left the end off. They throw bread, kindly.")),
            Turn("Tell it smaller than it was", _a("“It wasn't much,” you say. There's a long, long breath, and then you can't hear anything for about a minute."), "Performance", 15,
                 End("It wasn't much, you say. “Oh,” they say.")),
            Turn("Boast about your friends", _a("They get *them* up on the table. They go as red as beets. You've never seen anybody so happy and so cross."), "Persuasion", 14,
                 End("You get one of their names wrong. They do mention it.")),
        )),
        Scene("bench", "The Bench", "It isn't anybody's fault. Somebody swung it, and there you were. There's a silence round you about the size of a bench. They're waiting to see.", (
            Turn("Pick it up, and look for a bigger one", _a("There's one with eleven people on it. They hold on to their cups and cheer all the way round."), "Athletics", 16,
                 End("It's the bigger one that gets you. What a lovely dawn.")),
            Turn("Duck, and let it go on to the next man", _a("And he ducks. And so on. It goes round the whole hall, and takes off the hat of the one who swung it."), "Acrobatics", 15,
                 End("You duck. So does the bench.")),
            Turn("Sit down on it, and ask for a drink", _a("It's the best thing that's happened since the business with the whale."), "Insight", 14,
                 End("You sit down. It hadn't stopped yet.")),
        )),
        Scene("goat", "The Goat", "There's one goat. It gets eaten every night, and every morning it's back, and it's had *enough*. It's on the high table. Nobody can get near it.", (
            Turn("Talk to it, as one guest to another", _a("It'd like a day off. Nobody'd ever asked. You see to it. They eat turnips, singing, and the goat sits at the head of the table in a hat."), "Animal Handling", 15,
                 End("It's been waiting four hundred years for somebody to come near enough.")),
            Turn("Wrestle it", _a("They still sing about it. In the song it takes three days. In the song the goat's got better lines than you have."), "Athletics", 16,
                 End("There's a noise like a cork.")),
            Turn("Carve it out of a turnip, and serve that", _a("It's an extremely good likeness. The goat looks at it from all sides, and lets it pass."), "Sleight of Hand", 15,
                 End("They've noticed. The goat's noticed.")),
        )),
        Scene("spear", "The Throw", "There's a line, a spear, and the moon. Nobody's hit it yet. There's a fellow who's been running up for two hundred years.", (
            Turn("Throw", _a("You'll never know how. There's a small, clear *tink*. There's a mark on it, if you know where to look, on the left."), "Athletics", 17,
                 End("It comes down. It comes down on you. “Nearly!” they shout, at dawn.")),
            Turn("Wait for the moon to come down to drink", _a("It's in the horse trough. You lean over, and touch it with the point. There's an argument, and it lasts the night, and you win it."), "Perception", 15,
                 End("You fall in.")),
            Turn("Move the line", _a("Nobody had thought of the *line*."), "Stealth", 15,
                 End("Somebody was standing on it. He's very large.")),
        )),
        Scene("quiet_man", "The One in the Corner", "He's got his hands over his ears. He died in bed, he says. There was a mix-up. He was a librarian.", (
            Turn("Find him a quiet place", _a("There's a loft, over the stables. You find him a lamp, and, somewhere, in all that, a book. In the morning there are six more of them up there, all reading, all enormous."), "Investigation", 15,
                 End("There isn't a quiet place. You look all night. You find out a great deal about the others.")),
            Turn("Get him to tell them one", _a("He says it's very dry. It's about a lost index. By the second chapter you could hear an axe drop, and then somebody does drop one, and is *hushed*."), "Persuasion", 15,
                 End("He clears his throat. Nobody hears it. He goes back to his corner.")),
            Turn("Sit with him", _a("You don't say anything. That's what he tells everybody about, afterwards: somebody didn't say anything."), "Insight", 13,
                 End("You're sitting on his glasses.")),
        )),
        Scene("roof", "The Roof Comes Off", "It does that about midnight. There's a hand, and then there's a face, as big as a barn. “HAVE YOU GOT A MINUTE?” it says.", (
            Turn("Everybody at once", _a("It's forty against one, and then it's four hundred. Nobody's ever been so happy, and least of all the giant."), "Athletics", 15,
                 End("It takes the minute. You have a very good view of it.")),
            Turn("Ask what it wants", _a("Its wife has asked whether they could keep it down after one. It's rather embarrassed. They do try. It lasts until quarter past."), "Persuasion", 15,
                 End("“A MINUTE,” it says, hurt, and puts the roof back on, with you on top.")),
            Turn("Climb the arm", _a("You get as far as the ear. You say one word in it. You've never told anybody what it was."), "Acrobatics", 16,
                 End("It's got sleeves.")),
        )),
    ), "At dawn, when they're all asleep in heaps, there's an old woman going round with a broom. She's only got the one eye, and it doesn't miss much. “You'll be off, then,” she says. “They don't, as a rule. Help me with this bench.”", (
        Gift(1, "One for the road", "charm", "It's a horn, and it's got something in it. It's gone to your knees before you've put it down."),
        Gift(3, "Something off the wall", "magic", "“He's got another,” she says. “He's got *nine*.”"),
        Gift(5, "Only the bench. Where do you want it?", "blessing", "She looks at you with the eye. “Hah,” she says. She spits on her thumb, and does something to your forehead, as you would with a child who's off to school."),
    ), "You come flying out of the door, and get up. The boxing tent's very quiet. Your ears ring for a week.",
       "You come flying out of the door, and get up, and it isn't there.", "hall"),
    World("courts", "the Nine Courts", 11,
          "There's a very small door, down three steps, between the bank and the bank. It has a brass plate, and the plate has your name on it. They've spelled it right. They've spelled all of it right, the middle one too.",
          "Carpets. It's warm. It's really very warm. There are a great many desks, with a great many people at them who look up with exactly the right amount of a smile.",
          "clauses", "Anything here can be had by signing for it, whatever the dice would say. You get the bill at the door.", (
        Scene("waiting", "The Waiting Room", "There's a fern, and a picture of a harbour. There are nine chairs. In eight of them there are people who've been here rather a long time. There's a magazine. It's about you.", (
            Turn("Read it", _a("It's very well researched. There's a page that they'd rather you hadn't seen. You fold it up small."), "Investigation", 16,
                 _no("You've got to the part about next year.")),
            Turn("Tell the other eight that the door isn't locked", _a("It never was. They go out one by one, and each of them holds it for the next. Somebody behind the glass has begun to ring a bell."), "Persuasion", 16,
                 _no("They know. They're *early*, they say.")),
            Turn("Water the fern", _a("“Thank you,” says the fern. “You want the *left*-hand corridor. Don't say who told you.”"), "Nature", 15,
                 _no("It's plastic. It's a very old soul, in plastic.")),
        )),
        Scene("lawyer", "Somebody to Represent You", "“You'll want somebody,” says the gentleman with the nice hands. “Everybody does, in the end. I don't charge. I've never charged.”", (
            Turn("Represent yourself", _a("It's raised as an objection. It's noted. Then it's noted, by somebody rather higher up, that there's nothing against it."), "Persuasion", 17,
                 _no("You've a fool for a client, they say, and they say it in Latin.")),
            Turn("Ask whom he represented last", _a("He tells you. It slips out. He puts a hand over his mouth, much too late, and it's such a nice hand."), "Insight", 16,
                 _no("“You,” he says.")),
            Turn("Hire him, and have him sue himself", _a("He's never had such an afternoon. When you leave he's calling himself as a witness."), "Deception", 17,
                 _no("He wins. He loses, too, and both of him send you a bill.", gold=-5)),
        )),
        Scene("lift_down", "Going Down", "The lift's got a boy in it, in a little round hat. “Which floor?” he says. They're all the same number. One of them has had its polish worn off.", (
            Turn("Press that one", _a("“That's the one that they press when they've *thought* about it,” says the boy, and looks at you, and takes off his little round hat."), "Perception", 16,
                 _no("It's worn because everybody presses it.")),
            Turn("Ask the boy how long his shift is", _a("He signed when he was ten. It was for a bicycle. You find his paper in the rack, and it's dated wrong. You hold the door for him."), "History", 17,
                 _no("“It's nearly over,” he says. He's been told to say that.")),
            Turn("Take the stairs", _a("There are a lot of them, and each one's got somebody's good intentions carved on it. They're in very good repair."), "Athletics", 15,
                 _no("They go down. They only go down.", hurt=2)),
        )),
        Scene("auction", "An Auction", "“Lot nine,” says the auctioneer. “One conscience, hardly used.” It's in a jar. It's looking at you.", (
            Turn("Bid a button", _a("Nobody's ever bid a *button*. There's nothing in the rules about what a button's worth. It's knocked down to you while they're looking it up.", gift="conscience in a jar, hardly used"), "Deception", 17,
                 _no("“Sold,” says the auctioneer, and comes to collect the other buttons.", gold=-3)),
            Turn("Point out the crack in the jar", _a("There isn't one. By the time they've passed it round, there is. It's out of the window like a bird."), "Sleight of Hand", 16,
                 _no("“So there is,” says the auctioneer. “You break it, you buy it.”", gold=-5)),
            Turn("Ask for the next lot to be read out first", _a("It's the auctioneer. It's in the small print. He reads it to the end, because he has to, and then he puts down his hammer."), "Investigation", 17,
                 _no("It's you.")),
        )),
        Scene("garden", "The Garden", "It's behind the ninth door. There's a lawn. There's somebody very old in a wicker chair, with a rug on his knees. He used to be a star, he says. Would you mind moving? You're in the sun.", (
            Turn("Move", _a("“Nobody does,” he says. “They all stay, and tell me that I've been treated badly.” He shuts his eyes. After a time he says, “Third drawer. Left side.”"), "Insight", 15,
                 _no("You move. You're in it from there, too.")),
            Turn("Ask him what it was like", _a("He tells you. You can't ever tell anybody. It isn't that you aren't allowed to. You cry, a bit, in the lift."), "Religion", 16,
                 _no("“Bright,” he says, and pulls up his rug.")),
            Turn("“Get up. You'll be late”", End("He looks at you, and then he gets up. It goes on for a good deal longer than you'd expected.", fight="fiends", marks=2)),
        )),
        Scene("smile", "Nothing to Sign", "“No, no,” says the young woman. “There's nothing to sign. You've been so patient. We'd just like you to have this.” It's wrapped. It's got a bow on it. Behind her, eight people have stopped writing.", (
            Turn("Look for the string", _a("It's in the bow. The bow *is* the string. You undo it very slowly, and it says, in the tiniest stitches, *by undoing this*. You do it up again."), "Perception", 17,
                 _no("You've undone it.", gold=-5)),
            Turn("Give her something first", _a("You give her an apple. She's got it in her hand before she's thought. All eight of them get up at once. Nobody's ever been owed anything, here, by *them*."), "Sleight of Hand", 16,
                 _no("“How kind,” she says, and adds it to the bill.")),
            Turn("“You shouldn't have”", _a("It's a phrase. They look it up. It turns out that it's binding."), "Persuasion", 17,
                 _no("“You're so right,” she says.")),
        )),
    ), "The last desk's the smallest, and there's an ordinary man at it, in shirt sleeves. He's got a sandwich. “You got this far,” he says. “I'll be honest with you. It's the only thing that nobody here expects. What is it you're after?”", (
        Gift(1, "The use of a pen", "charm", "It writes in red, whatever you put into it."),
        Gift(3, "Something that was never collected", "magic", "He unlocks the third drawer, on the left. “Sign here,” he says. “No. I'm joking. I'm *joking*.”"),
        Gift(5, "Nothing. I wanted to see whether I could", "blessing", "He puts down his sandwich. He gets up, and shakes your hand, and his own's quite cold. You can't be bought now. It's a thing that they can smell."),
    ), "The plate on the door is blank. Somebody has already begun to polish it.",
       "You're shown out by a side door. They've kept your name. You'll get it back in the post, in four to six weeks, with something missing.", "desks"),
    World("unmade", "the Unmade", 11,
          "There's a door standing in the middle of the market square, by itself, in no wall. You can walk round it. It's only on one side. It's a different side each time.",
          "There's no ground until you look for it. Then there is, but it's made of fish. You think, very firmly, of grass. There are fish on it.",
          "whim", "Nothing's settled until you've done it. How hard a thing is, is rolled after you've tried. Far over or far under, and something extra comes of it.", (
        Scene("ground", "Somewhere to Stand", "You're falling. You've been doing it for a while. It isn't unpleasant. It's only that there's a good deal of *down* left.", (
            Turn("Think of a floor", _a("Oak. You do the knots as well. There's one that looks like your aunt. It holds."), "Arcana", 14,
                 _no("You thought of a *flaw*.")),
            Turn("Decide that it's sideways", _a("You land on a wall, and then it's a street, and there's somebody selling buns on it."), "Acrobatics", 14,
                 _no("You decide that it's sideways. So does the fish.", hurt=2)),
            Turn("Fall on purpose", _a("You do it so well that it's embarrassed, and puts something underneath you."), "Performance", 14,
                 _no("It's flattered. It goes on.")),
        )),
        Scene("argument", "Two Frogs and a Principle", "One says that there's such a thing as Tuesday. The other one says prove it. They've been at it since before there were any. Both turn to you.", (
            Turn("Prove it", _a("You take out your shopping list. MON: EGGS. WED: FLOUR. They look at the gap in between for a long time, and one of them takes off its hat."), "Investigation", 14,
                 _no("You've proved that there isn't. Oh, *dear*. It's only the one, and they'll hardly miss it.")),
            Turn("Agree with both of them", _a("They turn on each other with fresh joy. One of them gives you a lily pad for your trouble. It's very good for crossing things."), "Persuasion", 14,
                 _no("They've never been so insulted. They've *agreed* about that.")),
            Turn("Make it Wednesday", _a("“*Oh*,” say both frogs, and go to work."), "Arcana", 15,
                 _no("It's a wet one.")),
        )),
        Scene("house", "A House That Hasn't Decided", "It's a cottage. It's a lighthouse. It's a cottage with a great deal on its mind. There's a light on in it, and somebody's humming in all the keys.", (
            Turn("Tell it what it is", _a("“You're a cottage,” you say, and you put your hand on the door. You feel it let go. It's got roses by the time that you turn round."), "Persuasion", 14,
                 _no("It's a *what*? It's got teeth, now. It's trying to be.")),
            Turn("Go in, and see", _a("There's a room for each thing that it might have been, and in the smallest there's a kettle on."), "Perception", 14,
                 _no("It makes up its mind while you're on the stairs.", hurt=2)),
            Turn("Hum along", _a("You find the note that they've all got in common. The whole place sits down, like a dog."), "Performance", 14,
                 _no("You've hummed it into a minor key. It begins to rain, in the hall.")),
        )),
        Scene("monk", "A Man Sitting on Nothing", "He's got a small square garden round him, raked. It stops at his knees. “Mind the edge,” he says. “I'm thinking of it.”", (
            Turn("Sit down, and think of the next bit", _a("You do a path. He does a wall. By the evening there's a gate, and neither of you can say who did the gate."), "Religion", 14,
                 _no("You think of a weed.")),
            Turn("Ask what happens when he sleeps", _a("“I don't know,” he says. “I've never seen it.” You take a turn. He's out before you've said so. He's been up since the beginning."), "Insight", 14,
                 _no("He hadn't thought of that.")),
            Turn("Rake", _a("It's very soothing. You do it in circles. When you look up there are some hills."), "Sleight of Hand", 14,
                 _no("You've raked out a thought that he was keeping.")),
        )),
        Scene("storm", "Weather", "It's coming this way. It's made of doors. Some of them are open.", (
            Turn("Pick one, and go through it", _a("It's a broom cupboard. You sit in it until it's gone over. There's a very good broom."), "Survival", 14,
                 _no("It's your own front door. You very nearly went in.")),
            Turn("Shut them as they come", _a("It's the biggest slam that there's ever been. There's a hush, and some hinges, coming down like snow."), "Athletics", 15,
                 _no("You've missed one. Something was waiting behind it.", fight="fey")),
            Turn("Knock", _a("They all stop. Nobody's ever *knocked*."), "Performance", 15,
                 _no("They're all answered at once.")),
        )),
        Scene("you", "You, but Less So", "It's you, done by somebody who's only heard of you. It's got the boots right. It waves with the wrong hand. It's so pleased to see you.", (
            Turn("Show it how you stand", _a("You do it together. It's got your walk by lunchtime. You notice, by watching it, what you do with your shoulders."), "Performance", 14,
                 _no("You stand as it does, for a bit, to be polite. It takes you the rest of the day to get out of it.")),
            Turn("Give it a name of its own", _a("It says it over. It goes off, saying it, and gets taller, and turns into somebody you'd like to have known."), "Insight", 14,
                 _no("It wants yours.")),
            Turn("Swap hats", _a("It's a much better hat.", gift="hat that nobody has made yet"), "Persuasion", 13,
                 _no("It's a much worse hat. It won't swap back.")),
        )),
    ), "Right in the middle there's a stone. It's just a stone. It's been a stone the whole time. You can't tell anybody what that's like, who hasn't been there. Somebody has written on it in chalk: HELP YOURSELF.", (
        Gift(1, "A handful of whatever it is", "charm", "You think hard of something small and kind, and it's in your hand."),
        Gift(3, "Something I've thought of", "magic", "You shut your eyes and think of it, down to the scratches. When you open them, it's got one scratch that you hadn't thought of."),
        Gift(5, "The stone's idea of me", "blessing", "You put your hand on it, and for a moment *you're* just what you are, and have been the whole time. It doesn't quite wear off."),
    ), "You come out on the other side of the door. There isn't another side. People clap. They think that it's an act.",
       "It's stopped believing in you. You land in the market, in a stall of fish.", "fish"),
    World("brass", "the City of Brass", 13,
          "There's a door in the back of the baker's oven. He's been losing loaves. He puts his arm in to the shoulder and feels about, and somebody on the other side shakes his hand.",
          "Towers like trumpets, under a sky like the inside of a forge. Everybody's very rich and very polite, and some of them are on fire. A boy comes up with a tray of iced water, at a thousand gold a glass.",
          "heat", "It's hot enough to kill. After everything that happens here there's a Constitution save, DC 8 and harder each time, or a level of exhaustion, unless fire doesn't trouble you.", (
        Scene("gate", "The Gatekeeper's Tea", "He's twelve feet tall, and he's made of smoke, and there's a cup for you. It's boiling. It was boiling before the water went in. “You *will* take tea,” he says.", (
            Turn("Drink it", _a("You drink it. You ask for a second. He gets up, and bows, and you hear the bow all the way to the palace."), "Athletics", 16,
                 _no("You drink it. It's some time before you can say how good it was.", hurt=2)),
            Turn("Admire the cup", _a("You admire it for so long, and so well, that it gets cold, and so does he, a little, round the eyes. “It was my mother's,” he says."), "History", 16,
                 _no("It's from a shop. He's rather hurt.")),
            Turn("Pour him one first", _a("Nobody's poured for him since the gate went up. He doesn't know where to put his hands."), "Insight", 15,
                 _no("You've used the wrong pot. That was the last of the guests.")),
        )),
        Scene("bazaar", "A Price for Everything", "There's a stall that sells shade. There's a stall that sells yesterday. “For you,” says the merchant, “a special price.” It's got a great many noughts. He's written them very beautifully.", (
            Turn("Haggle, properly", _a("It takes four hours, and you both weep. You walk away nine times. In the end he gives it to you, and his card, and asks after your mother."), "Persuasion", 17,
                 _no("You've paid what he asked. There's a terrible hush, all down the street. He can't look at you.", gold=-4)),
            Turn("Sell *him* something", _a("You sell him the silence between two words. He's never had one. He puts it in the window."), "Deception", 17,
                 _no("He's bought it. He's bought rather more than you meant to sell.", gold=-4)),
            Turn("Only look", _a("You only look, and you look so closely that he's ashamed of the third carpet, and takes it in."), "Perception", 16,
                 _no("There's a charge for looking.", gold=-3)),
        )),
        Scene("lamp", "Somebody in a Lamp", "It's on a shelf between two other lamps. “Psst,” it says. “I've got three wishes. They're *mine*. I can't reach them from in here.”", (
            Turn("Rub it, and stand back", _a("It's a very small genie with a very large sigh. She uses the first one on a sandwich. She gives you the crust, and it's the best crust in the world."), "Arcana", 16,
                 _no("It was the other lamp.", hurt=3)),
            Turn("Buy it, as a lamp", _a("“It's only a lamp,” you say, and yawn. Nine gold. You open it round the corner, and there's a good deal of hugging."), "Deception", 17,
                 _no("You yawn too widely. He puts up the price.", gold=-5)),
            Turn("Knock it off the shelf", _a("Oh no. Oh, how clumsy of you. What a pity. Look at her *go*."), "Sleight of Hand", 16,
                 _no("You've knocked them all off the shelf.", fight="fire")),
        )),
        Scene("baths", "The Baths", "You're invited. It would be an insult not to. There are three pools: molten, white-hot, and *refreshing*.", (
            Turn("Get in, and talk about the weather", _a("You last for the whole of the weather. They've a word for that, and now it's your name here."), "Athletics", 17,
                 _no("You last until Wednesday's.", hurt=3)),
            Turn("Be the one who pours the water on the coals", _a("There's an art to it. You've a gift. An emir has to be helped out, pink, weeping with happiness."), "Survival", 16,
                 _no("It explodes. They're too well-bred to say so.", hurt=2)),
            Turn("Tell them about snow", _a("They've never heard of it. They ask you to go back to the bit where it's *quiet*. Nobody gets out until it's dark."), "Performance", 16,
                 _no("They think that it's an allegory. It goes on for hours.")),
        )),
        Scene("sultan", "The Sultan Is Bored", "He's got everything. He's got two of most of it. He's had the sun done in gold, and it's not as good. “Amuse me,” he says. There's a pit, with the ones who didn't.", (
            Turn("Play him at something, and lose well", _a("You lose by one. He's never been so nearly beaten. He hasn't felt like this since he was a spark."), "Insight", 17,
                 _no("You win. Nobody's ever *won*. You hear the pit being opened.", hurt=3)),
            Turn("Give him something that he hasn't got", _a("You look through your pockets. A conker. He holds it in both hands. It's the only brown thing that he owns."), "Nature", 16,
                 _no("He's got one. He's got one in gold.")),
            Turn("Yawn", _a("There's a gasp. Nobody's ever been bored *at* him. He sits up. He spends the evening being charming, and he's rather good at it."), "Intimidation", 18,
                 _no("So does the pit.", hurt=3)),
        )),
        Scene("phoenix", "An Egg, Any Minute Now", "It's in the middle of the road, in a ring of ash, and it's got a crack in it. Traffic's going round. Nobody'll touch it. You can't say what hatches.", (
            Turn("Stand guard until it does", _a("It takes all night. At dawn there's a small cross voice, and then something walks up your arm, and sits there, and looks at the city as though it had been expecting more."), "Survival", 16,
                 _no("It hatches. It takes your eyebrows, and the awning, and the street.", hurt=3)),
            Turn("Roll it home to its mother", _a("She's on the big tower. She looks at you with first the one eye and then the other. She gives you a feather. It's only warm, as long as you're good.", gift="feather that's always warm"), "Athletics", 17,
                 _no("It's downhill. It's downhill all the way to the harbour.")),
            Turn("Sell tickets", _a("It's quite a crowd. It's born to applause. It'll never get over it."), "Performance", 16,
                 _no("It's shy. Nobody gets their money back, and they'd like to discuss it.", gold=-3)),
        )),
    ), "And then there's the other bazaar, behind the first one, under a plain white awning. There are five things on a cloth. There's no merchant, only an old woman with a fan. “These are what there *is*,” she says. “Out there, that's only shopping.”", (
        Gift(1, "A glass of iced water", "charm", "It's the best thing in the city, and she knows it."),
        Gift(2, "What's on the cloth, at her price", "shop", "She names a sum, and doesn't say it twice. It's fair. It's the only thing in the whole city that is."),
        Gift(4, "Sit down, and fan her for a while", "magic", "You fan. She shuts her eyes. “That one,” she says after an hour, without opening them. “It'd only go to somebody with money.”"),
    ), "The baker shuts the oven. You smell, for a month, of very expensive toast.",
       "You're put out with the ashes. The baker screams. It's quite a small scream, considering.", "towers"),
    World("silver", "the Silver Sea", 17,
          "It isn't a door. You're looking up, one night, from the bridge, and you see that one of the stars has got a keyhole.",
          "There's no up. There's silver, as far as there is, and things hanging in it: a stair, half a whale, a god. He's been dead for a long time. Somebody's built a village on his knee.",
          "thought", "You go as fast as you think, and nobody's ever hungry or any older. Every check is made with Intelligence, Wisdom or Charisma, whichever's best.", (
        Scene("knee", "The Village on the Knee", "They mine him, a little. Only what he can spare. They touch their foreheads before each blow. There's been a tremor. Nobody says that it felt like a *twitch*.", (
            Turn("Listen at the knee", _a("It's very slow. It's about once in a hundred years. You tell them, and they put their picks down, one by one, and somebody begins to sing to it."), "Religion", 18,
                 _no("You hear it. You hear it stop.")),
            Turn("Ask whether they'd thought of farming", _a("They hadn't. Something'll grow in his palm, where he used to hold it: you can see the shape. In a year there's corn."), "Nature", 17,
                 _no("They look at the knee, and at you. “*On* him?” they say.")),
            Turn("Say his name", _a("You work it out from the gravestone, which is a moon. All the silver shivers. He isn't any less dead. But he's been *called* something, and his face has changed."), "History", 18,
                 _no("It was somebody else's.", hurt=3)),
        )),
        Scene("thread", "Somebody Else's Cord", "It's silver, and as thin as hair, and it goes off both ways for ever. There's a knot in it. At one of its ends somebody's asleep in bed, and dreaming that they can't get home.", (
            Turn("Undo the knot", _a("It takes you a day, or a year. A very long way off, a woman sits up, and puts her hand on the other side of the bed, and there's somebody there."), "Sleight of Hand", 18,
                 _no("You've made another.")),
            Turn("Follow it, and wake them", _a("You stand at the foot of the bed. “This way,” you say. He isn't at all surprised. He asks whether you'd mind shutting the window."), "Insight", 17,
                 _no("You've followed it the wrong way. There's nothing at that end. There's rather a lot of it.")),
            Turn("Pluck it", _a("It's a low C. Every other one picks it up. You didn't know there were so *many*. For a moment everybody who's asleep, anywhere, smiles."), "Performance", 18,
                 _no("It's very taut.", hurt=3)),
        )),
        Scene("pirates", "A Ship With No Sea", "She comes up over nothing, with every sail set, and a yellow-eyed crew who've been doing this for a thousand years and aren't a day older, or any nicer.", (
            Turn("Outthink them", _a("You think of being *there*, and you are, and so's the whole of nothing between you. They're still turning round."), "Arcana", 18,
                 _no("They've been thinking for a thousand years. They were waiting for you when you got there.", hurt=3)),
            Turn("Ask whether they miss anything", _a("The bosun says: rain. Somebody else says: getting tired. Nobody's asked in nine hundred years. They dip the flag."), "Persuasion", 18,
                 _no("“Yes,” says the captain. “*Company*.”")),
            Turn("Let them come alongside", End("It's very quiet, for a boarding.", fight="raiders", marks=2)),
        )),
        Scene("library", "Everything That Was Never Written", "It's a shelf. It goes on. They're all here: the second half of it, the last play, the one that she burned. There's a ladder, and a sign: SILENCE, as if there were anything else.", (
            Turn("Read one page", _a("You read it standing on the ladder. You could tell everybody. You put it back. The librarian, who hasn't been there until now, stamps your hand."), "History", 18,
                 _no("You read one page. You read one *more* page.")),
            Turn("Look yourself up", _a("You're in two volumes. The second's blank, and there's a pencil in it."), "Investigation", 18,
                 _no("You're in one volume. It's quite thin.")),
            Turn("Put one of yours on the shelf", _a("It's the thing that you always said you'd write. It was there already. It's got a gap next to it, in exactly the right place, and now that's gone."), "Performance", 17,
                 _no("It doesn't fit. It's very nearly finished, isn't it? They'll keep the place.")),
        )),
        Scene("child_god", "A Very Small God", "He's about nine. He's got a jar with a light in it. “It's a world,” he says. “It's only got beetles so far. They keep *asking* me things.”", (
            Turn("Help him with the answers", _a("The first's “Why?” You work on it together until supper. What you come up with isn't bad. You can hear them, in the jar, very faintly, cheering."), "Insight", 18,
                 _no("You tell him what you were told. He writes it down. He's got a frown that he hadn't got before.")),
            Turn("Tell him about the first thing that you ever looked after", _a("He listens with his mouth open. Then he goes and gets another lid, with holes in."), "Animal Handling", 17,
                 _no("He asks what happened to it.")),
            Turn("Ask whether *he's* got somebody to ask", _a("He hadn't thought of that. He looks up. So do you. There's a sort of a tap on the glass."), "Religion", 19,
                 _no("He hadn't thought of that. He holds the jar a bit tighter.")),
        )),
        Scene("door_last", "A Row of Doors", "There are eight. You know seven of them. The last is a plain one, with a mat, and there's light under it, and somebody moving about, and a smell of something in the oven.", (
            Turn("Wipe your feet, and don't go in", _a("You stand on the mat. It's the one that you grew up with. You hear your own name, in there, in passing, said the way that only one person ever did. That's enough. It has to be."), "Insight", 18,
                 _no("You've got your hand on the handle. You don't remember walking up to it.")),
            Turn("Knock, and leave something on the step", _a("You don't wait. Halfway back you hear it open, and somebody say “*Oh*.”"), "Persuasion", 17,
                 _no("You do wait.")),
            Turn("Oil the hinge", _a("It always squeaked. It's the least that you can do."), "Sleight of Hand", 17,
                 _no("It doesn't squeak any more. It was the squeak that you'd come for.")),
        )),
    ), "At the far end, if there were an end, there's somebody fishing. He's got a bucket. There are stars in it. “Sit down, if you like,” he says. “They aren't biting.” You sit. “I let most of them go,” he says. “You could have one. What'd you want it for?”", (
        Gift(1, "To see by", "charm", "“That's what most people say,” says the man, not unkindly, and finds you a small one."),
        Gift(3, "To give to somebody", "magic", "“Ah,” he says. He looks for a long time, and finds you one that's shaped like something."),
        Gift(5, "I'd sooner fish", "blessing", "He looks at you. He hasn't got a face, particularly, but he's very glad. He moves up. It's the longest evening of your life, and you remember all of it."),
    ), "You're on the bridge. It's the same night. There's one star fewer, if anybody was counting.",
       "You wake up. You're in bed. It's only that your boots are wet, and that it's silver.", "stars"),
)  # fmt: skip
WORLD = {one.key: one for one in WORLDS}
