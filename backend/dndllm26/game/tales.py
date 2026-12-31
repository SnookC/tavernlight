"""What the people who travel with the hero don't talk about, at first.

Every companion has one of these. They tell it by the fire in three parts, in their own words, and the third
part asks for something: a place to go together, and a thing to do there. There's more than one way to do it,
and it can end well or not, but once it's done, it's done, and it was done together."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Way:
    """One way to go about it. The companion rolls, with the hero's help, or the hero does, or it costs money."""

    label: str
    who: str  # "companion", "hero" or "gold"
    skill: str = ""
    dc: int = 13
    gold: int = 0  # at the level where a hero has little; it's worth more later
    good: str = ""  # told in place of the tale's own ending
    poor: str = ""


@dataclass(frozen=True)
class Tale:
    key: str
    title: str
    suits: tuple[str, ...]  # classes that it was written for; anybody can have it
    hint: str
    truth: str
    ask: str
    place: str
    there: str  # what is found at the place
    ways: tuple[Way, ...]
    good: str
    poor: str


TALES = (
    Tale(
        "bell", "The Bell", ("Cleric", "Paladin", "Monk"),
        "Don't mind me. I don't sleep when it rains. I count, instead. It's nineteen, always, so I don't know why I count.",
        "There was a bell on the river, for when the water rose, and it was mine to ring. One night it rose and I was asleep. Nineteen people. "
        "I've told you that I left home to see the world. I left because nobody there would say my name out loud.",
        "They put up a stone at the old ferry landing, with the names. Every year they go and stand there, and I've never gone. I'd like to. "
        "I'd like to say that it was me. I don't think that I can do it with nobody beside me.",
        "the old ferry landing",
        "A stone, nineteen names, and thirty people with lanterns, who stop talking when they see who has come.",
        (
            Way("Stand beside {name} while it's said", "companion", "Persuasion", 13),
            Way("Speak first, so that {name} doesn't have to begin", "hero", "Persuasion", 14),
            Way("Find the ferryman and ask what he saw that night", "hero", "Investigation", 14,
                good="The ferryman doesn't want to say it. Then he does: the clapper had been out of that bell since spring. The council had sold it for "
                "the bronze, and meant to buy another. “You could have rung until your arms came off,” he tells {name}, in front of all of them. "
                "Nobody speaks for a long time. {name} puts a hand on the stone and stays like that, and slowly people come and stand close."),
        ),
        "{name} says it: all of it, with no excuses, and reads the nineteen names from the stone. When it's over, a very old woman gives {name} "
        "her lantern to hold, because her arm is tired. That's all. It's a good deal.",
        "{name} says it. Most of them turn their backs, and one spits. But it has been said, out loud, in the right place, and on the way back "
        "{name} sleeps through a night of rain for the first time in years.",
    ),
    Tale(
        "colours", "The Colours", ("Fighter", "Barbarian", "Ranger"),
        "What's at the bottom of my pack? A blanket. No, leave it, it's an old one, and it's folded the way that it has to be folded.",
        "It's a flag. The colours of the Fourth of Harrow. There were two hundred of us on a hill, and then there were about thirty, and somebody "
        "put this in my hands and I ran with it. Everybody thinks that I saved it. I was running before I had it.",
        "Our old sergeant keeps an inn now, the Broken Drum. I've been past the door four times. I want to give it back, and tell her how it "
        "really was, and then she can do what she likes about it.",
        "the Broken Drum",
        "A low room, a fire, and a woman with one ear behind the bar, who puts down the glass that she was drying.",
        (
            Way("Let {name} tell her, and stay at the table", "companion", "Persuasion", 13),
            Way("Drink with the sergeant until she's ready to hear it", "hero", "Insight", 13),
            Way("Tell her what {name} has done since", "hero", "Persuasion", 14),
        ),
        "The sergeant hears it to the end. “We were all running,” she says. “I was in front of you. You were the only one who picked something up.” "
        "The colours hang over the bar now, and there's a chair under them that nobody but {name} may sit in.",
        "The sergeant takes the flag, folds it again, the right way, and says: “Thank you for bringing it back. Now go.” Outside, {name} breathes out. "
        "“That's fair,” says {name}. “That's what I came for, I think. Fair.”",
    ),
    Tale(
        "brother", "The Other One", ("Rogue", "Bard"),
        "I had a brother who could open anything. Have. I have a brother. Pass the bread.",
        "We robbed a tax house, he and I. I was the one who dropped the lamp. He said, run, I'm right behind you, and he wasn't, and he knew that he "
        "wouldn't be. He's in the quarry at Stonegate, breaking rocks under my name. He gave them my name so that they'd stop looking.",
        "He has two years left, and people don't live two years at Stonegate quarry. I want him out. Not over the wall: he'd never run right again. Out "
        "through the gate, with his own name.",
        "Stonegate quarry",
        "A gate, a wall of white dust, and a warden with clean hands who asks what your business is.",
        (
            Way("Let {name} own up to it, name and all", "companion", "Persuasion", 14),
            Way("Argue the law with the warden", "hero", "History", 14),
            Way("Pay the fine that's still owing", "gold", gold=150,
                good="The warden counts it twice, and writes a line in a book. Then a thin man walks out through the gate, white from head to foot, and "
                "looks at {name}. “You've got fat,” he says. They hold on to each other for so long that the warden goes indoors."),
        ),
        "It takes all day. In the end the warden finds that he has a man in the book who isn't in the quarry, and a man in the quarry who isn't in "
        "the book, and that he'd rather have neither. The brother walks out white with dust. “You've got fat,” he says to {name}.",
        "The warden won't hear of it: but he does let {name} in, for an hour. When {name} comes out, it's with a list. “Boots,” says {name}. "
        "“He wants boots, and a mask for the dust, and he's got a girl in the kitchens who smuggles him eggs. He'll do two years. He'll do them "
        "on his head.”",
    ),
    Tale(
        "pages", "Eleven Pages", ("Wizard", "Sorcerer", "Warlock"),
        "My teacher used to say that a book is a door that you can carry. She never said what happens if you steal one.",
        "Eleven pages, out of the middle of her own spellbook. I was seventeen, and she'd told me that I wasn't ready. I wasn't. That's why my "
        "eyebrows are like this. She never sent anybody after me. That's the part that I can't stand.",
        "She's dying, they say, at the tower on Sallow Hill, and she's still teaching: she has a girl of nine there. I'd like to take her "
        "the pages while there's somebody to take them to.",
        "the tower on Sallow Hill",
        "Ninety steps, a smell of candles, and an old woman in a great many shawls, who doesn't look round. “You're late,” she says.",
        (
            Way("Let {name} put them back, page by page", "companion", "Arcana", 13),
            Way("Ask her what she's been waiting to say", "hero", "Insight", 13),
            Way("Show the girl of nine a trick or two, and give them some time", "hero", "Performance", 14),
        ),
        "She has the pages put back in order, and corrects one of them, in the margin, because there was a mistake in it all along: that was "
        "the eyebrows. “I left them where you'd find them,” she tells {name}. “You were never going to be ready. You were going to be good.”",
        "She takes the pages without a word and has the girl show you out. But at the bottom of the ninety steps the girl runs after you. "
        "“She says to tell you that the ninth one has a mistake in it. She says that she's sorry about the eyebrows.”",
    ),
    Tale(
        "wedding", "An Invitation", (),
        "Is that a church? No, it's all right. I just like to know where the doors are.",
        "I was nearly married, once. There was a cake with sugar birds. I went out for some air, and I've been getting some air for six years "
        "now. It wasn't that I didn't love anybody. It was the birds. I can't explain it better than that.",
        "I've had an invitation. I know the handwriting. There's a different name in the place where mine was, and underneath: “You may as well see how it's done.” It's at "
        "the orchard at Merrow. I'd rather fight something. Will you come?",
        "the orchard at Merrow",
        "Long tables under apple trees, two hundred guests, and a silence that spreads from table to table like spilled wine.",
        (
            Way("Let {name} give a toast", "companion", "Performance", 13),
            Way("Take the mother aside before she gets to the cake knife", "hero", "Deception", 14),
            Way("Bring a present that nobody can be angry at", "gold", gold=60,
                good="It's a clock with a bird in it, and the bird is sugar. There's a moment when it could go either way. Then somebody in white begins to laugh, "
                "and can't stop, and has to hold on to {name}. They dance once. It's a very good dance, and it's about six years late."),
        ),
        "{name} stands up, and says that there are three things to know about running away: that it's faster than you'd think, that you take "
        "yourself along, and that nobody ever saves you any cake. By the end two hundred people are laughing, and there's a plate with a sugar bird on it.",
        "It isn't a good speech. There's a stretch of it about birds. But the bride and groom raise their glasses, because it's their day and they can afford to, and "
        "{name} walks out through the gate, this time, and closes it behind.",
    ),
    Tale(
        "wolf", "Sorrel", ("Druid", "Ranger", "Barbarian"),
        "Listen. No, it's gone. There's one that I listen for. She has a catch in her voice, at the end, as if she'd forgotten what it was about.",
        "I found her in a trap, with her eyes still shut, and I raised her on goat's milk in my shirt. Sorrel. Then I was sent for, and I took her up to the "
        "tree line and told her to go. It's the worst thing that I've ever done, and it was the right thing. I've never got the two to agree.",
        "They're putting up a price at Hallam's Fold: a red wolf with a white foot, that isn't afraid of people, and takes sheep. Of course she isn't "
        "afraid of people. That's my doing. I want to get there before somebody who's good at it does.",
        "Hallam's Fold",
        "Dead sheep in a row under sacking, eleven shepherds with bows, and on the hill, against the sky, something red that's looking down.",
        (
            Way("Let {name} walk up there alone, and hold the shepherds back", "companion", "Animal Handling", 13),
            Way("Lead her over the pass, to a valley with deer in it", "hero", "Survival", 14),
            Way("Pay for the sheep", "gold", gold=80,
                good="Money talks to shepherds, a little. It buys an hour. On the hill {name} sits down in the grass with both hands open, and a red wolf "
                "with a white foot lies down three yards away, and puts her chin on the ground. When the hour is over, she goes north, over the pass, "
                "and looks back once."),
        ),
        "She comes. After all that time she comes down, on her belly, like a cub, and {name} talks to her for as long as it takes. She's never seen at "
        "Hallam's Fold again. There's a red wolf with a white foot on the far side of the pass, they say, and she has cubs.",
        "She won't come. She looks for a long time, and then she's over the ridge and gone, with an arrow behind her that falls short. “Good,” says {name}, "
        "and it's hard to look at. “She's learned to be afraid of people. Good.”",
    ),
    Tale(
        "name", "A Name, Slightly Used", ("Warlock", "Sorcerer", "Bard"),
        "That isn't my name, you know. The one that you call me. It's a good one, though. I've grown into it.",
        "I sold the other one. I was very hungry, and there was a clerk with ink on his horns who bought small things: names, birthdays, the smell of "
        "somebody's kitchen. I thought, what's a name? My own mother walked past me in the street that week.",
        "I've found out where he does business. He's got a counter at the pawnshop with no sign, and he can't refuse to sell: it's in his nature. "
        "He can only make it hard. I want it back. I don't even know if it's any good.",
        "the pawnshop with no sign",
        "Shelves up into the dark, a thousand little drawers, and a small, neat devil who is so pleased to see {name} again.",
        (
            Way("Read the contract: all of it, and the back", "hero", "Investigation", 14),
            Way("Let {name} haggle", "companion", "Deception", 13),
            Way("Play him for it, and watch his hands", "hero", "Sleight of Hand", 15),
        ),
        "He opens a drawer and hands it over, wrapped in brown paper. {name} looks at it for a while, and says it, once, out loud. It's a plain "
        "sort of name. “Keep calling me the other one,” says {name}. “But my mother's going to get a letter.”",
        "The little devil closes the drawer and is so very sorry. But he has said it: he had to, to say no. {name} heard it. “He can keep the paper,” says "
        "{name}, outside. “It was only ever the word that I wanted.”",
    ),
    Tale(
        "grave", "An Unmarked Place", ("Cleric", "Paladin", "Fighter"),
        "My father? He was a miller. He was a good one. That's all that there is to say.",
        "They hanged him for a fire. Three barns and a child in one of them. I was eleven, and I threw a stone at him with the others, because I "
        "thought that they'd be kinder to us after that. They weren't. And last winter a man on his deathbed in another country told a priest that it was him.",
        "He's in the corner by the wall at Low Marrow, with nothing on him. I've had a stone cut. I want the reeve to read out what that man said, in front "
        "of the church, on a day when they're all there. Then I want to put my father's name on the ground.",
        "Low Marrow",
        "A green, a church, a wall with nettles in the corner, and a village that remembers perfectly well.",
        (
            Way("Let {name} read it out, with the priest's seal on it", "companion", "Persuasion", 13),
            Way("Make the reeve do it: it's his to do", "hero", "Intimidation", 14),
            Way("Find somebody who always knew", "hero", "Insight", 14),
        ),
        "It's read out. Nobody says anything, and then an old man takes his hat off, and then they all do. Four of them carry the stone. "
        "{name} finds a pebble in the grass by the wall, looks at it, and puts it in a pocket.",
        "They won't have it read. It was so long ago, they say, and it's a feast day. So {name} sets the stone alone, with you holding the other end, while the "
        "bells ring for something else. In the morning there are flowers on it. Nobody knows whose.",
    ),
    Tale(
        "map", "The Edge of the Map", ("Ranger", "Rogue", "Druid"),
        "See how the coast stops there? Somebody ran out of paper. My mother couldn't stand that. She'd get up from the table.",
        "She drew maps. When I was eight she went to find out what was on the other side of one, and said that she'd be back for my birthday. She didn't "
        "say which. She wrote, for a while. The letters got shorter, and then they were only little drawings of the shore.",
        "The last one was from the light at Farrow Head. It's a lighthouse: I've found it on a map, one of hers. I've had that letter for eleven years, and I've "
        "always had something else to do. I haven't got anything else to do.",
        "the light at Farrow Head",
        "A white tower at the end of everything, a keeper who's nearly blind, and a room at the top that he has never cleared.",
        (
            Way("Let {name} go through the room", "companion", "Investigation", 13),
            Way("Sit with the keeper and let him get round to it", "hero", "Insight", 13),
            Way("Follow the marks that she left along the cliff", "hero", "Survival", 14),
        ),
        "There are nineteen notebooks, and a tin. In the tin is a pressed flower for every birthday, each with a year on it, up to the winter when the boat didn't come in. She "
        "was always just about to come home. On the last page of the last map, past where the paper used to stop, she's written {name}'s name on an island.",
        "The room is only a room. She took it all with her in the boat, that last time. But the keeper has kept her compass, and he puts it into {name}'s hand and closes "
        "the fingers over it. “She'd talk about you until the oil ran out,” he says. “I thought that you were a much smaller person.”",
    ),
    Tale(
        "bout", "The Bout at Three Pines", ("Monk", "Fighter", "Paladin"),
        "You drop your left hand when you're tired. So did I. Somebody told me to, once. No: it's nothing. Keep your hand up.",
        "I was the best of my year at Three Pines. In the last bout, with the school watching, my master looked at me and shook his head. Just that. "
        "And I dropped my left hand. The other one's father had paid for the roof.",
        "He has the school at Three Pines now, the other one. He's not a bad man. I don't think that he knows. I want that bout again, with nobody shaking their head. I don't care "
        "if I lose it. That's not true. But I want it.",
        "the school at Three Pines",
        "Swept sand, forty students on their knees, and a man with grey in his beard who goes pale, and then bows very low.",
        (
            Way("Let {name} fight it, and shout", "companion", "Athletics", 13),
            Way("Tell him first what the roof cost", "hero", "Persuasion", 14),
            Way("Find what the old master wrote down about it", "hero", "Investigation", 14),
        ),
        "It lasts until the lamps are lit. In the end the man with the grey beard is sitting on the sand, laughing, with a split lip. “I knew,” he says. “I've known since "
        "that night. I've been waiting eleven years for somebody to come and knock me down.” He has forty students bow to {name}.",
        "{name} loses. It's close, and it's clean, and nobody shook their head. {name} lies on the sand and looks at the roof. “It's a good roof,” says {name}, and "
        "gets up, and bows, and there's something lighter in the way that {name} walks out of there.",
    ),
    Tale(
        "soup", "Granny Oake's Soup", (),
        "This is good. No, it is. It wants a bay leaf, and to be taken off before you think that it's done, but it's good.",
        "My grandmother fed half a valley out of one pot. When she died there was the pot, and the recipe, and my cousin Bertrand, and in the morning there was only the pot. He has "
        "an inn now. “Bertrand's Own.” There are people who've come from the coast for it.",
        "I don't want his money. I want it to say her name on the board. That's all. At the Golden Ladle, on a full night, in letters that people can read. And I want him to look "
        "me in the eye, and then I want a bowl of it.",
        "the Golden Ladle",
        "Sixty people, a queue at the door, a board with “Bertrand's Own” on it in gold, and Bertrand, who has just dropped a tray.",
        (
            Way("Let {name} cook against him, with the whole room as the judge", "companion", "Survival", 13),
            Way("Prove whose it was: she never wrote anything without a rude remark", "hero", "Investigation", 14),
            Way("Send it back. Loudly. Three times", "hero", "Deception", 14),
        ),
        "Bertrand holds out until the bay leaf. Then he sits down on an onion sack and cries, because he's never got it right, not once, and he's been afraid for "
        "years that somebody would notice. {name} shows him. The board says “Granny Oake's” now, and {name} eats free there for life.",
        "The room likes Bertrand's better. There's no arguing with sixty people. But when the last of them has gone, he comes out with two bowls and sits down across from {name}. "
        "“It wants something,” he says. “What did she put in it?” And {name} thinks about that for a while, and tells him.",
    ),
    Tale(
        "parcels", "Parcels", (),
        "Hold on, I want to stop at that stall. It's for a girl that I know. She's nine. She likes things with drawers in them.",
        "She thinks that I'm a friend of the family who sends parcels. I was nineteen, and I had a sword and a bad cough and no roof, and they had a farm and no children. "
        "I signed a paper. I'd do it again. I just thought that it would stop being every day.",
        "They've written. She's been asking who the parcels are from, and she's not somebody who stops asking. They say that it's for me to say, or not. It's Alder "
        "Farm. I've been to the gate before. I'd like to get further than the gate.",
        "Alder Farm",
        "A yard, a dog, two people wiping their hands, and up on the roof of the hen house a girl of nine with a very straight look.",
        (
            Way("Let {name} tell her", "companion", "Persuasion", 13),
            Way("Talk with the two who raised her, first", "hero", "Insight", 13),
            Way("Say nothing for now, and mend the barn roof together", "hero", "Athletics", 13,
                good="It takes all day, and she hands up the nails. Somewhere about the ninth row she says: “It's you, isn't it?” {name} nearly falls off the roof. “I've got a box with "
                "forty drawers,” she says. “One has your letters in it. I'm not stupid.” They finish the row."),
        ),
        "“I know,” says the girl. “You've got my nose.” Then she wants to see the sword. When you leave, late, there's a box to carry, with a drawing in it of four people, "
        "a dog and a hen house, and {name} doesn't say anything for eleven miles.",
        "It comes out all wrong, and the girl runs into the barn and won't come out. But the two of them walk {name} to the gate. “Come for the harvest,” they say. “She'll have thought of "
        "what she wants to ask by then. There'll be a list.”",
    ),
    Tale(
        "letter", "The Letter", ("Paladin", "Cleric", "Fighter"),
        "I'm a messenger, when you come down to it. I'm just slow.",
        "A knight died in my arms in a ditch, and gave me a letter, and made me swear. I thought that it was to his wife. One night I read it. It's to the man that he sold to the enemy, "
        "and it says how, and for how much, and that he was the best friend that he ever had. That was four years ago.",
        "He's alive, that man. He lost a hand over it, and he never knew why they were waiting for him. He keeps bees at Saint Orrin's. I swore to put it in his hand. I never "
        "swore to do it quickly, and I've lived on that for four years.",
        "Saint Orrin's",
        "Forty hives on a slope, a hum like a far-off choir, and a man with one hand who has just taken off his veil.",
        (
            Way("Let {name} hand it over, and wait while he reads", "companion", "Persuasion", 13),
            Way("Ask him first whether he'd want to know", "hero", "Insight", 14),
            Way("Tell him what the knight's face was like, at the end", "hero", "Persuasion", 14),
        ),
        "He reads it twice, and folds it. “I've hated the wrong man for ten years,” he says. “I must write to him. He'll be so surprised.” He gives {name} a jar of honey, and "
        "asks how the knight died, and whether anybody held his hand. “I did,” says {name}.",
        "He reads it and lets it fall, and walks away between the hives, and doesn't come back. {name} picks up the letter and puts a stone on it, where he'll find it. "
        "“I swore to put it in his hand,” says {name}. “I didn't swear that he'd thank me.”",
    ),
    Tale(
        "twin", "The Other Voice", ("Warlock", "Wizard", "Cleric"),
        "If I answer something that you didn't say, take no notice. Somebody else said it.",
        "There were two of us, and one went through the ice on Glass Mere when we were ten. I still hear Wren. Not like a ghost: like somebody in the next room. Getting older, too. "
        "Making the jokes that you'd make at that age. I've asked priests, and they say that it's grief. Grief doesn't know the end of riddles that I've never heard.",
        "It's been saying one thing for a month: come and get it. At Glass Mere. I don't know what “it” is. I'd have gone alone, but I think that somebody ought to be there who "
        "only hears one of us.",
        "Glass Mere",
        "Black water without a ripple on it, and under it, a long way down, something that gives back the light.",
        (
            Way("Let {name} call out, and listen for what comes back", "companion", "Religion", 13),
            Way("Dive for it", "hero", "Athletics", 15),
            Way("Work out what the light is, first", "hero", "Arcana", 14),
        ),
        "It's half of a tin whistle. {name} has had the other half on a string all along. Put together, it plays one tune, badly, and from the far shore somebody whistles the end of it. "
        "“Wren says that that's all,” says {name}, after a while. “Wren says goodbye. Wren says that my hair looks stupid.” And then, for the first time in years, there's nobody in the next room.",
        "The light goes out before anybody can reach it. {name} stands in the water to the knees, listening. “No,” says {name}. “Still there. Still talking.” And, after a "
        "moment, almost laughing: “Wren says that it was only an excuse to see me go in with my boots on.”",
    ),
    Tale(
        "song", "Everybody's Song", ("Bard", "Sorcerer", "Rogue"),
        "Could we sit somewhere else? They're going to play it. They always play it. There, you see?",
        "I wrote that. The one that you were humming yesterday. I wrote it in a hayloft for one person, and we sang it together, and one day I woke up and my partner was gone, with the lute, and by summer it was "
        "Lucan Vane's. He plays for dukes. I've heard it at funerals.",
        "He's playing at the Lantern Hall. There's a last verse that he always leaves out, because he doesn't know what it means. I'd like to be there when somebody asks him.",
        "the Lantern Hall",
        "Velvet, a thousand candles, and a man in white with a lute that {name} would know anywhere, tuning it a little wrong.",
        (
            Way("Let {name} stand up in the third row and sing the last verse", "companion", "Performance", 13),
            Way("Ask him about the last verse, from the balcony", "hero", "Performance", 15),
            Way("Have a word with him in his dressing room", "hero", "Intimidation", 14),
        ),
        "There's a silence, when it's over, such as musicians dream about. Then Lucan Vane takes off the lute and walks down into the hall, and holds it out. “I've been wanting to know how it ends for nine "
        "years,” he says. It's {name}'s song now, wherever it's played. It's also {name}'s lute.",
        "The crowd shouts {name} down: they've paid to hear Lucan Vane. But he has stopped playing. He looks into the third row for a long time, and plays the rest of it as if somebody had "
        "cut a string. It's never the same after that, they say. He sends the lute back in the spring, without a letter.",
    ),
    Tale(
        "door", "The Name on the Door", ("Barbarian", "Wizard", "Monk"),
        "Where I come from, everybody's name is over the door. You can put your hand up and feel your great-grandmother. It's a good way to do it. Mostly.",
        "They chiselled mine out. There was a marriage that would've ended a feud, and it was mine, and I said no in front of both families. People died in that feud after that. "
        "Not many. I could tell you their names. They're over the door.",
        "My grandmother is ninety, and she's sent me a chisel. No letter: a chisel. I think that I know what it means. The Hall of the Long Door has a feast on, and everybody "
        "will be there who ever threw a cup at me. I want to go home for an evening.",
        "the Hall of the Long Door",
        "Four hundred names over a door as wide as a street, one gap, and a great many relatives with cups in their hands.",
        (
            Way("Let {name} speak for the gap in the wall", "companion", "Persuasion", 13),
            Way("Speak to the other family: it's their dead, too", "hero", "Persuasion", 15),
            Way("Remind them of what the old law says about grandmothers", "hero", "History", 14),
        ),
        "It takes until midnight, and three cups are thrown. Then the grandmother gets up, and everybody else sits down. She holds the ladder herself. {name} cuts the name again, a little crooked, "
        "and people put their hands up to it, one after the other, on their way to bed.",
        "They won't have it: not this year. But the grandmother walks {name} out, on her stick, past all of them, and stops beneath the gap. “I cut mine out as well,” she says. “Last night. Look.” And "
        "there are two gaps there now, side by side, and {name} laughs until it isn't laughing any more.",
    ),
)  # fmt: skip
BY_KEY = {tale.key: tale for tale in TALES}
