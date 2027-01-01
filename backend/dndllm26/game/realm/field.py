"""What a war is made of: who starts it and why, what can be done in four weeks, and what happens on the day.
A battle is five moments, and the hero can only be in one place at a time."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Turn:
    """What comes of it on the field. `line` is how far the fighting moves, `heart` is how the hero's own
    people feel about it, `theirs` how the others do, `men` and `foes` are who's still standing, in hundredths."""

    said: str
    line: int = 0
    heart: int = 0
    theirs: int = 0
    men: int = 0
    foes: int = 0


@dataclass(frozen=True)
class Move:
    label: str
    good: Turn
    skills: tuple[str, ...] = ()  # whichever the hero's best at
    dc: int = 15
    bad: Turn | None = None
    fight: str = ""  # one of the ladders in stories/shape.py
    duel: bool = False  # with the one who leads them
    needs: str = (
        ""  # "drill", "scouted", "hired", "friends", "ditch", "fed", "magic", or something built
    )


@dataclass(frozen=True)
class Moment:
    key: str
    title: str
    told: str
    at: str  # left, middle, right, behind or front
    moves: tuple[Move, ...]
    when: str = ""  # "first" or "last"
    country: str = ""
    season: str = ""
    work: str = ""


@dataclass(frozen=True)
class Foe:
    name: str  # as the land has it
    short: str
    champion: str  # who takes the field when it comes to swords
    they: str  # he, she
    arms: str  # what's on the flag
    color: str
    letters: tuple[tuple[str, str], ...]  # (why, the letter)
    again: str  # the letter, when there's been a war before
    pays: str  # what becomes of them when they lose


FOES = {
    "nettlemarch": Foe(
        "Sir Guyon of the Next Hill", "Sir Guyon", "Sir Guyon", "he", "a hill, on a hill", "#8c2f1b", (
            ("a hedge", "Your hedge looks at my hill. I've borne it for a year. I shall be with you in four weeks, with everybody I've got, and I'd be obliged "
             "if the hedge were ready."),
            ("a horse", "I've had my horse painted. In the painting you're underneath it. It's a very good painting, and the painter says that he only paints what "
             "he sees. Four weeks."),
            ("a frog", "One of your frogs has been on my land since Tuesday. I call that an invasion. I shall answer it in kind, and with more people."),
        ), "I have a new horse. Four weeks, as usual.",
        "Sir Guyon walks home. The horse goes ahead of him, and doesn't wait."),
    "harrow": Foe(
        "the Abbess of Cold Ash", "the Abbess", "Sister Ursel the Large", "she", "a bell, without its clapper", "#4a3b6b", (
            ("eleven years of prayer", "I have prayed for your land every night for eleven years, and it hasn't come. I've decided to fetch it. We'll be with you in four "
             "weeks, after Vespers."),
            ("a toe", "The toe of Saint Oswin lies somewhere under your sheep. We've always had the rest of him. He'd like to be together again, and so he has told "
             "Sister Ursel, who is large."),
            ("a bell", "Your cocks crow before our bell. That's pride. We're coming in four weeks to talk to them, with pikes."),
        ), "We've forgiven you. We're coming anyway. Four weeks.",
        "The Abbess forgives everybody, by name, and it takes until dark."),
    "roe": Foe(
        "Duke Osbert the Patient", "the Duke", "Captain Hollis Grieve", "he", "a snail, rampant", "#2f5a4a", (
            ("thirty-one years of waiting", "You'll have heard me called the Patient. I have waited for thirty-one years. I write to let you know that I've stopped. Four weeks."),
            ("a survey", "My surveyor finds that your valley is the bottom half of my mountain. I'd like to put them back together. Kindly have everybody out in four "
             "weeks, and leave the beds."),
            ("a chair", "I've sat in your chair once, as a boy. Nobody has ever got up from it willingly. I'll have it in four weeks. You may keep the cushion."),
        ), "I waited a little. It didn't suit me. Four weeks.",
        "The Duke goes home, and sits down, and begins to wait again. He's out of practice."),
}  # fmt: skip


@dataclass(frozen=True)
class Measure:
    """Something to do with one of the four weeks."""

    key: str
    name: str
    does: str
    good: str
    skills: tuple[str, ...] = ()
    dc: int = 14
    bad: str = ""
    costs: float = 0  # in weeks of taxes
    often: int = 1


