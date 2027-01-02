"""Ten beginnings for a story of one's own, which the game proposes. Each has a first scene, a few people who want something, and what's really
going on; and a handful of things that happen by themselves, one after the other, if nobody does anything about it. The rest is anybody's guess."""

from __future__ import annotations

from dataclasses import dataclass

from dndllm26.game.stories.first_scenes import FirstScene


@dataclass(frozen=True, slots=True)
class Riddle:
    """The question that it's all about, as the quest log has it, and the three steps to the answer."""

    quest: str
    who: str  # is behind it, or has the answer
    what: str
    where: str
    clues: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OpenStory:
    title: str
    setting: str  # word for word as in the frontend's settingIdeas.ts: whoever changes it gets a story that nobody knows
    goal: str  # what the hero is after, to begin with: no secrets
    riddle: Riddle
    first: FirstScene
    truth: str  # only for the GM
    people: tuple[str, ...]  # "Name (a woman) - who; talks like this: “…”"
    places: tuple[str, ...]
    happens: tuple[str, ...]  # one after the other, every few moves
    ends: str


OPEN: tuple[OpenStory, ...] = (
    OpenStory(
        "Eleven Guests and a Snowstorm",
        "The only inn on a mountain pass, snowed in for a week with eleven guests, one locked room and a very good cook.",
        "Find out who sits in number seven.",
        Riddle("Number Seven", "Oriane Pask", "the cook", "the kitchen of the Last Kettle", (
            "The tray outside number seven comes back with small fingerprints in the butter: a child eats up there.", "Three of the guests wear the same little brass kettle on a string, and haven't noticed it on each other.", "The key to number seven hangs in the kitchen, behind the salt, where only Oriane Pask can reach it.")),
        FirstScene(
            "evening", "The Last Kettle, an inn on the pass",
            "“Eleven,” says the innkeeper, and points a ladle at you. “You're eleven. I've eleven keys out, eleven cloaks on the hooks, and last night thirteen plates went back "
            "to the kitchen, licked clean. I can count, you know. It's all I can do. I can't cook.”\n\nHobart Lyle is a long, worried man, and he's talking to you because you came in last, an hour before the pass "
            "closed. Behind him ten people sit at one long table and don't look at each other. The snow has reached the windowsills. The soup is the best that you've ever eaten.\n\n“There's number seven,” he says, lower. “It's locked. It's paid "
            "for, two weeks ahead, and I've never seen who by. This morning there was a tray outside the door, with a note on it: more pepper.”\n\nAbove your heads, in number seven, something heavy is pushed slowly across the floor. Ten spoons stop.",
            ("Go up and knock at number seven.", "Ask who came in before the snow, and who after.", "Take the next tray up to number seven yourself."),
            ("Hobart Lyle, the innkeeper",),
        ),
        "Number seven was rented by the cook, Oriane Pask. Twenty years ago she was the robber Kettle Kate, and the chest in there holds the toll money of ten years, which she has never spent. She wants to send it back and be left alone in her "
        "kitchen. Three of the guests rode with her then, have come for their shares, and don't know each other's faces any more. One guest is a thief-taker. The thirteenth plate belongs to a boy of nine who hides in number seven, "
        "because his uncle, one of the three, would sell him.",
        (
            "Hobart Lyle (a man) - innkeeper, frets, suspects everybody and knows nothing; talks like this: “Eleven keys. Eleven guests. I've started to count the spoons as well.”",
            "Oriane Pask (a woman) - cook, sixty, a master; was Kettle Kate; talks like this: “You finished the turnips. Bad people push the turnips about.”",
            "Sefton Drill (a man) - calls himself a captain, loud; one of the old gang, and impatient; talks like this: “I sleep with one eye open. This one. No. This one.”",
            "Pernel Ashe (a woman) - sells buttons, and has a warrant sewn into her hem; talks like this: “You'd be surprised what people tell somebody who sells buttons.”",
        ),
        ("the long table in the common room", "number seven, locked from the inside", "the cellar with the hams", "the stable, with twelve horses for eleven guests"),
        (
            "Somebody has gone through a guest's saddlebags in the night, and it's the button seller's.",
            "The stable door stands open, and the horses are out in the snow: somebody doesn't want anybody to leave.",
            "The lock of number seven has been scratched with a knife, and the cook serves dinner with a bandaged hand.",
            "A guest is missing at breakfast, and turns up in the cellar, tied to a ham, alive and furious.",
            "The snow stops. Far down on the pass there are lanterns, coming up: the rest of the gang.",
        ),
        "the chest has been sent back, shared or stolen, and the cook is in her kitchen or in irons",
    ),
    OpenStory(
        "The Town That Moves",
        "A town on the backs of six enormous tortoises, which walks all summer and has just stopped, for the first time anybody remembers, in front of a wood.",
        "Find out why the tortoises have stopped.",
        Riddle("Why She Stopped", "Humphrey Hask", "an alderman", "the shut stall in the market square", (
            "There's golden dust on a boy's boots, and it's warm.", "The shut stall in the market square belongs to nobody, and has a new lock, and a cart behind it at night.", "Humphrey Hask has paid for the lock, for the cart and for his coat with the same warm amber.")),
        FirstScene(
            "morning", "Sixbacks, the town on the tortoises",
            "You notice it because the soup doesn't. For as long as you've been in Sixbacks, every bowl in town has had a small tide in it, left, right, left. This morning the soup lies still.\n\nSo does everything. The lamps hang "
            "straight down. People stand in their doorways on all six backs with one hand on the frame, like sailors on a quay, and don't know how to walk. In front of the town is a wood, dark and very old, and the head of the first tortoise, as big as a chapel, has lowered itself to the ground.\n\n"
            "“She's stopped,” says Merrin Tolley, who sits on that head for a living and has run all the way up the neck to say so. She's crying, and doesn't notice it. “Nineteen years I've driven her, and my father before me. She's never stopped. You're from outside. You've seen things that stand still. What do they do?”",
            ("Climb down the neck and look her in the eye.", "Ask Merrin what was different yesterday.", "Walk to the edge of the wood."),
            ("Merrin Tolley, who drives the first tortoise",),
        ),
        "Somebody is digging under the market of the first tortoise: shell amber, worth its weight in gold, and it goes down to the quick. She's in pain, and has walked to the wood where she hatched, because the gray moss there heals. Alderman Humphrey Hask "
        "pays the diggers and wants the council to drive her on with fire. If the moss is packed into the wound, she'll walk again. If they burn her, all six will lie down and roll.",
        (
            "Merrin Tolley (a woman) - drives the first tortoise and has never told anybody that she talks back; talks like this: “She doesn't say words. She sort of leans at me.”",
            "Humphrey Hask (a man) - alderman, in a very new coat, in a hurry; talks like this: “A town that stands still is a village. I didn't buy this coat for a village.”",
            "Old Wynn Carrow (a woman) - keeps the clinic for knees and ankles, and has found amber dust on a boy's boots; talks like this: “Sea legs, I can fix. This is a land leg. I've no salve for land.”",
            "The Keeper of the Wood (neither man nor woman) - something with antlers and a lantern, and not much patience for houses; talks like this: “It took you long enough to bring her home.”",
        ),
        ("the head of the first tortoise, with its little bench", "the market square, where one stall is always shut", "the rope bridges between the backs", "the wood, and the gray moss in the middle of it"),
        (
            "A shudder goes through the first back, and the clock falls off the town hall.",
            "The second tortoise lies down as well, and the bridge between them hangs slack.",
            "The council votes, by one voice, to light fires behind her at dusk.",
            "A digger is carried out of the shut stall with both hands burned: what's down there is warm, and it beats.",
            "All six heads turn toward the wood, and something with a lantern comes out to meet them.",
        ),
        "the town walks again, or has come to live in front of a wood for good, or lies on its side",
    ),
    OpenStory(
        "Second-Hand Gods",
        "A market city where forgotten gods are sold by the crate: cheap, lonely and mostly harmless, until somebody starts buying them all.",
        "Find out who buys up the small gods, and what for.",
        Riddle("Company", "Maurice Farrow", "the buyer of a god whom nobody remembers", "the shut-up temple on Candle Hill", (
            "The carts go up Candle Hill full and come down empty, with the crates folded.", "Every time a god is carried into the temple, somebody in the city forgets a word.", "Maurice Farrow can't say his own master's name, and weeps when he's asked.")),
        FirstScene(
            "morning", "Halo Lane, where the gods are sold",
            "“That one does left-hand gloves,” says the woman behind the stall. “Finding them, I mean. That one's hail, but only on Tuesdays. And the little one's for people who have said goodbye and then walk off in the same direction. Two silver, and I'll throw in the crate.”\n\n"
            "The little one looks at you through the slats. It's as tall as a teapot, and has a halo that has been mended with wire. The stall is called Trudie Backhouse, Gods Bought and Sold, and so is the woman. It's half empty. So is every stall in Halo Lane.\n\n“I shouldn't even offer you that one,” she says. “There's a gentleman has "
            "been buying them all. By the cartload. Doesn't haggle. Doesn't ask what they do.” She wipes her hands, though they aren't dirty. “I asked him what he wants with them. And he said: company.”\n\nBehind her, in the crate, a very small voice says: “Please don't let him.”",
            ("Ask the little god what it's afraid of.", "Buy the little god for two silver.", "Ask where the carts go."),
            ("Trudie Backhouse, who sells gods", "The little god of awkward goodbyes"),
        ),
        "The buyer, Maurice Farrow, serves a god who is being forgotten as well, and who was once a great one: the Lord of the Last Word. He eats the small ones, because each has a handful of people left who believe in it. With three hundred of them in him he'll be strong enough to be believed in by force. The "
        "small gods can't fight, but what each of them does, it does without fail, and together that's a great deal. He can be starved by anybody who makes people remember the little ones.",
        (
            "Trudie Backhouse (a woman) - dealer in gods, brisk, soft underneath; has kept the one that looks after lost children under the counter for years; talks like this: “I don't sell to anybody who asks whether they bite.”",
            "The little god of awkward goodbyes (neither man nor woman) - as tall as a teapot, formal, easily embarrassed; talks like this: “Well. It was very nice to. Oh. You're going that way too.”",
            "Maurice Farrow (a man) - buys for his master, sad, polite, never haggles; talks like this: “I'll take them all. No, no crate. They won't be needing it.”",
            "Sergeant Ida Moyle (a woman) - of the market watch, doesn't believe in anything and is followed about by a god of second thoughts; talks like this: “There's no law about gods. There's one about crates.”",
        ),
        ("Halo Lane and its half-empty stalls", "the auction barn, on Thursdays", "the shut-up temple on Candle Hill, where the carts go in", "the pond where old gods are set free, at night, by people who can't bear it"),
        (
            "Nobody in the city can find a left-hand glove any more, and nobody remembers that there was somebody for that.",
            "The last stall but one in Halo Lane is bought up, with the shelves.",
            "It's Tuesday, and it doesn't hail; an old farmer sits down in the street and can't say what he misses.",
            "A bell rings on Candle Hill that has been cracked for two hundred years, and people begin to walk toward it.",
            "Everybody in the market says the same sentence at the same time, and nobody notices.",
        ),
        "the temple on the hill is empty, or full, or there's one god in the city and nobody else has anything to say",
    ),
    OpenStory(
        "Low Tide",
        "A fishing village whose harbor empties once a year down to the doors of an older village, and this year the doors are open.",
        "Find out who has opened the doors of Understrand.",
        Riddle("The Lamp in the Window", "Tamsin Penrose", "the girl who keeps the lamps", "the house with the lamp, in Understrand", (
            "The footprints on the green stairs are a child's, and they only lead down.", "The reeve has burned half of an old contract, and the other half says: and one to keep the lamps.", "The knot on the railing down there was tied this morning, just as Jago Penrose once taught it to his sister.")),
        FirstScene(
            "dawn", "The quay of Overstrand",
            "The sea has gone out, as it does once a year, and it has gone a long way. Where the harbor was there are stairs, green and dripping, and at the bottom of the stairs there's a street.\n\nEverybody in Overstrand knows the street. They come down to the quay with "
            "hot cider, and look at the roofs of Understrand, and go home before the tide does. The doors down there are shut. They've always been shut.\n\n“Count them for me,” says the old man next to you. He's Jago Penrose, the harbor pilot, and his cup is shaking. “My eyes aren't what they were. "
            "The blue one. And the one by the pump. And the chapel.”\n\nThey're open. All down the street, every door is standing wide open, and in one of the houses somebody has lit a lamp.\n\n“Six hours,” says Jago Penrose. “Then it all comes back. My sister went down those stairs when she was twelve. That's her window.”",
            ("Go down the green stairs.", "Ask Jago about his sister.", "Ask who's missing this morning."),
            ("Jago Penrose, the harbor pilot",),
        ),
        "The two villages made a bargain when the sea rose: one goes under and keeps the fish coming, the other stays dry and sends somebody down once in a lifetime to keep the lamps. Nobody has been sent for sixty years, and the lamp-keeper, Jago's sister Tamsin, still twelve, is tired. The doors are open because she's looking "
        "for somebody to take over. Whoever lights a lamp down there stays. If nobody does, the two villages change places with the tide.",
        (
            "Jago Penrose (a man) - harbor pilot, seventy-two, has watched one window for sixty years; talks like this: “I taught her that knot. It's still on the railing.”",
            "Tamsin Penrose (a woman) - twelve for sixty years, keeps the lamps, lonely, no fool; talks like this: “You're dry. Would you like to sit down? You mustn't touch the lamp, though. Unless you'd like to.”",
            "Reeve Morwen Stacey (a woman) - leads Overstrand, has found the old contract and burned half of it; talks like this: “It's a tide. It's only a tide. Everybody go home and shut the door.”",
            "Davy Coombe (a man) - nineteen, in debt, has gone down with a sack to see what the drowned left behind; talks like this: “It's not stealing if they've been dead since my gran was born.”",
        ),
        ("the green stairs", "the street of Understrand, with its pump", "the chapel, where the bell hangs upside down in the water of its own floor", "the reeve's house, and the half-burned paper"),
        (
            "A second lamp is lit down there, and a boy from Overstrand doesn't answer when he's called.",
            "In Overstrand every well tastes of salt.",
            "People come out of the doors of Understrand and look up at the quay, with hot cider in their hands.",
            "The line of white far out is the sea, and it has turned, an hour early.",
            "The quay of Overstrand is wet, and its doors won't shut.",
        ),
        "somebody keeps the lamps, or the bargain is broken and both villages are on the same side of the water",
    ),
    OpenStory(
        "The Examination",
        "A university of magic in its last week of exams; the dean is missing, the library has barricaded itself, and the hero is on the list of students.",
        "Find the dean before the examinations are over.",
        Riddle("The Missing Dean", "Honor Blackwood", "the dean, who is holding a door shut", "the stair under the chapel", (
            "The kettle in the dean's rooms has boiled dry; her boots are gone, and her hat is still there.", "The last question on the paper isn't in the dean's hand, and its ink is still wet.", "Under the altar of the chapel a stair goes down, and somebody down there is counting out loud.")),
        FirstScene(
            "morning", "The gatehouse of Saint Osyth's College",
            "“You're late,” says the porter, and pushes a black gown across the counter. “Final examinations, third year. You've missed Monday.”\n\nYou've never been here before in your life. But there's your name on the list, in a neat brown hand, between a Miss Fanshawe and a Mister Gorse. It says "
            "that you've been here for three years, that you owe the kitchen four silver, and that you're promising.\n\nThe porter is called Ebenezer Stubbs, and he looks over his spectacles, and then over his shoulder. “I'll tell you what I told the others, only there weren't any others. The dean hasn't come down since Sunday. The library has put all its tables against the "
            "door, and throws dictionaries. And the list was written yesterday evening. I know, because I was sitting here, and it wrote itself.”\n\nSomewhere a bell rings. All along the cloister, doors open, and two hundred pale people in black gowns begin to walk in the same direction.",
            ("Put the gown on and walk with them.", "Go and talk to the library.", "Ask to see the dean's rooms."),
            ("Ebenezer Stubbs, the porter",),
        ),
        "The dean, Honor Blackwood, set an examination question that can't be answered without waking what it asks about: “Describe the thing beneath the chapel.” On Sunday she saw that the question had written itself, and went down to stop it. She's down there, holding a door shut. She put the hero on the list with the last of her ink, because "
        "the hero is somebody who hasn't read anything about it. The library knows, and won't let anybody look it up. Every student who begins to write an answer makes it more awake.",
        (
            "Ebenezer Stubbs (a man) - porter, forty years at the gate, the only one who reads the lists; talks like this: “You owe the kitchen four silver. I don't care that you weren't here. It's on the list.”",
            "The Library (neither man nor woman) - old, cross, frightened, speaks by opening books at a page; talks like this: “NO. See also: never, not on any account, and dictionaries, falling.”",
            "Augusta Fanshawe (a woman) - best of her year, hasn't slept, has begun to write in her sleep; talks like this: “I know it. I know I know it. It's on the tip of somebody's tongue.”",
            "Doctor Erasmus Cole (a man) - chief examiner, can't bear a question without an answer; talks like this: “You may begin. You may not stop.”",
        ),
        ("the examination hall, two hundred desks", "the library behind its barricade", "the dean's rooms, with the kettle boiled dry", "the chapel, and the stair under it"),
        (
            "A student gets up, puts down the pen, and says something in a voice that isn't theirs.",
            "The ink in every inkwell creeps a little way up the glass, toward the chapel.",
            "Thirty students have handed in the same answer, word for word, and none of them can read it.",
            "The library throws out one book, hard, at the hero: it's the dean's diary, open at Sunday.",
            "The floor of the chapel sounds hollow, and then it doesn't.",
        ),
        "the question has been struck out, or answered, or the dean is back in her rooms and the hero has a degree",
    ),
    OpenStory(
        "Nine Chimneys",
        "A great house in the hills that the hero has just inherited from nobody they knew, with nine chimneys, eight fireplaces and a staff who won't say how long they've been there.",
        "Find out what burns in the ninth chimney.",
        Riddle("The Ninth Chimney", "Josceline Amory", "the first owner of the house", "the room without a door", (
            "What falls out of the ninth chimney is burned paper, and on one scrap there's a date from last week.", "From outside there are twelve windows on the top floor, and from inside there are eleven.", "Mrs. Amory lays a ninth place every evening, and carries the plate up to a blank wall.")),
        FirstScene(
            "evening", "The front steps of Ninechimneys",
            "They're standing in a row on the steps to welcome you: a housekeeper, a butler, two maids, a gardener and a boy with a goose. Not one of them has a shadow worth mentioning, but the light is going.\n\n“Ninechimneys,” says the housekeeper. “We kept your room aired. "
            "I'm Mrs. Amory. You'll have questions, and we've agreed which ones we'll answer.”\n\nThe lawyer's letter said that it was a great-uncle. You haven't got a great-uncle. You count the chimneys, because the name asks for it, and there are nine, and smoke comes out of every one.\n\n“There are eight fireplaces,” says Mrs. Amory, who has watched you counting. “We don't "
            "mention it at table.” She holds out a ring with a great many keys on it, and her hand is as cold as the keys. “Dinner is at eight. Your predecessor took it in the library. He isn't to be disturbed.”\n\nThe boy's goose looks up at the ninth chimney and hisses.",
            ("Ask which questions they've agreed to answer.", "Walk round the house and find the ninth chimney.", "Ask who is in the library."),
            ("Mrs. Amory, the housekeeper",),
        ),
        "The house takes in people who have nowhere to go, and keeps them, for as long as they like, which has turned out to be for ever. The staff died there long ago, and stay out of loyalty. The ninth chimney belongs to a room without a door, where the first owner, Josceline Amory, keeps a fire burning with letters: every will, deed and letter that "
        "would let somebody leave. The hero's name was picked out of a parish book, because the fire is running out of paper. Whoever reads the last letter aloud can send everybody home, and the house as well.",
        (
            "Mrs. Amory (a woman) - housekeeper, exact, kind in small things, was married to the one in the ninth room; talks like this: “That's the third question. We had agreed on two.”",
            "Pringle (a man) - butler, mournful, can't leave the ground floor; talks like this: “The previous owner also asked for an egg. One doesn't like to draw conclusions.”",
            "Kit (a man) - the boy with the goose, ten, has been ten for some time; talks like this: “She only hisses at liars and the chimney.”",
            "Josceline Amory (a man) - in the room without a door, charming through the wall, terrified of being left; talks like this: “Stay for dinner. Everybody has always stayed for dinner.”",
        ),
        ("the library, with somebody in the armchair", "the kitchen, the only warm room", "the attic, where the ninth flue goes through", "the garden of small stones, with the names of the staff"),
        (
            "The letter from the lawyer is missing from the hero's pack, and the ninth chimney smokes more than before.",
            "The front door opens on the back garden.",
            "Somebody has laid out a uniform on the hero's bed, in the right size.",
            "The goose is gone, and the boy has begun to forget that there was one.",
            "There are six on the steps to welcome you, and a seventh place in the row, with the hero's name chalked on the stone.",
        ),
        "the fire in the ninth room is out, or the hero has the keys for good, or the steps are empty and the goose is free",
    ),
    OpenStory(
        "The Longest Market",
        "A road a hundred miles long with a stall on every yard of it, one law for each mile, and a caravan that has to reach the far end before the new moon.",
        "Bring the box to the far end before the new moon.",
        Riddle("Somebody Else's Law", "Murdo Galloway", "the master of the next caravan", "the Galloways' caravan", (
            "The stallholders of three miles have all been paid in the same new coins.", "The whistler's list has each of the caravan's stops on it, with a law beside it.", "The Galloways have a box as well, and what coughs in it can say only one sentence.")),
        FirstScene(
            "morning", "The first mile of the Hundred Mile Market",
            "“First mile, no whistling,” says the woman on the lead camel, and hands you a list as long as your arm. “Second mile, hats off to cats. Third mile, everything you drop belongs to whoever sees it. Have you dropped anything? Good. You're hired.”\n\n"
            "In front of you the road goes off between two walls of stalls until it's a thread. It smells of saffron, wet dog, hot iron and somebody's wedding. Dame Rosalba Quint has done it eleven times, with one arm for the last four, and she has never been late.\n\n“Ninety-nine miles to go and "
            "nine days to the new moon,” she says. “We carry one box. It doesn't get opened, it doesn't get sold, and if it asks you something, be polite. Three other caravans want to be there first.”\n\nFrom the box on the second camel comes a small cough. Across the road a man with a list of his own looks at you, and begins, quite deliberately, to whistle.",
            ("Find out what the whistler wants.", "Read the whole list of laws.", "Say good morning to the box."),
            ("Dame Rosalba Quint, who leads the caravan",),
        ),
        "In the box sits the Market's own Judge, Osbert Tinnick, one foot tall and very old. On the night of the new moon he says the law for the next year at the far end, all hundred of them, or there's no law at all and the strongest take the road. The Brothers Galloway, in the next caravan, have a judge of their own, who'll say just one: everything "
        "belongs to the Galloways. They can't touch the caravan, but they can make it break the law of some mile, and then it's stopped there until the fine is paid.",
        (
            "Rosalba Quint (a woman) - caravan leader, one arm, dry, never late; talks like this: “Mile nine, they'll offer you soup. Mile ten, you'll know why.”",
            "Osbert Tinnick (a man) - the Judge in the box, a foot tall, pedantic, seasick on camels; talks like this: “That's an interesting breach of the forty-first. Don't stop. I'm enjoying it.”",
            "Murdo Galloway (a man) - of the next caravan, friendly, whistles, has a list of everything that's forbidden; talks like this: “Dropped something, friend? No? Are you sure? It's a lovely mile for it.”",
            "Zuleika Fenn (a woman) - ten, has a stall with one thing on it, at mile thirty, and knows each short cut; talks like this: “It's not for sale. It's so that I've got a stall.”",
        ),
        ("the mile of cats", "the mile where nobody may say no", "the bridge at mile fifty, with its toll in riddles", "the far end, an empty square with a stool in it"),
        (
            "The caravan is fined on a mile where it's forbidden to be fined, and nobody knows what to do.",
            "One of the camels is found wearing somebody else's brand.",
            "The box is gone from the second camel, and the lid lies in the road.",
            "The Galloways' caravan goes by at night, with its wheels wrapped in cloth.",
            "The moon is a thread. Behind the caravan the stalls are being taken down, and nobody has said why.",
        ),
        "the law has been said for another year, by one judge or the other, or nobody has said it",
    ),
    OpenStory(
        "What the Miners Woke",
        "A mining town that lives from a mine that was closed for a reason; the company has opened it again, and the lamps down there are burning the wrong color.",
        "Find out who carries the green lamps.",
        Riddle("The Twenty-Seventh Man", "Edgar Crewe-Smith", "the company's director", "the company office", (
            "The green lamps have numbers on them that were struck off ninety years ago.", "Behind the new wall there's a hall with beds of crystal, and three of them are empty.", "The paperweight on the director's desk has hands, folded, under the crystal.")),
        FirstScene(
            "evening", "The pithead of Coldharbor Deep",
            "The evening shift comes up, and the whole of Coldharbor stands at the pithead to count it. Twenty-six went down. “Twenty-four,” says a woman in a leather apron, to nobody. “Twenty-five. Twenty-six.” And then the cage comes up once more, and she says: “Twenty-seven.”\n\n"
            "He has a lamp like the others, and a black face like the others. His lamp burns green. He nods to you, and goes off up the hill with the rest of them, and at the corner he isn't there.\n\n“That's the third night,” says the woman. She's Hedda Strand, and she makes the lamps. “A lamp "
            "burns yellow. It burns blue when there's gas. I've made four thousand of them, and I couldn't make you a green one. The company says that it's the oil.” She looks down the shaft, where it's dark, and not quite dark enough. “My grandfather was on the crew that shut this pit. He'd never say why. He only said: we said sorry, and we meant it.”",
            ("Go after the twenty-seventh man.", "Ask to see one of the green lamps.", "Ask who was on that crew and is still alive."),
            ("Hedda Strand, who makes the lamps",),
        ),
        "Ninety years ago the miners broke into a hall where the deep folk bury their dead in crystal, and carried off three of them as ore. They brought them back, said sorry, and shut the pit. The company has dug through the wall again and already sold the first load. The green lamps are the dead miners of the old crew, who come up to warn their own. The deep "
        "folk will come as well, on the seventh night, and they won't be warning anybody. What was taken stands in the director's office, as a paperweight, and in two crates at the station.",
        (
            "Hedda Strand (a woman) - lampmaker, fifty, steady, doesn't like things that she can't make; talks like this: “It isn't the oil. I make the oil.”",
            "Director Edgar Crewe-Smith (a man) - for the company, tidy, frightened of the shareholders and of nothing else; talks like this: “We've had green on the books as a fault. It'll be yellow by the end of the quarter.”",
            "Old Bevan Rudge (a man) - ninety-six, the last of the crew that shut the pit, was six then and carried the water; talks like this: “We put them back. We put their hands the way they'd been. I held the lamp.”",
            "The one in green light (neither man nor woman) - of the deep folk, slow, courteous, grieving; talks like this: “You. Have. My. Mother. On. Your. Desk.”",
        ),
        ("the cage and the first gallery", "the new wall, with a hole in it", "the company office, and what stands on the desk", "the railway shed, with two crates addressed to the capital"),
        (
            "Twenty-eight come up, and then twenty-nine.",
            "Every lamp in town goes green for as long as it takes to say a name, and each house hears another one.",
            "The company sends the night shift down all the same, with a bonus.",
            "The cage comes up empty, and then there's knocking on the rope.",
            "It's the seventh night. In the main street the paving stones are being pushed up from below, politely, one by one.",
        ),
        "the dead lie where they lay, or the pit has been shut with somebody in it, or the town has moved away in one night",
    ),
    OpenStory(
        "Two Towns and a Road",
        "A forest road between two towns that haven't spoken in thirty years, and the one inn in the middle where both of them send their letters.",
        "Find out who writes the letters, before Sunday.",
        Riddle("The Third Hand", "Cornelius Tarn", "a timber merchant", "Cornelius Tarn's room at the Halfway House", (
            "The letters were sewn up again with the kind of thread that's used for the tags on logs.", "Somebody has measured the oaks along the road, and chalked a price on each.", "Cornelius Tarn writes his bills with the same long tail on the letter g.")),
        FirstScene(
            "evening", "The Halfway House, on the forest road",
            "There are two doors to the Halfway House, and a white line painted across the floor between them. It goes over the bar. It goes over a sleeping dog.\n\n“Harrowgate drinks on the left, Mosswater on the right,” says the innkeeper, and puts you down on a stool "
            "that stands exactly in the middle. “You're neither, thank heaven. Can you ride?”\n\nHer name is Ottoline Garnet. On the bar in front of her are two bags of letters, sealed, and they've both been slit open with something very sharp, and sewn up again, very neatly.\n\n“They don't speak. They write. "
            "Each to the other, by way of me, for thirty years, and never a friendly word,” she says. “I don't read them. But yesterday both towns got a letter which says that the other one will attack on Sunday. In the same hand. And it's nobody's hand that I know, and I know everybody's.”\n\nOn the left, a man gets up. On the right, a man gets up. The dog moves over.",
            ("Get between the two men.", "Look at the two letters side by side.", "Ask what happened thirty years ago."),
            ("Ottoline Garnet, who keeps the Halfway House",),
        ),
        "Thirty years ago the two towns' children, Ellis Harrow and Juniper Moss, ran away together, and each town believes that the other murdered its own. They live. They keep the charcoal burners' camp, an hour off the road, have four children, and never dared to come back. The letters are forged by Cornelius Tarn, a timber "
        "merchant: with both towns burned, nobody would own the forest. Ottoline has known for thirty years where the two are, and has never told, because she promised.",
        (
            "Ottoline Garnet (a woman) - innkeeper on the line, fair to a fault, keeps a secret badly and for a long time; talks like this: “I've never read a letter. I've sometimes dropped one, and it fell open.”",
            "Mayor Bartram Harrow (a man) - of Harrowgate, lost a son, has been angry ever since because the other thing is worse; talks like this: “You may tell them that we'll be there on Sunday. And that they still owe us a ladder.”",
            "Mayor Beatrix Moss (a woman) - of Mosswater, lost a daughter, writes the better letters; talks like this: “Dear Sir. I put “dear” because I was brought up. Not because you are.”",
            "Cornelius Tarn (a man) - timber merchant, generous, buys drinks on both sides of the line; talks like this: “A tragedy. A tragedy. And all that lovely oak standing about.”",
        ),
        ("the taproom with its white line", "Harrowgate, behind a new palisade", "Mosswater, which is sharpening its scythes", "the charcoal burners' camp, where the two of them live"),
        (
            "Somebody has felled a tree across the road, from the Harrowgate side, or so that it looks like it.",
            "A barn burns in Mosswater, and a Harrowgate hat lies beside it.",
            "The Halfway House is asked, by both, to choose a side by nightfall.",
            "A girl of fifteen comes in by the kitchen door, and has Mayor Harrow's nose and Mayor Moss's temper.",
            "It's Sunday. Two columns of torches are coming down the road, toward each other, and toward the inn.",
        ),
        "the two towns have spoken to each other, in whatever words, or there's only one of them left",
    ),
    OpenStory(
        "The Understudy",
        "A traveling theater on its way to play before a king, whose lead actor was a spy; now somebody has to play the part, on the stage and off it.",
        "Play the part before the king, and live through the fifth act.",
        Riddle("Seven Names", "Mister Tibbet", "the prompter", "the prompter's box", (
            "The paper crown is lined with a list: six names, and a seventh that somebody has cut out.", "The swords for the fifth act have been to a real smith, and came back in another case.", "The line that was changed stands in the prompter's book in fresh ink, and the seventh name was written with the same pen.")),
        FirstScene(
            "morning", "The wagons of Pomfret's Players",
            "“You've the shoulders for it,” says the man with the tape measure, walking round you. “We'll take it in at the waist. Say something. Say: alas.”\n\nYou've only stopped to ask the way. Four painted wagons stand at the roadside, a donkey is eating the third act, and eight people in half a costume each are looking at you as if you were the last boat.\n\n"
            "“Our Valentine has been arrested,” says Hercules Pomfret, who owns the wagons. “At breakfast. The greatest Prince Amadis of his generation, and it turns out that he was a spy. In four days we play before the king. If there's no Amadis, there's no play, and if there's no play, he'll want to know why.”\n\nHe puts a paper crown on your head, and steps back, and sighs with "
            "happiness. Then a young woman in a beard leans in close to straighten it. “They didn't get what he was carrying,” she says, very low. “It's sewn into the crown. Don't look up. There's somebody on the hill with a spyglass.”",
            ("Say “alas”, and mean it.", "Ask the one in the beard who Valentine was working for.", "Keep the crown on and look for the spyglass."),
            ("Hercules Pomfret, who owns the theater", "Bianca Lisle, who plays the villains"),
        ),
        "Valentine Dray spied for the king's own sister, Princess Theodora. In the crown is a list of seven people who mean to kill the king during the fifth act, with real swords, when everybody's applauding. One of the seven is in the company: the prompter, Mister Tibbet, who has sat in the box for twenty years and "
        "has never been noticed. The king knows that there's a spy in the theater and believes that it's the spy who wants to kill him.",
        (
            "Hercules Pomfret (a man) - owner, director, every king over fifty; brave only in verse; talks like this: “Dreadful. Again. With the arm.”",
            "Bianca Lisle (a woman) - plays the villains, in a beard, was Valentine's only friend; talks like this: “I've poisoned four hundred people and never missed a cue. Trust me.”",
            "Mister Tibbet (a man) - prompter, gray, soft, knows everybody's lines, and is one of the seven; talks like this: “You say “farewell” there. You always say “farewell” there.”",
            "King Leopold (a man) - loves the theater, cries at the wrong places, trusts nobody; talks like this: “Is that the real one? The last one was taller. Do the bit with the crown.”",
        ),
        ("the wagons on the road", "the stage in the palace courtyard, with its trapdoor", "the box where the prompter sits", "the tower where Valentine is being asked questions"),
        (
            "The costume for the fifth act has come back from the mending with a slit over the heart.",
            "Riders with the king's badge search the wagons, and count the actors, and count them again.",
            "Somebody has changed one line in the hero's part, and only the prompter's copy still has the old one.",
            "A note lies in the paper crown's box: “We know that you can't act. Can you die?”",
            "The king has sent for the swords, to look at them. They come back, seven of them, and they're sharp.",
        ),
        "the curtain has come down on the fifth act, and the king is clapping, or isn't",
    ),
)  # fmt: skip
BY_SETTING = {" ".join(one.setting.casefold().split()): one for one in OPEN}


def open_story(setting: str) -> OpenStory | None:
    return BY_SETTING.get(" ".join(setting.casefold().split()))
