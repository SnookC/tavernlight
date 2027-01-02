from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=22,
    title="The Goose War",
    tone="warm, silly and sly, with mud on its boots",
    setting="Two villages on two banks of one brook, at war since midsummer over a prize goose that each has stolen "
    "from the other eleven times.",
    kind="a feud between two villages, mostly funny",
    level=1,
    blurb="Upper Nettle and Lower Nettle have armed themselves with pitchforks over a goose called the Duchess. Now "
    "she's gone, neither side has her, and somebody is buying up the valley for a song.",
    parts=(
        Part(
            "An Act of Goose",
            "Keep the peace in the two Nettles until the magistrate comes on Sunday.",
            "The Duchess, a goose of eighteen pounds and bad temper, vanished in the night. Upper Nettle has drawn "
            "up on its side of the green with pitchforks, and Lower Nettle with flails. The magistrate's clerk, who "
            "can't be paid enough for this, hires the hero to see that nobody is killed before Sunday. Then somebody "
            "lets the boar out, and it does what boars do at a public meeting.",
            read="Forty people stand on one side of the green and forty on the other, and every one of them is "
            "shouting the same word. It takes you a moment to understand that the word is 'goose'.",
            people=(
                "Clerk Ambrose Finchley - thirty, sunburned, has a rash; would pay for quiet",
                "Goodwife Bettany Sorrel - leads Upper Nettle, has won the fair's ham nine years running",
                "Old Jasper Dock - leads Lower Nettle, hasn't spoken to his sister Bettany since the spring of "
                "the cheese",
            ),
            places=(
                "the green",
                "the brook and its one bridge",
                "the Goose and Truce, which has two doors",
            ),
            checks=(
                "Persuasion 12, or a loud enough whistle, for a minute's silence",
                "Animal Handling 12 to turn the boar",
                "Investigation 13: the boar's rope was cut, and cleanly",
            ),
            foes=(Foe("beasts", "the boar, and whatever else was penned up with it"),),
            treasure=("5 gp from the clerk, a day", "a ham, second prize"),
            secrets=(
                "Neither village has the goose, and each is sure that the other is lying",
            ),
            leads=(
                "White feathers on the bridge, and on both banks",
                "A friendly gentleman at the inn has offered three families good money for bad fields",
            ),
            ends="the crowd has gone home for supper and the hero starts to look for the goose",
        ),
        Part(
            "The Enemy's Kitchen",
            "Find out which village has the Duchess.",
            "Each side is ready to help the hero to spy on the other, and each has a plan. In Upper Nettle a girl "
            "guards the henhouse with a crossbow that's older than she is. In Lower Nettle there's a pie in the "
            "oven that nobody will talk about. It's rabbit. What the hero does find, twice, is a white feather "
            "that somebody has dyed: a duck's. Somebody wants each village to think that the other did it.",
            read="The pie is as big as a cartwheel. Six people stand in front of it, and not one of them will "
            "look at you.",
            people=(
                "Wren Sorrel - eleven, guards the hens, wants to be a general",
                "Tam Dock - eighteen, writes poems to somebody in Upper Nettle and would rather die than say whom",
                "Posy Sorrel - eighteen, has a drawer full of bad poems and likes them",
            ),
            places=(
                "the Sorrels' henhouse",
                "the Docks' kitchen",
                "the willow that Tam thinks nobody knows about",
            ),
            checks=(
                "Stealth 12 past Wren, who will shoot first and say 'Halt' later",
                "Nature 12: that's no goose feather, it's a duck's, and the white comes off on the thumb",
                "Insight 11: Tam isn't hiding a goose",
            ),
            foes=(Foe("vermin", "what has been living under the henhouse and getting fat on the war"),),
            treasure=("a slice of the pie", "healing potion, Goodwife Sorrel's own, tastes of ham"),
            secrets=("Tam and Posy have met under the willow every night, and saw a man on the bridge with a sack",),
            leads=(
                "The man with the sack smelled of lavender water, and nobody in either Nettle does",
                "A bottle of lavender water stands in the best room of the Goose and Truce",
            ),
            ends="the hero knows that a third party took the Duchess",
        ),
        Part(
            "The Man Who Buys Hay",
            "Find out what Mr. Crispin Vole wants with the valley.",
            "Mr. Vole is charming, smells of lavender and has bought nine farms since midsummer, each from a family "
            "that was afraid of the next fight. In his room are maps with a red line on them: the new royal road "
            "will run right down the brook, and the crown pays forty times what he paid. He isn't a monster. He "
            "has done this in six valleys, never hurt anybody, and never stayed to see what came after.",
            read="His door is locked, which nobody's is in either Nettle. Through the keyhole comes a smell of "
            "lavender, and the scratch of a very good pen.",
            people=(
                "Crispin Vole - land agent, forty, kind to dogs; has an answer for everything",
                "Marjory Pike - his foreman, doesn't smell of anything, has hurt plenty of people",
                "Nell Oakes - innkeeper with two doors, tells each side what it would like to hear",
            ),
            places=("the best room of the Goose and Truce", "the taproom", "Oakes's stable yard"),
            checks=(
                "Sleight of Hand 13 for the lock, or Persuasion 12 for Nell's spare key",
                "Investigation 12: nine deeds, and a letter with the king's seal about a road",
                "Deception 13 to play a farmer who is ready to sell",
            ),
            foes=(Foe("raiders", "Pike's two men, who have been told to keep an eye on the stairs"),),
            treasure=("Vole's traveling purse, 20 gp", "a copy of the road map"),
            secrets=(
                "Vole's strongbox with the deeds isn't here. It's wherever the goose is, because nobody would "
                "willingly go near her",
            ),
            leads=(
                "Pike has ordered forty farmers' hats, twenty with a green ribbon and twenty with a red",
                "Tomorrow at noon both villages mean to settle it on the bridge",
            ),
            ends="the hero knows about the road and about the hats",
        ),
        Part(
            "The Battle of Nettle Bridge",
            "Keep the battle on the bridge from drawing blood.",
            "At noon eighty people meet on a bridge that's wide enough for a cart. Pike's men stand among them in "
            "borrowed hats, half on each side, and they've brought real knives: one dead farmer, and everybody "
            "sells. The hero can unmask them, drop the bridge, start a song, challenge both champions, marry two "
            "people off or simply shout about the road. Nobody here wants to hurt anybody. They only don't know how "
            "to stop.",
            read="A drum has been found, and somebody's bugle. Bettany Sorrel is wearing a saucepan. On the other "
            "side her brother is wearing the lid.",
            people=(
                "Bettany Sorrel and Jasper Dock - face each other for the first time in eleven years",
                "Marjory Pike - in a hat with a ribbon, working her way to the front",
            ),
            places=("the bridge", "the brook, waist-deep and cold", "the two banks"),
            checks=(
                "Perception 13: that farmer's boots cost more than his cow",
                "Performance 13 or Persuasion 14 to turn eighty heads at once",
                "Athletics 12 to keep two people apart, or to throw both into the brook",
            ),
            foes=(Foe("raiders", "Pike's men in farmers' hats, with real knives"),),
            treasure=("a saucepan with a dent in the shape of a flail", "6 gp in bets that nobody can collect"),
            secrets=("The spring of the cheese was an accident, and Jasper has wanted to say so for eleven years",),
            leads=(
                "One of Pike's men has goose bites up to the elbow, and lime on his knees",
                "The only lime for miles is at the old kiln",
            ),
            ends="the battle is over, whoever won it",
        ),
        Part(
            "The Duchess at Home",
            "Bring the Duchess back from the old limekiln.",
            "The Duchess is in the kiln, in a nest made of deeds, and she's sitting on five eggs. Nobody has been "
            "able to get near the strongbox since. Vole would like his papers, Pike would like to burn the lot and "
            "be gone, and the kiln isn't as cold as it looks. The Duchess takes nobody's side. She can be reasoned "
            "with by somebody who brings bread and has no dignity left to lose.",
            read="It's dark in the kiln, and warm. Something hisses. Then it hisses again, a good deal closer, and "
            "you see that it's white.",
            people=(
                "The Duchess - eighteen pounds, a mother; fears nothing that lives",
                "Crispin Vole - with a bitten nose; can be brought to do a decent thing if it's made easy",
                "Marjory Pike - has a torch and no patience",
            ),
            places=("the mouth of the kiln", "the nest", "the loft full of old lime sacks"),
            checks=(
                "Animal Handling 14 to come near the nest",
                "Persuasion 13: Vole would rather be thanked than hanged",
                "Acrobatics 12 across the lime loft",
            ),
            foes=(Foe("raiders", "Pike, who has stopped being polite", name="Marjory Pike", boss=True),),
            treasure=("nine deeds", "35 gp in Vole's strongbox", "stone of good luck, which the Duchess took for an egg"),
            secrets=("The eggs aren't all goose. One is a good deal larger, and warm, and ticks",),
            leads=("The magistrate's coach has been seen on the hill, a day early",),
            ends="the Duchess and the deeds are out of the kiln",
        ),
        Part(
            "Peace, with Trimmings",
            "See the two Nettles come to terms before the magistrate.",
            "The magistrate wants to know who started it, and eighty people look at their shoes. The fields can go "
            "back to those who sold them, or the villages can sell to the crown together and be rich, and quarrel "
            "about that. Tam reads a poem aloud. It's terrible, and everybody cries. Somebody proposes to make the "
            "Duchess mayor of both villages, and nobody votes against it, because she's looking.",
            people=(
                "Magistrate Honoria Blunt - has come a long way and will have somebody fined",
                "The Duchess, Mayor of Nettle - hisses at the oath and is taken to have sworn",
            ),
            leads=("The large egg has begun to hatch, and it isn't a gosling",),
        ),
    ),
)  # fmt: skip