MEASURES = (
    Measure("call", "Call them up", "A third more people on your side. Love and grain −1",
            "They come with scythes, flails, and a soup ladle. The one with the ladle turns out to be the one to watch.", often=2),
    Measure("drill", "Drill them", "They know left from right, which is where most battles go wrong",
            "By Friday all the left feet come down at the same time. A cow lies down. Everybody's astonished, and the cow most of all.",
            ("Athletics", "History", "Intimidation"), 13,
            "They can go left now. They're very good at it. Nobody can get them to do anything else.", often=2),
    Measure("hire", "Hire soldiers", "Forty who do it for a living, or as many as your land can feed",
            "The Company of the Second Opinion. They want half in front, they bring their own cook, and they don't sing.", costs=5),
    Measure("scout", "Go and look at them", "How many they are, and what they mean to do",
            "You lie in a ditch for two days, next to one of theirs, who's looking at you. You get on very well. You know now how many they are, and where they "
            "mean to come.", ("Stealth", "Survival", "Investigation"), 14,
            "You've seen a great many tents, and a goose that saw you first."),
    Measure("friends", "Ask for help", "Somebody else's people, standing on your side",
            "They say that they'll think about it. On the third day there are sixty of them in the lane, pretending that they were passing.",
            ("Persuasion", "Performance", "Religion"), 15,
            "They wish you luck. They really do. They've closed the shutters, so as to wish you luck in peace."),
    Measure("ditch", "Dig ditches, set stakes", "They begin further off than they'd like to",
            "It rains, and the ditches fill up. A duck moves in. Nothing with a lance on it is going to come through here.", costs=1),
    Measure("feed", "Feed them well", "People fight better on a pie. Grain −1", "There's a pie for every three. Most of them would now follow you anywhere, if it isn't "
            "too soon after lunch."),
    Measure("whisper", "A word in the wrong ear", "Their people think twice",
            "By the end of the week half of them have heard that the other half hasn't been paid. By the end of the next, it's true.",
            ("Deception", "Persuasion", "Sleight of Hand"), 16,
            "Your letter has been read out to them, all together, with the voices. They thought it was very funny, and they're in high spirits.", costs=2),
)  # fmt: skip
MEASURE = {one.key: one for one in MEASURES}


