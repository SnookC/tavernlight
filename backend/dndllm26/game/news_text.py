"""What stands in a town's own news sheet, beside what the hero has done. Nobody has to read it, and everybody does."""

from __future__ import annotations

NAMES = (
    "Lantern",
    "Courier",
    "Bell",
    "Weathercock",
    "Candle",
    "Crier",
    "Kettle",
    "Owl",
    "Gatepost",
    "Chimney",
)

MOTTOES = (
    "All the news, and some of it twice",
    "Printed on both sides",
    "We heard it from somebody who was there",
    "Established before the fire, and again after it",
    "Nobody has sued us yet this year",
    "The truth, as far as it would fit",
    "Also good for wrapping fish",
    "If you can read this, tell your neighbor",
    "Read by the mayor, who denies it",
    "Two coppers, and worth one of them",
)

# What happens in any town, whether anybody saves it or not.
GENERAL: tuple[tuple[str, str], ...] = (
    ("TOWN CLOCK RIGHT AGAIN", "On Tuesday, for about a minute, the town clock showed the right time. Those who saw it are still talking about it. The clockmaker says that it was not his doing."),
    ("COUNCIL TO DECIDE", "The council met for six hours and has decided to decide. The matter itself could not be learned, since by then nobody was sure."),
    ("GOOSE AT LARGE", "A goose has taken the bridge. It lets carts through, but not people on foot. The watch has been, and has come back by another road."),
    ("LARGEST TURNIP", "Goodman Arkle's turnip is now larger than his dog. The dog has been moved to other quarters."),
    ("WELL SPEAKS", "The well behind the tannery has spoken. It said “no.” Nobody can remember having asked it anything."),
    ("TWINS", "The widow Teasel's hen has laid an egg with an egg in it. Scholars have been sent for, and a bigger pan."),
    ("SINGER RETURNS, IS FORGIVEN", "Alban Loy, who left in the middle of a verse eleven years ago, came in on Friday and finished it. There was not a dry eye, though there were several sore ones."),
    ("BREAD UP AGAIN", "A loaf costs a copper more than it did. The bakers blame the millers, the millers blame the mice, and the mice could not be reached."),
    ("ROOF GONE", "The wind has taken the roof off the grain hall, and set it down on the school. Lessons go on in the cellar, and nobody's been so warm in years."),
    ("NO GHOST AT THE OLD MILL", "There's no ghost at the old mill, says the miller, in a very high voice, from his sister's house."),
    ("RECORD BROKEN", "Little Hob Tansley has stood on one leg since Sunday. He won't say why. His mother says that it's the quietest week she has had."),
    ("WEDDING POSTPONED", "The groom was there, the bride was there and the priest was there, but each of them in a different church."),
    ("MYSTERY SMELL", "It's not the tannery, says the tannery."),
    ("LOST SWORD FOUND", "The sword that fell into the river in our grandfathers' day has been pulled out with a fishhook. It has been fined for littering."),
    ("WATCHMAN HONORED", "Corporal Dunstable has been on his feet for thirty years. He was given a chair."),
    ("FISH RAIN", "It rained fish on the upper market. They were small, and already dead, and cost less than usual."),
    ("SCHOLAR DISAPPOINTED", "A scholar from the university has measured the standing stones and says that they mean nothing at all. The stones have been seen to lean since."),
    ("STREET RENAMED", "Gallows Lane is called Rose Lane from today. The gallows have been asked to keep quiet about it."),
    ("PIG WINS", "For the first time, the race on Market Day wasn't won by a horse. There's been a complaint, by the horse."),
    ("BELL RINGS BY ITSELF", "The chapel bell rang at midnight without anybody on the rope. The sexton climbed up, found nothing, and has asked for the day shift."),
    ("TAX MAN TAKES NOTHING", "The tax man has left without taking anything. It's feared that he'll be back with a cart."),
    ("DUEL AT DAWN", "Two gentlemen met at dawn behind the brewery. Both missed. So did the third, whom nobody had invited."),
    ("TOWN WALL LEANS", "The north wall leans a little more than it did. One can now walk up it, says a boy, who has."),
    ("PAINTING FINISHED", "After nineteen years the mayor's portrait is finished. It shows the mayor before last."),
    ("CAT ELECTED", "By a mistake in the count, the butcher's cat has been on the council since the spring. It's said to be one of the better ones."),
    ("STRANGE LIGHTS", "Lights were seen over the marsh: two green ones, and one that waved."),
    ("LIBRARY FINE PAID", "A book has come back to the library after a hundred and four years, by itself, and walked to its shelf. The fine has been waived."),
    ("LAST WOLF SEEN", "The last wolf of these woods was seen again on Thursday, with five others."),
)  # fmt: skip

