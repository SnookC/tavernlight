"""The first thing that anybody reads of an adventure. It used to be written anew each time, by a storyteller who begins with the weather and the smell of wet
earth; and the whole of Tallow Farm stood in the middle of a city once. These are ours, word for word, and they're there at once."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FirstScene:
    time: str  # of the day, as the clock has it
    place: str
    text: str
    moves: tuple[str, str, str]  # the first three ideas
    people: tuple[str, ...]  # who is there, with nothing that the player can't see


FIRST: dict[int, FirstScene] = {
    1: FirstScene(
        "evening", "The market square of Harrowgate",
        "The market of Harrowgate is folding its awnings when the ground rings. One deep note, up through the soles of your feet. The waist-high stone by the well has a crack in it you "
        "could put a hand into, and something on the other side is doing just that.\n\n"
        "It's a soldier's hand, in a soldier's glove, and there's nothing in the glove but bones. The paving humps up around it. People run. A baker's stall goes over, and rolls bounce "
        "between your boots.\n\n"
        "“Not that way, the other way! Leave the cheese!” A tired officer of the watch is pushing half the market toward the side streets, all by herself. Then Sergeant Dunya Pell sees that "
        "you haven't run. She points at the crack, where a second hand has joined the first, and at the heavy cart full of turnips beside it. “You. Can you fight, or can you push?”",
        ("Push the turnip cart over the crack.", "Draw a weapon and face what climbs out.", "Help the sergeant get people away."),
        ("Sergeant Dunya Pell, of the evening watch",),
    ),
    2: FirstScene(
        "morning", "The harbor wall of Lanternmouth",
        "All of Lanternmouth is standing on the harbor wall this morning, half of it in slippers. Last night the lighthouse was dark. And now there's a schooner on the sandbar, the Patient "
        "Margit, as neat as a toy, with every sail set and drawing and nobody at the wheel.\n\n"
        "“There are eight bowls on the table,” says the boy who was the first aboard, and the first off again. “The soup's still warm. I put my finger in.”\n\n"
        "The people beside him take a step away. Harbormaster Odile Crake doesn't. She's writing a sum on a piece of paper, crosses it out, and writes a smaller one. Then she looks along the "
        "wall for somebody who doesn't live here, and finds you. “The tide takes her at noon,” she says. “Until then I'd like to know what she is. I'll pay for a look. I'd go myself, but then "
        "I'd have to fill in the form.”",
        ("Row out to the Patient Margit.", "Ask the boy what else he saw.", "Ask the harbormaster about the lighthouse."),
        ("Harbormaster Odile Crake", "a boy who has been aboard the Patient Margit"),
    ),
    21: FirstScene(
        "morning", "The great barn of Little Farthing",
        "In Little Farthing it's Thursday. That's what's wrong with it. Everybody here went to bed on Tuesday.\n\n"
        "The church clock is a day behind, and nobody will climb up to put it right. The hens have laid twice. In the great barn the candles have burned down to the plates, eighty places are "
        "laid for a feast that was half eaten, and somebody has danced a hole in the floor. In the churchyard there's a new grave with flowers on it, and no name.\n\n"
        "The reeve has walked you past all of this without a word. Hesper Toll is forty and brisk, and keeps her right hand in her pocket. Now she stops inside the barn door, where something "
        "with a long tail is dragging off a ham. “You came up the road this morning,” she says. “So you weren't here. That makes you the only honest witness in the village. I want you to find "
        "out what we did.”",
        ("Look at the tables, and who sat where.", "See about the thing that has the ham.", "Ask the reeve what she has in her pocket."),
        ("Hesper Toll, the reeve",),
    ),
    22: FirstScene(
        "morning", "The green between the two Nettles",
        "Forty people stand on one side of the green and forty on the other, and every one of them is shouting the same word. It takes you a moment to understand that the word is “goose”.\n\n"
        "The forty on this side have pitchforks. The forty on that side have flails. Between them there's a brook that you could jump, one bridge, and a great many white feathers.\n\n"
        "“She's eighteen pounds, and she bites,” says a sunburned young man at your elbow, without being asked. Clerk Ambrose Finchley has a rash, a ledger, and a hat with a dent in it that "
        "looks new. “They call her the Duchess. Each side says that the other one has her. The magistrate comes on Sunday, and I was told to keep them from killing each other until then. Me.” He "
        "looks you up and down with growing hope. “Five gold pieces a day,” he says quickly. Somewhere behind the inn a gate bangs open, and something grunts.",
        ("Take the clerk's offer.", "Have a look at the feathers on the bridge.", "See what has got out behind the inn."),
        ("Clerk Ambrose Finchley, who speaks for the magistrate", "the people of Upper Nettle, with pitchforks", "the people of Lower Nettle, with flails"),
    ),
    23: FirstScene(
        "dawn", "Brod's bakery",
        "The whole street smells of bread, and there's dough on the doorstep. It has come down the bakery steps by itself, and is feeling its way toward the gutter.\n\n"
        "Inside, the back of the big oven has fallen in. Behind the broken bricks is a door of black oak, and across it, in old letters, somebody has carved: FEED IT.\n\n"
        "“I've had my back to that wall for thirty years,” says Hanne Brod. The baker has arms like a smith, flour to the elbows, and a rolling pin that she hasn't put down since four o'clock. "
        "Her apprentice, Jory, sits on a sack and looks at his shoes. He has been down seven steps, and he isn't saying what he saw. “At noon the guild will be here, and then it's their door,” "
        "she says. “I want somebody to look at those stairs first. I'll pay.” In the flour bin beside you, something small sneezes.",
        ("Lift the lid of the flour bin.", "Ask Jory what he saw on the stairs.", "Put an ear to the black door."),
        ("Hanne Brod, the baker", "Jory, her apprentice"),
    ),
    24: FirstScene(
        "evening", "The garden fence of Tallow Farm",
        "They stand along the garden fence with their arms out, like people who are waiting to be let in. Seven scarecrows. Somebody has given each of them a hat. One of them is wearing a "
        "child's.\n\n"
        "“On Monday they were down by the river,” says Edmund Tallow. He pays well for one night's work, and he told you so twice before he told you what the work was. It's the last week of the "
        "harvest, the wheat is still standing, and there isn't a farmhand left on the place. “Every morning they're a bit nearer. No footprints. I thought, boys. I thought, the wind.” He's "
        "counting them again while he talks. You can see his lips move.\n\n"
        "Behind him his wife is nailing a shutter closed. Peg, the kitchen maid, who is twelve, carries a cup of water across the yard. She sets it down in the grass in front of the smallest "
        "scarecrow, looks at you, and puts a finger to her lips.",
        ("Take a close look at the scarecrow with the child's hat.", "Ask Peg, out of earshot, about the cup of water.", "Ask Edmund Tallow what happened here before Monday."),
        ("Edmund Tallow, the farmer", "Agnes Tallow, his wife", "Peg, the kitchen maid"),
    ),
    25: FirstScene(
        "evening", "The prince's rooms",
        "Four people are dressing you at once. A fifth reads aloud from a list: “You're allergic to strawberries. You write to your aunt. You can't stand Baron Hoch. You play the harp.”\n\n"
        "An hour ago you were standing by the kitchen door of the palace, minding your own business. Then a coach came up the drive with its door open and nobody in it, and a lady of sixty in "
        "gray silk looked at the coach, and at you, and at the coach.\n\n"
        "“Prince Florian has been abroad for six years,” says Lady Philippa Crane, through a mouthful of pins. “He has changed a great deal. It's the sea air.” The chancellor hasn't sat down "
        "since Tuesday. “There are two queens downstairs, and one treaty. You eat five courses, you sign your name, you don't start a war.” She steps back to look at you. Behind her, under the "
        "bed, somebody is trying very hard not to breathe.",
        ("Look under the bed.", "Ask to see the rest of that list.", "Ask the chancellor what becomes of you afterward."),
        ("Lady Philippa Crane, the chancellor", "somebody under the bed"),
    ),
    26: FirstScene(
        "morning", "The lists at Sallowfield",
        "Eight shields hang on a rope, and under seven of them stands a knight. Under the eighth stands a girl of sixteen with a helmet in her arms, and she's trying to look as if there were a head in it.\n\n"
        "Four thousand people are eating pies. A horn has blown twice. “Number Eight,” says a small gray woman with nine fingers, without raising her voice, and it's quiet as far as the third row. Marshal Gwenda Thripp runs "
        "the tourney of the Three Swans, and she's never started late. “Where is he?”\n\n“He's coming,” says the girl. Her name is Nettie Poole, and she can't lie at all. “He's just… he isn't.”\n\nThe Marshal looks at the empty "
        "armor. She looks at the clock. Then she looks along the barrier, where the people are standing who couldn't get a seat, and her eye comes to you, and measures you from the boots up, and stops.\n\n"
        "“Blunted arms,” she says. “Three falls. Nobody dies. There's a pie for the loser.” Nettie Poole has already begun to undo the buckles.",
        ("Say yes, and get into the armor.", "Ask Nettie what became of her knight.", "Ask who the other seven are."),
        ("Marshal Gwenda Thripp, who runs the lists", "Nettie Poole, a squire without a knight"),
    ),
    27: FirstScene(
        "morning", "The landing at Gannet Rock",
        "The Rock comes up out of the spray like a bad tooth. There isn't a wall on it. There doesn't have to be: it's nine miles to the shore, and every one of them has teeth of its own.\n\n"
        "“One hour,” says Captain Hester Drum, and throws the rope. “I put off the flour and the turnips, and then I go, and I come back in thirty days. Whoever's on the wrong side of that door by then eats well. That's all I know, and I don't "
        "know it.” She doesn't look at you, or at the paper in your coat. It says who you are, and it's nearly genuine.\n\nSomewhere up there sits Ines Calloway, seventy-one years old, and somebody has paid you twenty gold to bring her "
        "home.\n\nTwo hundred steps lead up to a very small door with a very large man in front of it. Halfway down sits a boy with bare feet. He has been watching you for some time. “Have you ever seen a tree?” he asks. “Up close?”",
        ("Tell the boy about trees.", "Go up, and show the large man your paper.", "See what else is being unloaded."),
        ("Captain Hester Drum, of the supply boat", "Tobit Sparrow, a boy who was born here", "Silas Hobday, the chief warder, at the top of the stair"),
    ),
    28: FirstScene(
        "dawn", "The deck of the Merry Widow",
        "Last night there was nothing here but water. Now there's a hill, with a cloud on it, and birds.\n\n“There she is,” says Captain Philomena Stroud, and shuts her spyglass. She has buried four husbands and doesn't smile at islands. "
        "“Three days she's up, and then she's gone for thirty years. And sixty years ago Esmeralda Quick went ashore on her with a chest, and never came back for it.”\n\nLavinia Moon, the navigator, hasn't looked at the island at all. She's "
        "looking at her chart. “It's my hand,” she says to you, quietly. “It's been in my drawer for a month. I never drew it. And look.” She puts her thumb on the paper, and it comes away black. The ink is still wet.\n\nFrom up in "
        "the rigging, where a boy in a red cap is hanging by one arm, comes a shout. “Sail! Behind us! It's the Magpie, and she's seen it too!”",
        ("Get into the longboat at once.", "Take a closer look at the chart.", "Ask who's on the Magpie."),
        ("Captain Philomena Stroud, of the Merry Widow", "Lavinia Moon, the navigator", "Jem Tarrant, the cabin boy, in the rigging"),
    ),
    29: FirstScene(
        "night", "The taproom of the Sheep's Head, Hollin",
        "Five hunters sit round one fire, each with his back to a wall. You make six. On the chimney hangs a paper: FIFTY GOLD FOR ITS HEAD. Nobody has written down what it is.\n\n“More soup,” says Greta Winslow. She's the mayor of Hollin as well as the "
        "innkeeper, and she has brought everybody soup three times now. “You won't want to go out tonight. It'll be up in the high wood, I should think. Everybody says the high wood.”\n\nEverybody does. That's what has been bothering you. The tracks that you "
        "saw on the way here, in the first snow, went round this house twice.\n\nKatja Brandvold, who has forty wolves to her name, lays down her spoon. She has seen them as well. She looks at you across the fire, and raises one finger: listen.\n\nThe dog gets up. It looks "
        "at the door, and goes and lies down under the farthest bench. Outside, something walks slowly along the wall. It lifts the latch. It lets it fall.",
        ("Open the door.", "Look out of the window, at what's in the yard.", "Ask Greta what she isn't saying."),
        ("Greta Winslow, innkeeper and mayor", "Katja Brandvold, a hunter", "Lord Peregrine Swann, a hunter with a silver arrow"),
    ),
    30: FirstScene(
        "afternoon", "The gate under the hill",
        "The gate is no bigger than a cellar door. Behind it a stair goes down, and the daylight goes with it for eleven steps, and then stops, as if it had been told to.\n\n“Seven candles,” says Brother Emmerich, and counts them into his sleeve. He poured them "
        "himself. “One to a day. No other fire will burn down there for long. It's six days to the Queen Below. So we have a day to spare, as long as nobody dawdles.”\n\n“I never dawdle,” says Ambassador Leontine Ward. “I pause.” She has brought "
        "eleven trunks, and is wearing shoes that were made for a ballroom. In her arms she holds a box of plain gray lead, no longer than a loaf, and she holds it as one holds a sleeping child. It's warm. You noticed that when you helped her down from the "
        "coach.\n\nSkirrit, the guide, reaches up to your belt. He has laid one ear against the doorpost. “Stone says: go home,” he reports. “Stone always says that.” Then he looks at the box, and takes a step away from it.",
        ("Ask Skirrit what's wrong with the box.", "Look over the seven candles.", "Take the lead, and go down."),
        ("Ambassador Leontine Ward, with the box", "Brother Emmerich, the candle-keeper", "Skirrit, a deep gnome, the guide"),
    ),
    3: FirstScene(
        "evening", "The long house of Hallow Fen",
        "Everybody at the table has stopped chewing. Tap, tap, tap, says the floor, exactly under your chair.\n\n"
        "It was a good supper until now: eel and onions, and a place by the stove for the stranger, because that's how it's done in Hallow Fen, where the houses stand on stilts over black "
        "water. Nobody explains. An old woman lifts a hatch in the boards, drops a crust of bread into the dark, and shuts it again. Everybody waits.\n\n"
        "Tap, tap, tap.\n\n"
        "“That's nine nights,” Nessa Crowle says to you quietly. The reeve has a tally on her knee and rings under her eyes. “We sink our dead in the fen, with a stone at the feet. They've never "
        "complained before.” Across the table a boy of ten shakes an empty basket. “Ours is all gone,” says Wil Harrow, in a very small voice. Behind him, a second hatch has begun to lift.",
        ("Put your own bread down the hatch, quickly.", "Get the boy away from the hatch.", "Stand ready and see who it is."),
        ("Nessa Crowle, the reeve", "Wil Harrow, ten years old", "an old woman with a crust of bread"),
    ),
    13: FirstScene(
        "evening", "Tallow Row, in Merrow Quay",
        "He's laughing so hard that he can't stand. It would be catching, if it weren't for his eyes.\n\n"
        "The candle-maker slides down his own shop front, and Tallow Row empties around him. Doors shut. Somebody pours vinegar over the step where he was standing. From the harbor comes the "
        "long groan of the gates of Merrow Quay, closing for the night, with you on the inside of them.\n\n"
        "Then a small bell rings. A healer comes up the street with more bells sewn along her sleeves, so that everybody has time to get out of her way. Sister Oda Penn hasn't slept since "
        "Tuesday. She takes the man under the arms, finds that he's heavier than she is, and looks round. There's only you. “Everybody else has learned to run,” she says. “Would you take his "
        "feet?” In a doorway behind her stands a boy with a tray of blue bottles, doing sums in his head.",
        ("Take his feet.", "Ask the boy what's in the blue bottles.", "Ask the healer how it begins."),
        ("Sister Oda Penn, a healer", "Wick, a boy who sells blue bottles", "a candle-maker who can't stop laughing"),
    ),
    18: FirstScene(
        "evening", "The yard of the Speeding Hart",
        "Six horses, steaming. Five passengers, wet. A coach with one lamp lit. And a small, square woman in a post-office cap, who looks you up and down and says: “You've got two hands. You'll "
        "do.”\n\n"
        "You had only come into the yard of the Speeding Hart to get out of the rain. Now you're holding a whip. The coachman is snoring in the straw, with a cup beside him that smells of "
        "poppies, and no amount of cold water has changed his mind.\n\n"
        "“Old Bram has driven the night mail for thirty years, and he doesn't drink,” says Hesper Quayle. She hasn't lost a letter in twenty. She buckles the mailbag shut and puts it into your "
        "arms as if it were a child. “There's a pardon in there, for a man in Corran. He hangs at sunrise. It's ninety miles.” Over the roofs a bell strikes three times, and she counts along. "
        "“A quarter to nine,” she says. “At nine they shut the city gate.”",
        ("Climb up and drive for the gate.", "Check the harness before you go anywhere.", "Smell the coachman's cup, and ask who poured it."),
        ("Hesper Quayle, the postmistress", "Bram Tully, the coachman, asleep", "five wet passengers"),
    ),
    4: FirstScene(
        "afternoon", "The gatehouse of Saint Orrery",
        "The gatekeeper is made of brass and has a nice voice. “Welcome back,” it says. You have never been here before.\n\n"
        "Behind it the abbey of Saint Orrery ticks and hums, and smells of soup. There are notes pinned to everything. THIS IS THE DOOR, says the one on the door. On the bench beside it: YOU "
        "HAVE EATEN. High over the roofs stands the great clock that the road signs are so proud of. It says eleven minutes past four, and it goes on saying so.\n\n"
        "A gentle old man in a nightshirt comes across the court, humming, and takes both your hands. “Welcome,” says Abbot Colm. “You must be tired. Have we met?” A nun behind him reads "
        "something off her forearm, where the ink goes up to the elbow. “No, Father,” says Sister Ottoline. “I've looked.” The abbot beams at you, lets go of your hands, turns round once, and "
        "sees you. “Welcome!” he says.",
        ("Ask Sister Ottoline when the clock stopped.", "Read the notes that are pinned up here.", "Ask the brass gatekeeper who it takes you for."),
        ("Abbot Colm", "Sister Ottoline, who keeps the tools", "the Porter, a gatekeeper made of brass"),
    ),
    5: FirstScene(
        "dawn", "The wagon yard at Cinder Wells",
        "Gray from here to the edge of the world, and a road marked with poles so that you can find it when it's under your feet.\n\n"
        "At Cinder Wells nine wagons stand in a row in the first light, with sixty-one people on them, and every one of them is trying not to look at the water barrels. A woman with a ledger "
        "looks you over and writes something down. “Can you count?” asks Berit Oyen. She has never lost a wagon. She has lost a husband, and says so in the same breath. “Good. It's eleven days "
        "to the other side, and we have water for eight. You ride in front. You're the only one besides me who knows that.”\n\n"
        "She shuts the ledger. Behind her a wheel comes off the third wagon, slowly, like somebody sitting down. From under the canvas of the fourth comes a sneeze that isn't on any list. And "
        "from the last barrel in the row, one drop at a time, something is running into the ash.",
        ("See to the barrel, before anything else.", "Find out who sneezed.", "Help them get the wheel back on."),
        ("Berit Oyen, the caravan master", "sixty-one people on nine wagons"),
    ),
    14: FirstScene(
        "evening", "The great hall of Castle Varrenhold",
        "They've given you a velvet chair, a silver spoon, and a doctor who won't meet your eye. The last taster's name is still on the chair.\n\n"
        "It's an hour before the first bell. Snow has shut the pass, the gate of Castle Varrenhold is barred till morning, and tonight Duke Osric and the Margravine Ilse mean to end thirty "
        "years of war over dinner: seven courses, seven wines, forty guests. Nobody here trusts anybody's cook. That's what you're for.\n\n"
        "“It will be the Duke,” whispers a page, while he fills your glass. “The Margravine,” breathes a lady behind her fan. That makes six people who have told you who is going to die tonight, "
        "and it was somebody else every time. Then there's a crash from the kitchens, and a voice that could strip paint. “WHO,” roars Madame Fontaigne, “has had his thumb in my SOUP?”",
        ("Go down to the kitchens.", "Ask the doctor what became of the last taster.", "Follow the lady with the fan."),
        ("Madame Fontaigne, the cook", "Doctor Quill, who won't meet your eye", "Duke Osric Varren, the host", "the Margravine Ilse, his guest"),
    ),
    6: FirstScene(
        "evening", "The gate of Harrock Keep",
        "She is sitting very upright in the snow, just out of bowshot, as if she'd been told that was how it was done. Beside her stands a stick with a white rag on it. “Good evening,” says the "
        "wolf.\n\n"
        "On the wall of Harrock Keep nobody breathes. It's the third winter in a row here, and ninety soldiers have seen most things by now, but not this. “We have come about the coat,” says "
        "Grandmother Ash. Her grammar is excellent. “It isn't yours. We would like to have it back. We can wait until the moon is full, which is three nights.” She thinks about it. “And then we "
        "can't.”\n\n"
        "“What coat?” says Captain Lucan Ferro, to nobody. There's ice in his beard. His hand is up, and a row of archers is looking at the hand. Then he sees you, who came in with the last "
        "sledge and don't belong to anybody. “You,” he says. “Would she talk to you, do you think? Before I do something that I can't take back?”",
        ("Go out to the wolf, with empty hands.", "Ask the captain to lower that hand first.", "Ask along the wall about a coat."),
        ("Captain Lucan Ferro", "Grandmother Ash, an old she-wolf under a white flag"),
    ),
    7: FirstScene(
        "morning", "The Mud Fair, by the sunken lake",
        "Forty feet of stinking mud, a plank road, a man selling hats, and out in the middle of the lake a green copper dome with a hole in it. Then, from under all of it, a bell.\n\n"
        "The whole fair stops. The pie seller stands there with a pie. You can feel the note in your teeth. It goes on for a while, and then everybody breathes out and begins to shout again: "
        "maps, genuine maps, buckets by the hour.\n\n"
        "“Louder than yesterday,” says a woman on a coil of rope, and writes it down. Zofia Brandt is a scholar, she'll have you know, and no looter. The looters are over there. She nods at four "
        "cheerful people in new hats, already halfway along the planks. “I pay for anything that has writing on it,” she says, “and I have a spare rope, since Monday.” At the end of the road, "
        "beside the dome, thirty quiet pilgrims are taking off their shoes.",
        ("Ask Zofia Brandt about Monday.", "Catch up with the four in new hats.", "Go out along the planks to the dome."),
        ("Zofia Brandt, a scholar", "the Bright Company, four people in new hats", "thirty quiet pilgrims"),
    ),
    15: FirstScene(
        "morning", "The Warm Side, the inn at Nethermost",
        "The gulls stop here, and so do the roads. Beyond the last house there's a pole with a bell on it, and beyond the bell there's nothing at all, very bright, all the way up.\n\n"
        "Nethermost has forty houses, one inn and no trees. The inn is called The Warm Side, and everybody in it is looking at a letter that lies among the mugs. It's from the captain of the "
        "Patient Heart, who sailed north forty years ago. It came this morning. The ink is still wet.\n\n"
        "“I was four,” says the harbor master. Signe Aldane hasn't touched it. “It's his hand. It says: Do not come.” She looks round the room, past three guides who haven't agreed on anything "
        "since breakfast, and stops at you. “I'm going, of course. I need people who can carry something and keep their heads.” In the corner a gentleman in very good furs lays a purse on his "
        "own table, not quite by accident. “So do I,” says Professor Lucan Drey.",
        ("Offer Signe Aldane your help.", "Take a good look at the letter.", "Ask the professor what he wants up there."),
        ("Signe Aldane, the harbor master", "Professor Lucan Drey, a gentleman in good furs", "three guides who disagree"),
    ),
    19: FirstScene(
        "morning", "The cell under the court of Pellbridge",
        "They've had to take out a wall to get him in. He's trying not to break the bench. When he sees you he takes off a hat that somebody must have knitted for him, and says: “You'll be the "
        "advocate. I'm afraid I'm no trouble at all.”\n\n"
        "That's how it's done in Pellbridge: everybody gets a defender, even a troll, and the defenders are drawn by lot from whoever is in town. This morning the lot was you. You have a black "
        "robe that was cut for somebody else, three days, and a client with his knees round his ears.\n\n"
        "“I ate Lord Pell,” says Mudge. He says it to the floor, like a child who has been told what to say. “I'm very sorry. Could it be quick?” Outside the bars somebody has left him a "
        "basket, with a cloth over it and a note: For Mudge, who likes the small ones. It's full of turnips.",
        ("Ask Mudge what Lord Pell tasted like.", "Ask who told him to say that.", "Find out who left the basket."),
        ("Mudge, a troll, your client",),
    ),
    8: FirstScene(
        "afternoon", "The Street of Pens, in Qasr Amun",
        "Saffron, brass, a camel with opinions. “And what name shall I put?” asks the letter-writer, and dips her pen. You open your mouth. It takes a moment too long.\n\n"
        "All around you ten thousand stalls go on shouting under their awnings as if nothing had happened. You know your name. You've had it all your life. It's only that it was on the shelf a "
        "moment ago, and now you have to look behind things for it.\n\n"
        "Yasmin al-Habra puts down the pen. She isn't surprised, and that's worse. “The innkeeper this morning,” she says. “Did he have trouble writing you down?” She turns the little brass sign "
        "on her table, so that it says CLOSED. “Somebody has sold it. It'll be in a jar by now, in the House of Weights, and in four days they'll auction it. Whoever owns a name may give orders "
        "to whoever wears it.” Across the street a man with a tray of glass vials has stopped calling his wares, and is listening.",
        ("Ask Yasmin who could have sold it.", "Have a word with the man who's listening.", "Go and look at the House of Weights."),
        ("Yasmin al-Habra, a letter-writer", "Uncle Dov, who sells something in glass vials"),
    ),
    9: FirstScene(
        "afternoon", "The green at Underbough",
        "Bunting, honey cake, a fiddler, and everybody being very nice to one girl. She looks at you over the heads of all of them and rolls her eyes.\n\n"
        "It's five days to midsummer, and on the green at Underbough they have just drawn a black pebble out of a hat. Every twelve years the wood takes one. In return the harvest never fails. "
        "It's all very old and very polite. An elder is dabbing her eyes, and you can see that she has done it before.\n\n"
        "The girl comes straight across the grass with a piece of honey cake in each hand. “Wenna Tarrow,” she says. “Nineteen, baker, doomed. You're the only person here who hasn't told me how "
        "brave I am.” She gives you one of the pieces. “I've packed. I'd like to see them try. But I'd rather not go and see it by myself.” Behind her the fiddler, who can't be a day over "
        "thirty, and hasn't been for as long as anybody remembers, has stopped playing.",
        ("Say that you're coming along.", "Ask the elder who went the last time.", "Ask the fiddler why he has stopped."),
        ("Wenna Tarrow, a baker", "Elder Hesper Lowe", "Tam Fiddler"),
    ),
    16: FirstScene(
        "afternoon", "The wells of Tal Isham",
        "Six flags, six cooks, six fights. A man is selling maps by weight. Far out, something catches the sun, and the whole camp stops talking at once.\n\n"
        "A star fell here once, and the dunes ran like wax. Ever since, there has been a sheet of glass out there as wide as the sky, with a city under it. Once in a lifetime it cracks open. On "
        "the horizon something flashes again, like a mirror that somebody turns over.\n\n"
        "Then everybody runs for the camels. “Nine days,” says a woman who isn't running. “Then it closes, and it doesn't ask who's still inside.” Nefret bint Sahar has buried two husbands and "
        "one map-maker, and she tightens a girth without any hurry. “I have water and camels, and since breakfast I have an empty saddle. Can you dig?” Beside her, in the shade of a camel, "
        "somebody extremely old holds up one finger. “A joke for the road?” says the Joke Seller. “One copper. It's about a door.”",
        ("Take the empty saddle.", "Buy the joke about the door.", "Find out who has the fastest camels."),
        ("Nefret bint Sahar, a caravan leader", "the Joke Seller, extremely old"),
    ),
    10: FirstScene(
        "morning", "The lying-in-state, in Vessmark",
        "They've draped the statues. In the great square of Vessmark two hundred thousand people are making no noise at all.\n\n"
        "King Aldric lies under forty candles. He has left no heir, three families with armies, and a letter. The letter is addressed to you. You never met him.\n\n"
        "“I'm told that it isn't a mistake,” says Chancellor Griet Vandermeer. She has already packed for prison; you can see the bag behind her chair. She hands it over with the seal unbroken, "
        "and watches you read. It's two lines long. You owe nobody here anything. Find out who killed me before they crown him.\n\n"
        "“That makes you Speaker of the Vigil,” she says. “For nine days you may go anywhere, and ask anyone. There's a seal that goes with it.” She puts it into your palm, and closes your "
        "fingers over it. “Three houses would like to have that by tomorrow. I don't know which of them will try first. I would lock my door tonight.”",
        ("Ask the chancellor how the king died.", "Take a close look at the king.", "See who in the hall is watching you."),
        ("Chancellor Griet Vandermeer",),
    ),
    17: FirstScene(
        "morning", "The steps of the Bank of Aurumvex",
        "The paper is thick and creamy, and warm. “Dear Friend,” it begins. The line for the sum has been left long enough for a very large number, and the number has used all of it.\n\n"
        "Forty-one thousand gold pieces. It's for a mule. Your great-grandmother borrowed the money for it from the Bank of Aurumvex, and it seems that there was interest. All of it, says the "
        "letter, within ten days. The signature has scorched the page.\n\n"
        "Every door in Highmint has had one this morning. In the street a man is trying to sell his house, and then his hat. A wedding goes by at a run. On the steps of the bank, in front of "
        "doors that nobody has ever seen shut, sits an elderly clerk with a letter of her own in her lap. “It's correct,” says Odile Marchetti, to you or to nobody. “I've added it up four times. "
        "I've worked in there for forty years. It's all correct, and I don't understand it.”",
        ("Sit down beside her and compare letters.", "Try the doors of the bank.", "Ask her when anybody last saw the owner."),
        ("Odile Marchetti, the bank's oldest clerk",),
    ),
    11: FirstScene(
        "morning", "The bridge of Asterford",
        "The chestnut seller hasn't stopped selling chestnuts. Behind him carts stretch back over the bridge and out of sight.\n\n"
        "There were eleven bridges on the river Aster. This is the eleventh. What took the others is nine days behind the last cart. Everybody who's crossing has seen it, and nobody talks about "
        "it. They ask what the chestnuts cost.\n\n"
        "“You there. You look as if you'd finished something once.” A woman at a school desk in the middle of the road has raised one finger, and the whole bridge has gone quiet. Provost Agnes "
        "Molloy used to be a schoolteacher. “I have four thousand people, nine thousand guests, eighty of the watch, and trees growing out of the walls,” she says. “And a table with too many "
        "empty chairs.” She turns a sheet of paper round, so that you can read it. It's a list: walls, food, scouts, friends, the bridge. “There isn't time for all of it. What are you good at?”",
        ("Tell her what you're good at.", "Ask somebody from the carts what's coming.", "Have a look at the walls."),
        ("Provost Agnes Molloy", "a chestnut seller", "nine thousand people on carts"),
    ),
    20: FirstScene(
        "morning", "Your breakfast table",
        "“Please don't get up,” says the visitor. He has ink on his horns, and has wiped his hooves. He looks round at your breakfast, your boots and your life, and takes out a handkerchief. “I'm "
        "so very sorry for your gain.”\n\n"
        "Then he lays nine forms on the table, between the bread and the jam, and looks at the jam a moment longer than at the rest.\n\n"
        "“Quibble. Notary,” he says. “Duke Ossifrage of the Ninth Toll has departed this existence, which can't happen, and has left everything to you. A house. Nine hundred servants. A toll "
        "road. A vineyard of regrets; it was a good year.” Mister Quibble coughs. “You may decline, of course. Then the estate falls to its creditors, and so does a small charter that comes with "
        "it. It concerns the town where you were born. The whole of it, I'm afraid.” He unscrews his pen and holds it out to you. Outside, in the lane, somebody has stopped in front of the "
        "house, and isn't knocking.",
        ("See who's standing in the lane.", "Offer him the jam, and ask about the charter.", "Read the forms before you touch that pen."),
        ("Mister Quibble, a notary of the Hells", "somebody in the lane who isn't knocking"),
    ),
    12: FirstScene(
        "dawn", "An inn on a hill",
        "It's too heavy for its size, and the teeth move a little when you aren't looking. At sunrise it hums one note, and far off, something hums back.\n\n"
        "You've had the key for one night. The woman who brought it to this inn lies on the bench by the fire with burned hands, and she's furious. “I am not dying,” says Doctor Halima Osei. “I "
        "haven't the time. It's white bronze. It's one of three. It opens a machine that used to set the seasons, until it set fire to the sky.” She gets up on one elbow. “The Empress has the "
        "other two. Don't give it to her. Don't give it to anybody who's polite.”\n\n"
        "Down on the old road there are boots, a great many of them, and they all stop at the same moment. Then somebody knocks at the door of the inn. It's a very polite knock.",
        ("Hide the key, and open the door.", "Get the doctor out by the back.", "Ask her, quickly, where the machine is."),
        ("Doctor Halima Osei, a scholar with burned hands",),
    ),
}  # fmt: skip
