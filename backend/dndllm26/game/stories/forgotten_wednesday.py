from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=21,
    title="Nobody Remembers Wednesday",
    tone="gentle, strange and a little sad, with good jokes",
    setting="A small farming village at the foot of a green hill, where everybody went to bed on Tuesday and "
    "woke up on Thursday, and there's a new grave in the churchyard.",
    kind="a village that has lost a day",
    level=1,
    blurb="Eighty places are laid in the barn, and nobody knows for whom. The vicar has blisters from digging. "
    "All of Little Farthing has forgotten the same day, and they may have done it on purpose.",
    parts=(
        Part(
            "Thursday Morning",
            "Find out what the village of Little Farthing did on Wednesday.",
            "Everybody in Little Farthing went to bed on Tuesday and woke up on Thursday. The hens have laid for "
            "two days, the vicar's hands are blistered, and in the churchyard there's a new grave with flowers on "
            "it and no name. In the great barn eighty places are laid for a feast that was half eaten, and rats "
            "have come for the rest. Reeve Hesper Toll wants somebody who wasn't here to find out what they did.",
            read="The church clock is a day behind, and nobody will climb up to put it right. In the barn the "
            "candles have burned down to the plates, and somebody has danced a hole in the floor.",
            people=(
                "Hesper Toll - reeve, forty, brisk; keeps her right hand in her pocket",
                "Vicar Amos Reed - mild, blistered, hasn't slept; afraid of what he has buried",
                "Ottilie Marsh - baker, has a bill for a cake of four tiers and no idea whose it was",
            ),
            places=("the great barn", "the churchyard", "Ottilie's bakery"),
            checks=(
                "Investigation 12: two glasses at the head of the table are tied together with a white ribbon",
                "Nature 11: the flowers on the grave only grow on Farthing Hill",
                "Insight 12: the reeve is hiding a bruise on her palm, curved like a horseshoe",
            ),
            foes=(Foe("vermin", "what came into the barn for the roast, and won't share"),),
            treasure=(
                "5 gp from the reeve, in advance",
                "a silver thimble with 'I. and A.' scratched on it",
            ),
            secrets=(
                "Wednesday was a wedding",
                "The whole village asked to forget it, and every grown person signed",
            ),
            leads=(
                "A receipt under a bench: 'Paid in full, and the same again to hold my tongue. F. Larkin, fiddler'",
                "The grave is a day old and much too shallow",
            ),
            ends="the hero opens the grave or goes after the fiddler",
        ),
        Part(
            "A Grave with Nobody in It",
            "Find out who lies in the new grave.",
            "Nobody does. Two feet down is an oak chest with a wedding dress in it, mud on the hem, a horseshoe "
            "wrapped in a cloth, and a sheet of paper with sixty-one names, each in its own hand, under one line: "
            "'We have agreed to forget.' The digging has woken two older sleepers in the next row, who would like "
            "it quiet. In the parish book Wednesday's page has been cut out, but the pen pressed hard.",
            read="The earth comes up easily. The spade knocks on wood, and out of the next grave, politely, "
            "something knocks back.",
            people=(
                "Vicar Amos Reed - weeps when he sees his own name on the paper",
                "Nan Sedgewick - gravedigger, seventy, proud; insists that this isn't her work, because the "
                "corners are bad",
            ),
            places=(
                "the new grave",
                "the vestry and the parish book",
                "the old row under the yews",
            ),
            checks=(
                "Investigation 12: the next page still shows the marks: 'Ione Garrow, miller's daughter, to "
                "Aldern of the Hill'",
                "Religion 12 settles the sleepers without a blow",
                "Insight 13: whoever reads the paper looks toward the mill and doesn't know why",
            ),
            foes=(Foe("bones", "two from the old row, up early and annoyed"),),
            treasure=(
                "the horseshoe, cold iron with a dark stain",
                "healing potion, from the vicar's cupboard",
            ),
            secrets=("The miller doesn't know that he ever had a daughter",),
            leads=(
                "Only the fiddler didn't sign, and he took the north road before sunrise",
                "At the mill there's a second bedroom, and the miller can't say whose",
            ),
            ends="the hero knows that there was a wedding, and that Ione Garrow is missing",
        ),
        Part(
            "The Fiddler on the North Road",
            "Catch up with Fitch Larkin, the only one who remembers.",
            "Fitch Larkin got as far as the ford. His silver talked faster than he could walk, and now he's up a "
            "willow with his fiddle in his arms, and the people under it want the money. He'll tell everything to "
            "whoever gets him down: the miller's daughter married a young man from under the hill, they danced "
            "well, and at midnight somebody threw a horseshoe. The groom fell. The bride went down after him. Then "
            "the hill folk came to the door and said: remember her and pay for it, or forget her and don't.",
            read="Somebody is playing a fiddle in a tree. It sounds dreadful, because whoever plays is also "
            "kicking at a man's fingers.",
            people=(
                "Fitch Larkin - fiddler, vain and ashamed; took the silver and hasn't spent a coin of it",
                "Big Maud Tansy - leads the people under the tree, doesn't like to hit musicians",
            ),
            places=(
                "the ford",
                "the willow",
                "a drover's hut with a stove, good for a long story",
            ),
            checks=(
                "Persuasion 12, or a good joke: Maud takes half the silver and goes",
                "Performance 12 to play the wedding tune with him: he remembers the groom's full name",
                "Medicine 11 for his ankle",
            ),
            foes=(Foe("raiders", "Maud's people, who have heard about the silver"),),
            treasure=("Fitch's hush money, 30 gp, which he'd like to be rid of",),
            secrets=(
                "Fitch saw who threw it, and says so only when he's asked straight out: Hesper Toll, the reeve",
            ),
            leads=(
                "The door in Farthing Hill opens to the tune that was played at the wedding, and Fitch can teach "
                "it in an hour",
            ),
            ends="the hero knows what happened at midnight, and how the hill is opened",
        ),
        Part(
            "Under Farthing Hill",
            "Go under the hill and find Ione Garrow.",
            "The tune opens a door in the turf. Below is a hall where the stolen memories burn as candles, "
            "sixty-one small ones and a great one for the day itself. Aldern lies on a bier, neither dead nor "
            "awake, with a splinter of iron in his temple. Ione sits beside him and hasn't eaten, because she "
            "knows the old stories. The hill folk are courteous. Nothing here can be taken without a fight, and "
            "nearly everything can be had by asking, if the hero listens to the price.",
            read="The stairs go down through roots, and then through music. It's the wedding tune, very slow, and "
            "nobody is playing it.",
            people=(
                "Ione Garrow - twenty, stubborn, hungry; won't leave without him",
                "Mother Thistle - doorkeeper, knee-high, counts everything twice",
                "The Steward - tall, gray, polite; keeps the young lord's chair warm and would like to go on",
            ),
            places=(
                "the hall of candles",
                "the bier",
                "the long table, where it's better not to eat",
            ),
            checks=(
                "History 12: by the law of guests, whoever struck a guest can mend it by asking his pardon",
                "Sleight of Hand 14 to pocket a candle; its owner remembers at once, wherever they are",
                "Medicine 14 to draw the splinter: he breathes easier, and doesn't wake",
            ),
            foes=(Foe("fey", "what the Steward keeps in the rafters for thieves"),),
            treasure=(
                "Ione's own candle, which she never signed away",
                "a moonstone worth 20 gp, from Mother Thistle, for one honest answer",
            ),
            secrets=(
                "Aldern is the young lord of the hill. If he dies the Steward rules, and the Steward has told "
                "nobody that he can be healed",
            ),
            leads=(
                "Mother Thistle: he wakes when the one who threw the iron asks his pardon out loud, before "
                "midnight on the third day. That's tonight",
            ),
            ends="the hero has spoken to Ione and knows what would wake Aldern",
        ),
        Part(
            "The One Who Threw It",
            "Bring whoever threw the horseshoe to ask for pardon before midnight.",
            "It was Hesper Toll, and she doesn't know it. When she was nine, her brother danced into that hill and "
            "didn't come out. Somebody has to show her: with her candle, with the bruise that fits the iron, with "
            "the paper, or by telling her kindly. The village stands in the lane and would rather not know. Gray "
            "hounds have come out of the hill, and only the hero can see them.",
            read="The whole village is standing in the lane with its hat in its hand. Nobody has brought a torch "
            "or a pitchfork. They'd only like you to stop.",
            people=(
                "Hesper Toll - will deny it, and then sit down on the nearest step",
                "Barnaby Garrow - miller, big and gentle; has laid two places at his table since Thursday and "
                "can't say why",
            ),
            places=("the lane", "the reeve's kitchen", "the mill"),
            checks=(
                "Persuasion 13 to be heard by a whole village",
                "Insight 12: Hesper has guessed since Thursday that it was her hand",
                "Animal Handling 13: the hounds lie down for somebody who isn't afraid of them",
            ),
            foes=(Foe("wolves", "the Steward's gray hounds, sent to keep things forgotten"),),
            treasure=(
                "a wooden whistle that belonged to Hesper's brother",
                "10 gp that the village has collected, so that the hero goes home",
            ),
            secrets=(
                "Hesper's brother Robin is one of the dancers in the hill, and not a day older than nine",
            ),
            leads=("The door in the hill stands open until midnight",),
            ends="Hesper Toll goes to the hill, or refuses for good",
        ),
        Part(
            "Midnight on the Third Day",
            "See the wedding of Ione and Aldern to its end, one way or the other.",
            "Hesper has to cross the hall and say it, and the Steward does what he can to make her late: a point of "
            "law, a dance that won't end, a hall that grows longer as she walks, and at last his sword. If she "
            "asks, Aldern wakes. If nobody has asked by the twelfth stroke he dies, and the Steward shuts the hill "
            "with Ione inside. Let each stroke be heard.",
            read="Somewhere above you, far away, the church clock of Little Farthing has begun to strike. It was "
            "always a little slow.",
            people=(
                "The Steward - polite to the last, and then not",
                "Aldern of the Hill - young, pale, and funny as soon as he's awake",
                "Robin Toll - nine for the last thirty years, a good dancer",
            ),
            places=("the hall, growing longer", "the bier", "the door, closing"),
            checks=(
                "Performance 13 to lead the dance, so that Hesper gets across",
                "History or Persuasion 14 to win the point of law",
                "Athletics 13 to hold the door",
            ),
            foes=(
                Foe("soldiers", "the Steward himself, with a thin gray sword", name="The Steward", boss=True),
            ),
            treasure=("the Steward's silver chain, 40 gp", "cloak of elvenkind, a wedding gift nobody opened"),
            secrets=("The hill never asked to be paid. That was the Steward's idea",),
            leads=("Nobody has said yet who'll pay the baker for the cake",),
            ends="Aldern wakes or dies, and the hill stays open or is shut",
        ),
        Part(
            "Wednesday",
            "Give Little Farthing its Wednesday back.",
            "The great candle can be carried home or blown out. With it comes all of the day: the dancing, the "
            "toast that went on too long, and who did what at midnight. Somebody finishes the cake. Barnaby Garrow "
            "knows whom the second plate is for. Robin Toll, if he came out, is nine and wants his whistle, and "
            "his little sister is forty.",
            people=(
                "Ione Garrow - asks the hero to stand where a witness stands",
                "Ottilie Marsh - has the bill ready, and tears it up, or doesn't",
            ),
            leads=("The next village over has started to lose its Mondays, and says that it's a relief",),
        ),
    ),
)  # fmt: skip
