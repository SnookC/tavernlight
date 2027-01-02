from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=26,
    title="Number Eight",
    tone="bright, loud and good-humored, with something cold behind the tents",
    setting="Sallowfield, in the week of the Three Swans tourney: eight shields on a rope, four thousand people on "
    "benches, and a prize that's worth more than it looks.",
    kind="a tourney, with a good fight in every chapter",
    level=1,
    blurb="Eight knights, seven days, one prize. Number Eight's armor has come without anybody in it, and it fits you. "
    "And why do the best knights in the land keep losing to people who can't hold a lance?",
    parts=(
        Part(
            "Somebody Has to Be Number Eight",
            "Fight your first bout as Number Eight.",
            "The tourney needs eight, and it has seven and a suit of armor. Squire Nettie Poole brought it three hundred "
            "miles and found it empty one morning. Marshal Gwenda Thripp would rather bend a rule than a schedule, and the "
            "hero happens to be the right size. Blunted arms, three falls, no killing. The first opponent is large, polite "
            "and not very good. In the next lists, the best knight of the realm is beaten by a poet.",
            read="Eight shields hang on a rope, and under seven of them stands a knight. Under the eighth stands a girl "
            "with a helmet in her arms, and she's trying to look as if there were a head in it.",
            people=(
                "Marshal Gwenda Thripp - runs the lists, sixty, nine fingers; has never raised her voice, and never had to",
                "Nettie Poole - squire, sixteen, hasn't told anybody that her knight ran away",
                "Dame Ursula Blackthorn - six feet four, unbeaten for ten years; loses this morning, and won't look at anybody",
            ),
            places=("the lists", "the row of tents", "the rope with the eight shields"),
            checks=(
                "Athletics 12 to get into the armor before the horn",
                "Insight 12: Dame Ursula dropped her guard on purpose",
                "Performance 12 to have the crowd on one's side",
            ),
            foes=(Foe("soldiers", "the first opponent, with blunted arms: a bout until somebody yields"),),
            treasure=("a shield with an 8 on it", "5 gp for the winner of a bout, and a pie for the loser"),
            secrets=("The knight in whose armor the hero stands didn't run away. He was told what would happen to his horse",),
            leads=(
                "Dame Ursula has a strip of white horsehair tied round her wrist, and covers it",
                "Sir Godfrey Ravenel, the favorite, asks the Marshal whether a man may withdraw",
            ),
            ends="the first bout is over, and the hero has seen that somebody lost on purpose",
        ),
        Part(
            "Good Losers",
            "Find out why the best knights in the land are losing.",
            "Three champions have gone down in two days, to a poet, a wine merchant and a boy. Each of them has a strip of "
            "horsehair in a pocket or on a wrist, and none of them will say why. Their horses stand in the stable, well "
            "fed. But a knight knows his own horse, and these have been painted. Whoever shows that he has understood, and "
            "keeps his voice down, gets the truth: win, and the next thing that comes is an ear.",
            read="The stable is the quietest place in Sallowfield. Eight fine horses look up from eight full mangers, and one "
            "of them, in the rain that comes through the roof, has begun to run at the edges.",
            people=(
                "Dame Ursula Blackthorn - would fight a dragon for a bet, and is crying into a horse that isn't hers",
                "Sir Godfrey Ravenel - the favorite, fifty, hands that shake; fights tomorrow",
                "Bert Camm - hostler, was given ten gold for not noticing anything, and has noticed everything",
            ),
            places=("the stable", "Dame Ursula's tent", "the horse pond, which has a white scum on it"),
            checks=(
                "Animal Handling 11: that's whitewash",
                "Persuasion 12 to have Ursula talk, or 10 if one has seen the paint",
                "Intimidation 12, or a drink, for Bert Camm",
            ),
            foes=(Foe("raiders", "two grooms who don't know how to hold a brush, and know how to hold a knife"),),
            treasure=("a strip of gray horsehair with a tag: RAVENEL", "healing potion, for horses, and it works on people"),
            secrets=("The knights think that they're being bet against. They aren't wrong, and it isn't the reason",),
            leads=(
                "Bert was paid in tokens from the bookmaker's tent, where Madam Clementine Sixpence gives odds",
                "The real horses went off at night, in a wagon that smelled of tanning",
            ),
            ends="the hero knows that the knights' horses are hostages",
        ),
        Part(
            "The Odds",
            "Find out who profits if Number Three wins.",
            "Madam Sixpence's tent is the best place in Sallowfield to lose money. She keeps the odds on a blackboard, and a "
            "small book in her sleeve. She hasn't stolen any horses: somebody has been betting sums that frighten her, "
            "always on one man, Number Three, the Black Knight, who has hardly had to fight. The prize is a silver swan, "
            "and with it, for a year, the keys to Sallow Bridge. Lord Reynard Holt would like to have them in the family.",
            read="It's as bright as noon in the tent, and it smells of oranges and worry. On the blackboard somebody has just "
            "wiped out your number, and written a smaller one.",
            people=(
                "Madam Clementine Sixpence - bookmaker, honest to the penny, hates a fixed fight more than a raid",
                "Lord Reynard Holt - baron, hearty, generous with other people's wine; owes money to somebody over the border",
                "Wilfred Holt - his son, twenty, the Black Knight; very large, and blushes",
            ),
            places=("the bookmaker's tent", "Lord Holt's pavilion", "the cooks' row, where the Black Knight is often seen"),
            checks=(
                "Sleight of Hand 13 for the small book, or Persuasion 12 to be shown it",
                "Insight 12: Wilfred doesn't know how he has been winning, and has begun to guess",
                "History 12: whoever holds the bridge keys decides what comes over the bridge at night",
            ),
            foes=(Foe("raiders", "Lord Holt's men, when Number Eight asks too many questions behind the tents"),),
            treasure=("Madam Sixpence's small book", "20 gp, if somebody bets on Number Eight"),
            secrets=(
                "Holt has promised to leave the bridge unlocked for one night. Four hundred spears are waiting on the other bank",
                "Wilfred wants to be a pastry cook, and has been one every night under another name",
            ),
            leads=("The wagon with the horses went to the old tannery by the river", "The semifinal is at noon tomorrow"),
            ends="the hero knows what Holt wants the bridge for, or where the horses are",
        ),
        Part(
            "Eight Horses",
            "Get the eight horses out of the old tannery.",
            "The tannery stands alone by the river, and the wind tells everybody to stay away. Inside are eight of the finest "
            "horses in the realm, tied to a beam, and a man with shears. Holt's people have orders to leave nothing behind "
            "if anybody comes. A warhorse is a soldier too: whoever cuts Dame Ursula's gray mare loose has an ally of "
            "twelve hundred pounds. There's a front door, a loft, a water gate, and not very much time.",
            read="You smell it long before you see it. Then, from behind the boarded windows, one horse calls, and seven more "
            "answer.",
            people=(
                "Rafe Skinner - does Holt's work and likes the shears; talks to the horses as if they'd agreed",
                "Nettie Poole - has followed the hero with a bucket and a plan",
            ),
            places=("the vats", "the loft with the drying racks", "the water gate"),
            checks=(
                "Stealth 12 over the racks, or Athletics 13 at the water gate",
                "Animal Handling 12: eight horses, one door, no noise",
                "Acrobatics 12 along the edge of a vat",
            ),
            foes=(Foe("raiders", "Skinner and his men, between the vats"),),
            treasure=("eight horses, and the thanks of eight knights", "Holt's letter about the night of the bridge"),
            secrets=("The eighth horse belongs to the knight who vanished. He's tied up beside it, and has a cold",),
            leads=("The horn for the final can be heard as far as the river: it's Number Three against Number Eight",),
            ends="the horses are out of the tannery",
        ),
        Part(
            "Real Steel",
            "Win the final, or find a better way to end it.",
            "With the horses back, seven knights have recovered their talent, and Lord Holt his nerves. He has seen to it that "
            "the Black Knight's sword isn't blunted, and has told his son that it is. Wilfred is as strong as an ox and "
            "scared to death of hurting somebody. The hero can beat him, show four thousand people the edge of the blade, or "
            "talk to him between two blows. Then Holt does what people do who have four hundred spears waiting.",
            read="Four thousand people stop chewing. At the other end of the lists stands the Black Knight, and the sun runs "
            "down his sword to the point, as it doesn't on a sword that's blunt.",
            people=(
                "Wilfred Holt - in black, behind a visor; there's sugar on his gauntlets",
                "Lord Reynard Holt - in the box of honor, smiling with his teeth shut",
                "Marshal Gwenda Thripp - has one finger on the horn, and is waiting for a reason",
            ),
            places=("the lists, in the sun", "the box of honor", "Sallow Bridge, half a mile off, with its great lock"),
            checks=(
                "Perception 12: that blade has an edge",
                "Persuasion 13, between blows: Wilfred wants nothing so much as to stop",
                "Athletics 13 to the bridge ahead of Holt's riders",
            ),
            foes=(
                Foe("soldiers", "the Black Knight, in a bout, until somebody yields"),
                Foe("raiders", "Lord Holt, when everything comes out", name="Lord Reynard Holt", boss=True),
            ),
            treasure=("the silver swan, worth 25 gp", "the keys to Sallow Bridge"),
            secrets=("Seven knights on seven rested horses are standing behind the barrier, hoping that somebody will ask",),
            leads=("The swan goes to whoever is still standing, and there's a speech expected",),
            ends="the final is decided and Holt's plan has failed, or succeeded",
        ),
        Part(
            "Laurels, Slightly Bent",
            "Enjoy it. Nobody knows your name, and everybody knows your number.",
            "There's a feast, and the cake is by Wilfred Holt: seven tiers, with a sugar knight on top, wearing an 8. Dame "
            "Ursula wants a bout, a real one, just for the pleasure. The keys to the bridge have to go to somebody. Nettie "
            "Poole has her knight back, and isn't sure that she wants him. She'd make a very good Number Eight herself, next "
            "year.",
            people=(
                "Nettie Poole - has polished the 8 until one can see one's face in it",
                "Dame Ursula Blackthorn - has brought two blunted swords and a bottle",
            ),
            leads=("An old knight in the corner says that in his day there was a Number Nine, and what became of him",),
        ),
    ),
)  # fmt: skip