MOMENTS = (
    # --- How it begins ------------------------------------------------------------------------------------
    Moment("fog", "Seven in the Morning", "There's fog. Somewhere in it are a great many people who don't want to be there, and some of them are yours. Somebody coughs, and {ours} others find that they need to cough too.", "middle", (
        Move("Say something to your people", Turn("You say about eleven words. Nobody agrees afterwards on which ones, but a man called Wat has them on his gravestone, sixty "
             "years later, and he's the one who threw the ladle.", heart=2, line=1), ("Persuasion", "Performance", "Religion"), 14,
             Turn("You've forgotten the middle. They cheer all the same, which is worse.", heart=-1)),
        Move("Go at them while they can't see", Turn("You come out of the fog a good deal nearer than either of you thought.", line=2, foes=-5), ("Stealth", "Survival"), 15,
             Turn("It's a hedge. You've attacked a hedge, and it's held.", line=-1, men=-2)),
        Move("Take the first of them yourself", Turn("There were some in front, to see how it would go. They've seen.", line=2, theirs=-1), fight="soldiers"),
    ), when="first"),
    Moment("parley", "A Man with a White Cloth", "Before it begins somebody always rides out with a white cloth on a stick, to ask whether you've thought about it. This one has a cold. He has "
           "written it all down, and can't read it.", "middle", (
        Move("Read it out for him, a little wrong", Turn("In your version they've offered to go home. There's a cheer from both sides, and it takes them an hour to sort it out.", theirs=-2),
             ("Deception", "Performance"), 15, Turn("He can read, as it turns out. He only wanted to be asked.", theirs=1)),
        Move("Give him something for the cold", Turn("Honey and onions. He goes back and tells them what sort of people you are. It doesn't help them at all.", theirs=-1, heart=1), ("Medicine", "Nature"), 12,
             Turn("He's allergic to honey.", theirs=1)),
        Move("Send him back with “No”", Turn("He seems relieved. That one he can remember.", heart=1)),
    ), when="first"),
    Moment("singing", "They're Singing", "You can hear them long before you see them. It's a good song, with a part for the basses, and your own people are beginning to hum it.", "front", (
        Move("Sing something better", Turn("It has a chorus that nobody can keep out of. By the third verse some of theirs are in it, and a beat behind.", heart=2, theirs=-1), ("Performance",), 14,
             Turn("You've started too high.", heart=-1)),
        Move("Let them come, and hold still", Turn("There's nothing so hard to sing at as {ours} people who say nothing.", line=1, theirs=-1), needs="drill"),
        Move("Answer with a charge", Turn("They lose their place in the second verse, and a good deal of ground.", line=2, men=-4), ("Athletics", "Intimidation"), 15,
             Turn("You've run a long way uphill in order to be out of breath.", line=-1, men=-4)),
    ), when="first"),
    # --- And then ------------------------------------------------------------------------------------------
    Moment("left", "The Left's Giving Way", "It doesn't break. It leans, like a fence, and then there are people going past you who are only looking for their hats.", "left", (
        Move("Get there, and stand still", Turn("You stand still. It's the hardest thing there is. They stop, and turn round, and somebody gives you your hat back, although it isn't yours.", line=2, heart=1),
             ("Intimidation", "Persuasion", "Athletics"), 15, Turn("You stand still. They go round you, on both sides, and some of them apologize.", line=-2, heart=-1)),
        Move("Send the hired company", Turn("They finish their lunch first. Then they walk over there, and it's quiet.", line=2), needs="hired"),
        Move("Plug the hole yourself", Turn("There were more of them in the hole than it looked. There aren't now.", line=2, heart=1), fight="soldiers"),
        Move("Let it lean, and push on the right", Turn("The whole field turns slowly, like a door. It's nobody's plan, and both sides will claim it.", line=0, men=-5, foes=-6)),
    )),
    Moment("arrows", "Arrows", "It goes dark for a moment, and it isn't a cloud. Then everybody's very interested in the man next to him, and whether he's got a shield.", "front", (
        Move("Shields up, all together", Turn("They go up like a roof. It sounds like hail, and then like hail that's given up.", line=1, heart=1), needs="drill"),
        Move("Run in under them", Turn("The trick with arrows is to be where they aren't yet. You're there, with sixty others, and the archers hadn't planned for company.", line=2, foes=-5), ("Athletics", "Acrobatics"), 15,
             Turn("They had planned for it.", line=-1, men=-6)),
        Move("Find the one who gives the word", Turn("He has a green hat, and you've got one clear look at him. After that nobody knows when to shoot, so that they do it one by one, out of politeness.", theirs=-2, line=1), ("Perception", "Stealth"), 16,
             Turn("You've found a man with a green hat. He sold hats.", men=-4)),
        Move("Ask the wind for a favor", Turn("It turns, just when they've let go. There's a long silence, in which {many} archers look up.", foes=-7, theirs=-1), ("Arcana", "Nature", "Religion"), 14,
             Turn("The wind's listening. It has thought of something funnier.", men=-4), needs="magic"),
    )),
    Moment("cook", "The Cook Would Like to Know", "In the middle of everything there's a cook at your elbow. He's got three hundred dumplings, they're done *now*, and where does he put them?", "behind", (
        Move("Dumplings for everybody, in turns", Turn("They come back out of the line by tens, eat one standing, and go in again. The others can smell it. It's very nearly cruel.", heart=2, theirs=-1), ("Insight", "Persuasion", "Performance"), 13,
             Turn("They all come back at once.", line=-2)),
        Move("Throw them", Turn("A dumpling straight from the pot, at forty feet, is not a thing that armor was made for.", line=1, foes=-3), ("Athletics", "Sleight of Hand"), 13,
             Turn("They catch them. They call out for the sauce.", theirs=1)),
        Move("Not now", Turn("He goes away. You'll hear about this until you die, and possibly today.", heart=-1, line=1)),
    )),
    Moment("gap", "A Gap", "For as long as it takes to breathe in, there's nobody in the middle of their line. You can see right through to the trees. There's a deer there. It looks as surprised as you are.", "middle", (
        Move("Go through it, and take everybody along", Turn("You're through, and behind them, and the deer has gone. Nobody likes to be fought from the side where he keeps his lunch.", line=3, men=-4), ("Athletics", "Animal Handling", "Persuasion"), 16,
             Turn("You're through. It closes behind you. It was rather a good plan, and it wasn't yours.", line=-2, men=-6)),
        Move("It's a trap, and you know it", Turn("You've seen this in a ditch, with somebody's finger drawing it in the mud. You wait. By and by {many} of them come out of the trees, feeling foolish.", line=2, theirs=-1), needs="scouted"),
        Move("Be careful, and close up", Turn("The gap's gone. Both sides pretend that it was never there.", heart=-1)),
    )),
    Moment("run", "Somebody Has Run", "It's only one. He's fourteen, he's from a village where they know your name, and he runs beautifully. The ones next to him are watching how far he gets.", "right", (
        Move("Run with him for a while", Turn("You run next to him as far as the big oak. Then you ask him whether he'd show you the way back. He does. He's very proud of it, all his life.", heart=3), ("Insight", "Persuasion", "Athletics"), 14,
             Turn("He's faster than you are. That makes two who've run.", heart=-2, line=-1)),
        Move("Shout something they'll remember", Turn("It's a very rude word, and it's for the other side. Everybody turns round to see who you mean.", line=1, heart=1), ("Intimidation", "Performance"), 14,
             Turn("They remember it. They'll be telling their grandchildren what you said to a boy of fourteen.", heart=-2)),
        Move("Let him go", Turn("You let him go. About nine others thank you for it, over their shoulders.", men=-3, heart=-1)),
    )),
    Moment("banner", "Their Flag", "It has come loose from everybody who should be around it. There's one man holding it, with both hands, and he can't hold anything else.", "right", (
        Move("Take it off him", Turn("He gives it to you as one hands over a baby. All along their line heads go up, and look for it, and find it in the wrong place.", theirs=-2, line=1), ("Sleight of Hand", "Acrobatics", "Athletics"), 15,
             Turn("He bites.", heart=-1, men=-2)),
        Move("Fight your way to it", Turn("It was worth more to them than it looked, and there were more of them. You've got it all the same.", theirs=-2, line=2), fight="soldiers"),
        Move("Point at it, and laugh", Turn("It's upside down. Nobody had told him. Now everybody does.", theirs=-1), ("Performance", "Deception"), 13,
             Turn("It isn't upside down. It's meant to be like that.", theirs=1)),
    )),
    Moment("mud", "Mud", "What was a field at seven has thought better of it. People are leaving their boots in it and going on without them, which neither side had planned for.", "left", (
        Move("Lead them round by the dry bit", Turn("There's a line of slightly different grass. You'd never see it, unless you'd been brought up by somebody who lost a cow.", line=2), ("Survival", "Nature"), 15,
             Turn("It's different grass, because it grows on a pond.", line=-1, men=-4)),
        Move("Let them come to you through it", Turn("It takes them twenty minutes to do sixty yards. By then they'd like a chair.", line=1, foes=-5), needs="ditch"),
        Move("Boots off, everybody", Turn("Nothing but bare feet. They come out of the mist without a sound. It's told of for years, mostly by the people who found the boots.", line=2, heart=1), ("Performance", "Persuasion", "Athletics"), 15,
             Turn("It's November, as it turns out, from the ankles down.", heart=-2)),
    )),
    Moment("wounded", "Those Who're Lying Down", "There's a wall, and behind it they've put the ones who can't stand up. It's a longer row than you'd thought. One of them is holding a hand, and there's nobody on it.", "behind", (
        Move("Stay, and do what you can", Turn("You do what you can, which is a good deal. Word goes along the line that nobody's being left behind a wall. They stand differently after that.", heart=3, men=3), ("Medicine", "Religion"), 14,
             Turn("You do what you can.", heart=1)),
        Move("All of them, yours and theirs", Turn("You have theirs brought in too. Somebody on the other side has seen it, and then a good many have, and it's awfully hard to go on after that.", theirs=-3, heart=1), ("Medicine", "Persuasion"), 16,
             Turn("They think that you're taking prisoners. They come to fetch them.", line=-1)),
        Move("Back to the front", Turn("You say something kind, and go. It's what you're for, just now. You'll think of that hand.", line=1, heart=-1)),
    )),
    Moment("friends_come", "Somebody's on the Hill", "There are people on the hill, and they aren't yours, and they aren't theirs. Everybody has stopped to see who they are. They've stopped too, to see who you are.", "right", (
        Move("Wave", Turn("They wave. They're the sixty from the lane. They were passing again.", line=3, heart=1, theirs=-1), needs="friends"),
        Move("Wave as if you knew them", Turn("Sixty people on a hill, and you've got your arm in the air like an old friend. They're pilgrims, and wave back. The others don't wait to be introduced.", theirs=-3, line=1), ("Deception", "Performance"), 15,
             Turn("They wave back. They've brought sandwiches. They'd like to know who's winning.")),
        Move("Get on with it while they're looking", Turn("It isn't sporting. It works, though, for about two hundred yards.", line=1, men=-2)),
    )),
    Moment("mill_fire", "The Mill's Burning", "It goes up like a hat. The miller's standing in front of it, and behind him there's a good deal of grain, and next to him there's a bucket.", "behind", (
        Move("Save the mill", Turn("It takes forty people and the duck pond. It's black down one side, and it'll always lean, and it turns.", heart=2, line=-1), ("Athletics", "Survival"), 13,
             Turn("It falls down slowly, and with dignity. The wheel goes on turning for a while, by itself.", heart=-1, line=-1)),
        Move("Use the smoke", Turn("It lies along the ground like a wall, and you go along behind it. Nobody asks the miller what he thinks about this.", line=2, foes=-4), ("Stealth", "Survival"), 14,
             Turn("The wind turns. Now it's their wall.", line=-2)),
        Move("Let it burn", Turn("You let it burn. The miller looks at you, and then he takes the bucket, and goes and hits somebody with it.", line=1, heart=-1)),
    ), work="mill"),
    Moment("bridge", "The Bridge", "Whoever holds it can go home for supper. It's nine feet wide. There are {ours} people at one end and {many} at the other, and a goat in the middle.", "middle", (
        Move("Hold it yourself", Turn("Three at a time is all that there's room for. You've got time for three at a time.", line=3, heart=2), fight="soldiers"),
        Move("Reason with the goat", Turn("You whisper something to it, and turn it round. Nobody has ever gone over nine feet of bridge as fast as that goat, and nobody on it has stayed.", line=2, theirs=-1), ("Animal Handling", "Nature"), 14,
             Turn("The goat has its own side.", men=-3, heart=-1)),
        Move("Saw through it", Turn("It had taken three weeks to build. It takes four minutes. They look at you across the water, and some of them take their boots off and put their feet in.", line=1, foes=-3), ("Investigation", "Athletics"), 13,
             Turn("You're on the wrong side of it.", line=-1)),
    ), work="bridge"),
    Moment("orchard", "In the Orchard", "They've got in among the trees. It's the one place where nobody can see anybody, and the trees are only as high as your hip, so that nobody can see why not.", "left", (
        Move("Go in after them, quietly", Turn("It's like a children's game, except for the axes. You come out on the other side with more people than you went in with, and some of them are theirs.", line=2, foes=-4), ("Stealth", "Perception"), 15,
             Turn("They're better at it. One of them was a child more recently than you.", line=-1, men=-4)),
        Move("Call out what the trees cost", Turn("Three hundred and fifty gold pieces. You can hear them stepping more carefully. One can't do that and fight.", theirs=-2, line=1), ("Persuasion", "Intimidation", "Performance"), 14,
             Turn("“How much?” says somebody, and breaks a branch off.", heart=-1)),
        Move("Leave them in there", Turn("They stay in there until four, waiting for somebody to come.", foes=-5, line=-1)),
    ), work="orchard"),
    Moment("bog", "Nobody's Shown Them the Path", "There's a path through the marsh, and everybody here knows it. The others have found a path as well. It isn't the path.", "right", (
        Move("Show them how deep it is", Turn("You walk straight at them, over the water, as it looks from there. They come to meet you. They only come about half of the way.", foes=-8, line=1), ("Survival", "Deception"), 14,
             Turn("It's been a wet autumn. It isn't the path any more.", men=-5)),
        Move("Put up a sign", Turn("It says THIS WAY. You'd never have thought that it would work.", foes=-5, theirs=-1), ("Deception", "Sleight of Hand"), 15,
             Turn("They've turned it round. It's a good trick, and you very nearly fall for it.", heart=-1)),
        Move("Pull them out", Turn("It takes ropes, and the better part of an hour. They sit there on your side, wet to the neck, and nobody has the heart to begin again. Eleven of them ask whether you've any work.", foes=-6, heart=1, line=-1)),
    ), country="swamp"),
    Moment("sheep", "Nine Hundred Sheep", "Somebody has left a gate open. They come down off the hill between the two armies, in no hurry, and stop, and begin to eat the battlefield.", "middle", (
        Move("Come along behind the sheep", Turn("You go down on your hands and knees. When the sheep get to the other side there are rather more of them than there were.", line=3), ("Animal Handling", "Stealth", "Deception"), 15,
             Turn("There's a ram. He has seen through you.", line=-1, heart=-1)),
        Move("Wait until they're done", Turn("It takes an hour. People sit down. Somebody on the other side has the same uncle as somebody on yours.", theirs=-2, heart=1)),
        Move("Drive them into the others", Turn("There's no order of battle that has a page on sheep.", line=2, foes=-3), ("Intimidation", "Animal Handling"), 14,
             Turn("Sheep go where they like, and they like it here, with you.", line=-1)),
    ), country="hills"),
    Moment("barley", "The Barley's Moving", "There's no wind, and the barley's moving. It's as high as a man's chest, and it's moving toward you, in about sixty places.", "left", (
        Move("Lie down, and let them come", Turn("They come out of the barley looking for you, and find you at the height of their knees.", line=2, foes=-4), ("Stealth", "Perception"), 14,
             Turn("It was hares.", line=-1)),
        Move("Meet them in there", Turn("Nobody sees anything. Afterwards there's a good deal of flat barley, in the shape of a wheel, and people will come from far away and say that it was fairies.", line=2, heart=1), fight="soldiers"),
        Move("Ask for that field's owner", Turn("Old Marl Tanner goes to the edge of the field, and says what she thinks about it. All sixty stand up.", theirs=-2), ("Persuasion", "Insight"), 14,
             Turn("She thinks that it's your fault.", heart=-1)),
    ), country="grassland"),
    Moment("snow", "It's Begun to Snow", "It comes down on both sides alike, and very quietly. Everybody has the same color after ten minutes. You hear somebody ask, “Are you one of ours?” and somebody else say, “I was going to ask you.”", "front", (
        Move("Get fires lit, and let them see it", Turn("Forty fires, and soup. Over there they've got one, and it's the Captain's.", heart=2, theirs=-2), ("Survival", "Persuasion"), 14,
             Turn("It's wet wood. Now everybody's got the same color, and that's black.", heart=-1)),
        Move("Attack while nobody can count", Turn("They think that you're twice as many. By the time that they've wiped their eyes, you very nearly are.", line=2), ("Deception", "Stealth"), 15,
             Turn("You've fought for a quarter of an hour, very bravely, against the Third Village.", men=-5, heart=-1)),
        Move("Begin with the snowballs", Turn("It starts as a joke. It goes on as one. There are a good many things that one can't do to somebody afterwards.", theirs=-2, line=-1, heart=1)),
    ), season="winter"),
    # --- And how it ends ----------------------------------------------------------------------------------------
    Moment("horse", "{Champion}", "And there, across the field, is {champion}, under a flag with {arms} on it. You've seen each other. It goes quiet around the two of you, as it does in a room when somebody's said a name.", "middle", (
        Move("Go and meet {them}", Turn("It's over very fast, as those who were there say, or it went on for an hour, as they'll say later.", line=4, theirs=-3, heart=2), duel=True),
        Move("Offer to let them go home", Turn("“With the flag?” “With the flag.” There's a long silence, and then you can hear {many} people thinking about supper.", line=3, theirs=-2), ("Persuasion", "Insight"), 16,
             Turn("“I thought you'd never ask,” comes the answer, and everything that was behind {them}.", line=-2)),
        Move("Look past {them}, and turn pale", Turn("You look at something behind {them}, and take one step back. It's an old trick, and {they} knows it, and {they} turns round all the same.", line=3), ("Deception", "Performance"), 16,
             Turn("{They} knows it.", line=-1, heart=-1)),
    ), when="last"),
    Moment("last_push", "Everybody Who's Left", "It's four in the afternoon. Nobody has won, and nobody has got any breath left to say so. One more, then. You can feel it go along the line, from shoulder to shoulder.", "front", (
        Move("Go first", Turn("You go first. You don't look round. That's the whole of it: you don't look round, and there they all are.", line=3, heart=2), ("Athletics", "Persuasion", "Intimidation"), 15,
             Turn("You go first. You look round.", line=-2, heart=-1)),
        Move("Let them come, one last time", Turn("They come as far as the stakes, and stop there, and lean on them. Somebody begins to laugh. That's the end of it, really.", line=3, theirs=-1), needs="ditch"),
        Move("Keep them for the evening, when they're tired", Turn("You've held a pie back. It's the last one, and it's for the last rank. Nobody could say afterwards why that should have settled it.", line=3, heart=1), needs="fed"),
        Move("Hold what you've got", Turn("You hold what you've got.", line=1)),
    ), when="last"),
)  # fmt: skip
MOMENT = {one.key: one for one in MOMENTS}
