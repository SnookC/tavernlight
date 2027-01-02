from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=30,
    title="Seven Candles Down",
    tone="dark, close and wondrous; every light is counted, and every sound carries",
    setting="The roads under the mountains, where nobody has seen the sun, and an embassy that has to cross them with "
    "seven candles and a box that mustn't be opened.",
    kind="a journey underground, by candlelight",
    level=5,
    blurb="Seven candles, six days, one sealed box for a queen who has never seen the sky. Down there light draws the eye of "
    "everything that has one, and the city in the middle has made it a crime.",
    parts=(
        Part(
            "The Gate Under the Hill",
            "Take the embassy down through the gate.",
            "Once in a hundred years the Upper Kingdom sends a gift to the Queen Below, and for that the deep folk leave the "
            "mines in peace. Ambassador Leontine Ward has packed for a ball. Brother Emmerich has poured the candles: seven, a "
            "day each, and no other fire burns down there for long. Six days down. The sum comes out, if nobody dawdles. On the "
            "first landing it turns out that somebody has cut the seventh candle short.",
            read="The gate is no bigger than a cellar door. Behind it a stair goes down, and the daylight goes with you for "
            "eleven steps, and then it stops, as if it had been told to.",
            people=(
                "Ambassador Leontine Ward - fifty, witty, in the wrong shoes; braver than she looks, and she looks it up in a book",
                "Brother Emmerich - candle-keeper, old, exact; prays by counting",
                "Skirrit - a deep gnome, the guide; talks to the stone, and waits for what it says",
            ),
            places=("the gate", "the landing with the last graffiti", "the first hall, where the echo comes back late"),
            checks=(
                "Investigation 13: the candle was cut with a silver knife",
                "Insight 14: Skirrit is afraid of the box",
                "Survival 13 to pack for the dark and not for the cold",
            ),
            foes=(Foe("vermin", "what lives in the first hall, and comes to the light"),),
            treasure=("six and a half candles", "100 gp for the road, from the ambassador's chest"),
            secrets=("In the box is a sunrise, caught on the highest peak of the realm. It took eleven years",),
            leads=("The road goes on through the Listening Mile, and there nobody must say a word",),
            ends="the last daylight is out of sight",
        ),
        Part(
            "The Listening Mile",
            "Cross the Listening Mile without a sound.",
            "A mile of cave, as smooth as the inside of a shell, and everything that's said in it is heard at the other end. "
            "Something down there gathers voices. It hangs in the dark like washing and repeats what it has heard, in the voice "
            "of whoever said it: a child from a hundred years ago, a miner, the hero, from a minute back. It can't see. Ossian "
            "Thrale's caravan went through yesterday, and there's still somebody calling for help in his voice.",
            read="“Is anybody there?” asks somebody, quite close, in your own voice. You haven't said anything.",
            people=(
                "Skirrit - speaks with his hands here, and expects everybody to learn it on the way",
                "Ossian Thrale - merchant, trades in darkness by the yard; lies under a fallen cart, and is very grateful",
            ),
            places=("the smooth mile", "the place where the voices hang", "the overturned cart"),
            checks=(
                "Stealth 14, for everybody, and the ambassador has bells on her shoes",
                "Performance 15 to give the voices something else to hold on to",
                "Medicine 13 for Thrale's leg, which isn't as broken as he says",
            ),
            foes=(Foe("fey", "the gatherers, as soon as somebody has answered them"),),
            treasure=("Thrale's thanks, and a yard of darkness, rolled up", "60 gp in a dead miner's tin"),
            secrets=("Thrale cut the candle, and was going to be found here",),
            leads=("The next water is in Ilvermoss, the city where light is forbidden", "Thrale knows a doorkeeper there, he says"),
            ends="the Listening Mile lies behind them",
        ),
        Part(
            "Ilvermoss",
            "Get through the city where light is a crime.",
            "Forty thousand people live in Ilvermoss, and not one lamp. They build for the ear and the hand: streets that hum, "
            "walls with stories on them, music from the fountains to show where the corners are. Whoever lights a candle blinds "
            "the city. Regent Nocturne Vael has nothing against strangers, as long as they can be led by the hand. She'd like to "
            "know what's in the box. She has heard it: it sings, very high. And Ossian Thrale has sold it to three different "
            "people.",
            read="Brother Emmerich wets two fingers, and then there's nothing at all. After a while you notice that the "
            "darkness is full of music, and that somebody has taken you by the sleeve.",
            people=(
                "Regent Nocturne Vael - blind like all of hers, sixty, courteous; hears each lie as a wrong note",
                "Ossian Thrale - his leg is a great deal better",
                "Linden - a lamp smuggler, fourteen; sells glowworms one at a time",
            ),
            places=("the street that hums", "the wall with the stories", "the regent's hall, without a door, as everybody can hear it"),
            checks=(
                "Perception 14, by ear, to follow somebody through a market",
                "Persuasion 14 with the regent, and only with the truth",
                "Sleight of Hand 15 to swap a box in the dark",
            ),
            foes=(Foe("raiders", "Thrale's three customers, who have all come at once, and in the dark"),),
            treasure=("a pass, in raised letters", "cloak of elvenkind, woven by touch", "one glowworm"),
            secrets=("The regent was born up above, and remembers one color",),
            leads=("The only road on goes over the Bridge That Breathes", "Two candles are left, and the short one"),
            ends="the embassy leaves the city, with the box or after it",
        ),
        Part(
            "The Bridge That Breathes",
            "Cross the bridge.",
            "There's no bridge over the Great Cleft. There's somebody lying across it. Nobody knows who or what it was called "
            "once: it's a mile long, it's made of stone by now, and it breathes in twice a day. Whoever's on it then had better "
            "be holding on. In its ribs live people who have never gone on, because it's warm. In the middle sits a toll keeper "
            "who wants a memory of the sun, and keeps it. Thrale is waiting on the far side with the rope in his hand.",
            read="The road ends. Before you there's a back as broad as a field, and under your feet, very slowly, it rises.",
            people=(
                "Old Mother Cleft - toll keeper, older than the road; takes a memory from each, and is careful with them",
                "Ambassador Leontine Ward - has taken off her shoes, and with them a good deal else",
            ),
            places=("the back of it", "the village between the ribs", "the anchor ropes on the far side"),
            checks=(
                "Athletics 15 when it breathes in",
                "Arcana 15: it's asleep, and it's dreaming of a shore",
                "Persuasion 14: Mother Cleft would take a good lie, if it's about the sun",
            ),
            foes=(Foe("swamp", "what lives in the cleft and comes up with the breath"), Foe("raiders", "Thrale and what's left of his men, at the ropes")),
            treasure=("somebody else's memory of a summer", "200 gp from Thrale's money belt"),
            secrets=("If it ever woke, it would only want to go home to the sea",),
            leads=("On the other side is a gate with no lock, and behind it it smells of earth and flowers",),
            ends="the embassy stands before the Queen's gate",
        ),
        Part(
            "The Garden",
            "Bring the box to the Queen Below.",
            "Queen Umbriel has a garden. For a thousand years she has planted what fell down to her: seeds from a boot, an acorn "
            "from a dead soldier's pocket. All of it has come up, and it's white, and none of it has ever bloomed. She's dying, "
            "as slowly as the deep folk do, and would like to see it once. The sunrise lasts as long as it lasts. But in the "
            "Cleft and the city and the dark there are many who'd burn in it, and her own guard would rather break the box than "
            "let it be opened.",
            read="Nobody has told you about the trees. They stand in the last of your candlelight, row after row, as white as "
            "bone, with every bud shut.",
            people=(
                "Queen Umbriel - a thousand years old, blunt, tired; has dirt under her fingernails",
                "Marshal Thorn - of her guard, loyal to the point of treason",
                "Brother Emmerich - has the last candle in his hand, and his hand is shaking",
            ),
            places=("the white garden", "the bench under the acorn tree", "the sluice where the dark comes in"),
            checks=(
                "Persuasion 15: Thorn is afraid for her, and not of the light",
                "Nature 14: the garden doesn't need all of it, only a minute",
                "Insight 15: the queen knows what it will cost her",
            ),
            foes=(Foe("fey", "Marshal Thorn and the garden's keepers, if nobody can talk them out of it", name="Marshal Thorn", boss=True),),
            treasure=("an apple from under the earth", "ring of warmth, the queen's", "300 gp in old crowns, as she has no use for them"),
            secrets=("The box can be opened a crack. Nobody has thought of it, as nobody was supposed to open it at all",),
            leads=("The last candle is as long as a thumb, and it's six days up",),
            ends="the box is open, or broken, or given back",
        ),
        Part(
            "Up Again",
            "Find the way back up without a light.",
            "There's no candle left, and it doesn't matter: what has bloomed down there glows a little, and everybody has a sprig "
            "of it in his buttonhole. Ilvermoss has heard what happened, and has a new piece of music. At the gate under the "
            "hill it's night, and raining, and Leontine Ward stands in it with her face turned up until somebody brings her an "
            "umbrella.",
            people=(
                "Ambassador Leontine Ward - has thrown away her shoes, and the speech",
                "Skirrit - has come up as far as the eleventh step, and looks at a star, and goes down again",
            ),
            leads=("The stone has told Skirrit that something a mile long has turned over in its sleep",),
        ),
    ),
)  # fmt: skip