NOTICES: tuple[str, ...] = (
    "LOST: one left boot, brown, with a foot's worth of sentimental value. The right one is willing to pay.",
    "FOUND: a wooden leg, outside the Three Cups. Whoever lost it can't have gone far.",
    "TO LET: a dry cellar. Was dry. Ask for the price now.",
    "FOR SALE: a bed, hardly slept in. Reasons given on request, by daylight.",
    "WANTED: a cook who can cook. The last one could do other things.",
    "FOR SALE: cradle, sword. Or will swap for two cradles.",
    "My wife Bessamy has left my bed and board. She has also taken the bed. I want the bed back.",
    "To the gentleman who walked through our window on Saturday: your hat is here, and so is the bill.",
    "LESSONS in courtly speech. Very reasonable. No spitting.",
    "FOR SALE: one donkey. Honest. He's the only honest one in this yard.",
    "The Society for Early Rising meets at noon.",
    "WANTED: witness to the accident at the corn bridge. Or to any accident. I'm short of stories.",
    "TO WHOEVER TAKES THE MILK: it's the cat's, and she knows who you are.",
    "FOR SALE: a map to a treasure. I've been. It's a nice walk.",
    "Teeth pulled. Teeth put back. Ask at the smithy.",
    "WANTED: a second for a duel, and possibly a third.",
    "LOST: a small dragon, blue. Answers to Button. Don't stand in front of him.",
    "The apothecary regrets last week's cough mixture, and asks everybody to sit down until Thursday.",
    "FOR SALE: armor, slightly holed. One careful owner, and one not careful enough.",
    "To the lady in green at the fountain: I was the one who fell in.",
    "WANTED: somebody tall, for one evening, no questions.",
    "FOUND: a purse with eleven silver. The owner may have the purse.",
    "Fortunes told. You knew that we'd say that.",
    "FOR SALE: a wardrobe with a draft in it that smells of snow. Too big for the house.",
    "The choir needs a bass. It has needed one for some time. You'd hear it if you came.",
    "WANTED: a husband, or a good sharp axe. Widow Crabbe, Mill Lane.",
    "LOST: my way. If anybody finds it, I'm at the Ferryman.",
    "Will the person who borrowed our ladder please come down.",
    "TO LET: a room with a view, of the other room.",
    "Ghosts laid, chimneys swept. Two for the price of one on Fridays.",
    "FOR SALE: eleven cats. Yesterday it was nine. Hurry.",
    "The bathhouse is closed for cleaning. It came as a surprise to us as well.",
    "WANTED: a boy to hold a horse. The horse has opinions.",
    "To my brother Wat: come home, all is forgiven, except the business with the cheese.",
    "FOR SALE: my late uncle's collection of spoons. He'd have wanted it. He'd have wanted none of it, to be honest.",
    "Whoever has our scarecrow: the crows have been asking.",
    "SILENCE, bottled. A dozen for a silver. Don't shake.",
    "LOST at cards: one farm, one cow, my good name. I'd like to have the cow back.",
    "WANTED: an honest lawyer, for an exhibition.",
    "The Blind Mule has changed hands. It's under the old management again, which won it back.",
    "FOR SALE: a lute. Will pay whoever takes it from my son.",
    "TO THE THIEF who was on our roof: third tile from the left is loose. Mind yourself.",
    "FOUND: a baby, in very good condition, on the temple steps. Has been given soup, and a name.",
    "The smith is well again, thank you, and will take no more bets.",
    "WANTED: somebody to taste mushrooms.",
    "POST FOR THE BACK VALLEYS goes out on Wednesdays, if the mule agrees.",
    "To settle a bet: is a whale a fish? Answers to the Three Cups, please, with witnesses.",
    "FOR SALE: one magic ring. I can't say what it does, as I can't see where I've put it.",
    "LOST: one shadow, mine, near the crossroads. I've had to stay in since.",
    "Mother Bundle's pies are not and have never been made of that.",
)  # fmt: skip

LETTERS: tuple[tuple[str, str], ...] = (
    ("In my day, adventurers wiped their boots. I've nothing against dragons being slain, but there's no need to do it all over the stairs.", "An Innkeeper"),
    ("Last week you wrote that I was dead. I've been asking round, and nobody else has heard of it.", "G. Pottle"),
    ("Is it still allowed to throw slops out of an upstairs window without calling? I ask for a neighbor, who's at my door.", "Name withheld"),
    ("The young people of today can't tell a goblin from a hobgoblin, and then they wonder.", "A Veteran"),
    ("I read your sheet aloud to my pigs every Friday. They liked it better when there were recipes.", "Farmer Gudge the elder"),
    ("To the editor: you are a scoundrel. Please send two more copies.", "An Alderman"),
    ("It wasn't a werewolf. It was my husband. I'd be grateful if people stopped throwing forks.", "Mrs. H., Fleet Lane"),
    ("Who's paying for the new bridge? And what was wrong with getting wet?", "An Old Resident"),
    ("You ask why nobody goes to the temple any more. I'll tell you why: the bench.", "Martha Crisp"),
    ("I've found a door in my cellar that wasn't there before. Is there a tax on it?", "A Worried Householder"),
    ("The bard at the Ferryman knows four songs. We know them as well now. Please help.", "The Whole Street"),
    ("My late husband has written to me. What does one reply?", "Widow T."),
)  # fmt: skip

ADVICE: tuple[tuple[str, str], ...] = (
    ("AGAINST CHILBLAINS", "Put your feet into a bucket of warm water. Tell nobody that it was this easy, and charge a silver."),
    ("TO GET RID OF RATS", "Speak to them firmly. If that doesn't help, move. If they come along, they like you."),
    ("SOUP FOR SIX", "One onion, one carrot, one bone. Water for four. Then stay out of the way, and somebody will have to go without."),
    ("HOW TO ADDRESS A DUKE", "From a distance, and downwind, with your hat in your hand and a horse behind you."),
    ("A GOOD NIGHT'S REST", "Don't go upstairs before you've counted the people in the common room. Count them again in the morning."),
    ("TO POLISH ARMOR", "Sand, vinegar and a nephew."),
    ("IS IT A MIMIC?", "Knock. If it knocks back, buy your furniture elsewhere."),
    ("SAVING CANDLES", "Go to bed."),
    ("TO KEEP MILK FRESH", "Leave it in the cow."),
    ("MUSHROOMS", "The red ones are poisonous. The brown ones are poisonous once. The white ones are for your landlord."),
    ("BEFORE A JOURNEY", "Pay what you owe, or at least say goodbye to those you owe it to. Take two pairs of socks."),
)  # fmt: skip

# What the hero has done, as somebody tells it who wasn't there. {who}, {hero}, {foes}, {sum} are filled in.
JOB_DONE: tuple[tuple[str, str], ...] = (
    ("{WHO} SLEEPS AGAIN", "The business that people call “{title}” is over. {who} is said to have slept through the night, and to have paid {hero} on the spot, which is the part that people find hard to believe."),
    ("IT'S DONE, SAYS {WHO}", "“{title}” is settled. {Hero} did it. We asked how, and were told: “With care.” We asked {who} as well, and were given cake."),
    ("WORK WELL DONE", "{who} put up a notice, and {hero} took it down. That's how it ought to be, and how it hardly ever is. The matter of “{title}” may now be joked about."),
    ("THANKS IN PUBLIC", "{who} wishes to thank {hero}, in print, for “{title}”, and has paid for the line. We'd have printed it for nothing, but we didn't say so."),
)  # fmt: skip
STORY_DONE: tuple[tuple[str, str], ...] = (
    ("“{TITLE}”: IT'S OVER", "It was all over the market this morning. Everybody knows somebody who was there, and nobody agrees on what happened, except that {hero} was in the middle of it."),
    ("WHAT HAPPENED WITH “{TITLE}”?", "The editor would like to know. {Hero} was seen going in, and was seen coming out. What lies in between is worth a drink to us."),
    ("THE END OF “{TITLE}”", "People are sleeping with their windows open again. {Hero} has seen to “{title}”, or so it's said at the well, where everything is said first."),
    ("“{TITLE}”: NO MORE QUESTIONS", "There'll be no more questions about “{title}”, says the watch, as it had run out of them. {Hero} had the answers, and walked off with them."),
    ("SETTLED", "“{title}” is settled. {Hero} was asked for a word on it, and gave us one. We can't print it."),
)  # fmt: skip
FOUGHT: tuple[tuple[str, str], ...] = (
    ("FEWER OF THEM NOW", "{foes}: no longer with us. {Hero} saw to it. The roads are quieter, and the undertaker has asked for a day off."),
    ("FIGHT, AND A SHORT ONE", "There's been fighting. On one side stood {hero}, on the other {foes}. The first of the two was seen at supper."),
    ("A LOUD EVENING", "Those who heard blows and shouting: that was {hero}, and {foes}. It's over. Go back to bed."),
)  # fmt: skip
NEW_MONEY: tuple[tuple[str, str], ...] = (
    ("RICHER THAN {WHO}", "It's been counted, by people who do that sort of thing: {hero} is worth more by now than {who}. We went to ask {who} about it, and the door was shut with a good deal of feeling."),
    ("{WHO} OVERTAKEN", "There's a list, as everybody knows and nobody admits. On it {hero} now stands above {who}. {who} is said to have taken it well, and then to have taken a chair, and broken it."),
    ("A PURSE THAT JINGLES", "{Hero} has more than {who} now, and the bakers have begun to say good morning first."),
)  # fmt: skip
BURGLARY: tuple[tuple[str, str], ...] = (
    ("LOCK YOUR DOORS", "Somebody has been in again, by a window that was shut, and out by a door that was locked. The watch is following a clue. It has been following it since Monday."),
    ("WATCH BAFFLED", "Another house has been burgled. The watch has questioned everybody who looked as if he had slept well."),
)  # fmt: skip
SEEN_AGAIN: tuple[tuple[str, str], ...] = (
    ("{WHO} SEEN AGAIN", "{who} has been seen on the road, asking after a certain somebody. We wouldn't like to be that somebody. We'd like to know, though, what it was about."),
    ("WHO IS {WHO} LOOKING FOR?", "{who} has asked at three inns and a stable. Nobody said anything, and everybody described it afterward in the same words."),
)  # fmt: skip
FEAST_SOON = ("{DAYS} TO THE {FEAST}", "There are {days} left. Whoever still has to practice, mend or borrow something should see to it now. Last year's stains are to be removed from the tablecloths.")  # fmt: skip
