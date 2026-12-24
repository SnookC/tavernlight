from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=7,
    title="Beneath the Drowned Bell",
    tone="dungeon-crawling adventure",
    setting="A sunken temple uncovered by a summer drought; treasure hunters, cultists and "
    "something older are all racing to the bottom.",
    kind="a race to the bottom of a dungeon",
    level=5,
    blurb="The lake has dropped forty feet and there's a roof sticking out of it. Three parties "
    "are already inside. The bell at the bottom rings once a day, and each day it's louder.",
    parts=(
        Part(
            "The Mud Fair",
            "Get into the drowned temple before the others empty it.",
            "Round the shrunken lake a fair has sprung up: tents, pie sellers, people renting "
            "buckets. Everybody is selling a map. Three rivals matter. Learn who they are, pick a "
            "way in (the roof lantern, a cracked drain, the great door under water) and go.",
            read="Forty feet of stinking mud, a plank road, a man selling hats, and out in the "
            "middle of the lake a green copper dome with a hole in it. Then, from under all of "
            "it, a bell.",
            people=(
                "Zofia Brandt - scholar with ropes and rules; pays for anything with writing on",
                "The Bright Company - four cheerful looters led by Dashing Ned Oake",
                "Brother Silt - quiet pilgrim with thirty quiet friends",
            ),
            places=("the plank road", "the pie tent", "the dome"),
            checks=(
                "Investigation 13 tells the one honest map from the rest",
                "Insight 13: Silt's people don't want to loot it, they want to stay",
                "Athletics 13 to dive to the great door",
            ),
            foes=(Foe("raiders", "a gang that robs those who come up rich"),),
            treasure=("rope of climbing, won or bought cheaply", "an honest map"),
            secrets=("The drought isn't weather. The temple is drinking the lake",),
            leads=("The way in decides where the first hall is met, and by whom",),
            ends="the hero enters the temple",
        ),
        Part(
            "The Hall of Offerings",
            "Cross the first halls of the temple.",
            "Silt to the ankle, weed on the ceiling, fish in the alcoves. Nine alcoves for nine "
            "offerings; eight still have theirs. Taking one makes the water in the next room "
            "rise by a hand. Putting something of real worth in the ninth opens the stair dry. "
            "The Bright Company has already taken two.",
            read="Everything hangs upside down from how it should: weed from the ceiling, and on "
            "the floor the light, wobbling.",
            people=("Dashing Ned Oake - chest deep, grinning, slightly stuck",),
            places=("the nine alcoves", "the weeping gallery", "the choir of stone fish"),
            checks=(
                "Religion 13: a goddess of depth, who counts what she is given",
                "Dexterity save 14 against the spears in the gallery, 2d8",
                "Athletics 13 to free Ned",
            ),
            foes=(Foe("deep", "what came in with the water"),),
            treasure=(
                "eight offerings, 25 gp each and a hand of water apiece",
                "potion of water breathing",
            ),
            secrets=("The ninth alcove wants something the giver will miss",),
            leads=("The stair goes down round a shaft; the bell hangs somewhere below",),
            ends="the hero finds the way down the shaft",
        ),
        Part(
            "The Drowned Choir",
            "Get past those who never left.",
            "The priests are still here. They let the water in themselves, to keep something "
            "quiet. They sing without breath, and the song pulls at anybody who knows a hymn. "
            "Zofia's camp is in the scriptorium, dry behind a door, and she has read enough to be "
            "scared. Silt's pilgrims are joining the choir one after another, gladly.",
            read="Sixty mouths open under the water and a chord comes up through your boots.",
            people=(
                "Zofia Brandt - 'It isn't a temple. It's a lid.'",
                "Cantor Aumeric - dead priest, will talk between verses",
                "Brother Silt - promises that nobody drowns who wants to",
            ),
            places=("the flooded choir", "the scriptorium", "the robing room"),
            checks=(
                "Wisdom save 14 against the song",
                "Performance 14 to sing the answering part and pass",
                "History 14 in the scriptorium: the bell keeps count for a sleeper below",
            ),
            foes=(Foe("drowned", "the choir, if the song breaks"),),
            treasure=(
                "periapt of wound closure in the robing room",
                "a hymnal worth 75 gp to Zofia",
            ),
            secrets=(
                "One stroke a day tells the sleeper it is still night",
                "Silt means to stop the bell",
            ),
            leads=("Past the choir the shaft opens over the bell itself",),
            ends="the hero passes the choir",
        ),
        Part(
            "The Bell",
            "Reach the bell before Brother Silt.",
            "A bell as big as a house hangs over black water by one chain. Its clapper is a drowned "
            "priest's work: a machine of ropes driven by the lake falling in, which is why the "
            "lake is falling. The machine is worn out. Silt's people cut ropes; Ned's crew want the "
            "gold rim; the hero is in the middle, on a wet gantry.",
            read="It fills the shaft from side to side, green and gold, and it is swinging. Not "
            "much. Enough that the air leans.",
            people=(
                "Brother Silt - knife in his teeth, perfectly happy",
                "Dashing Ned Oake - can be shamed into doing the right thing",
            ),
            places=("the gantry", "the rope engine", "the bell's rim"),
            checks=(
                "Acrobatics 14 on the gantry; a fall is 3d6 and cold water",
                "Investigation 14 or tinker's tools to mend the engine",
                "Strength save 14 when the bell strikes",
            ),
            foes=(Foe("cult", "Silt and his closest", name="Brother Silt", boss=True),),
            treasure=("a sliver of the rim, 100 gp", "Silt's wand of web"),
            secrets=("Mended, the bell will hold for years, but the lake goes on falling",),
            leads=("Below the water a stair goes on down, and something has turned over",),
            ends="the bell is safe, or silent",
        ),
        Part(
            "The Sleeper",
            "Deal with what the bell was counting for.",
            "At the very bottom, under the last water, lies the thing the priests drowned their "
            "temple to keep. It isn't evil; it is vast, and its dreams are floods. If the bell is "
            "silent it is waking. It can be fought while still slow, sung back to sleep with the "
            "choir's hymn, or woken gently and asked to leave by the river, which will move a "
            "river.",
            read="The floor of the last hall has a grain to it, like a leaf. It takes you a "
            "moment to see that it is an eyelid.",
            people=("The Sleeper - speaks in pictures: rain, a lost egg, a very long way home",),
            places=("the last hall", "the eyelid", "the old river gate"),
            checks=(
                "Performance 15 with the hymnal, 12 with the choir's help",
                "Arcana 14 to understand its pictures",
                "Athletics 15 on the wheel of the river gate",
            ),
            foes=(Foe("deep", "the Sleeper's arms, half awake", name="the Sleeper", boss=True),),
            treasure=("trident of the drowned goddess, a +1 trident", "240 gp in lake pearls"),
            secrets=("It's been waiting for somebody to ask what it wants",),
            leads=("Whatever happens, there's a lot of water and only one shaft: run",),
            ends="the Sleeper sleeps, is dead, or has gone",
        ),
        Part(
            "High Water",
            "Get out, and count who else did.",
            "The aftermath. The lake comes back, or the river moves. The Mud Fair packs up in ten "
            "minutes flat, all but the man with the hats. Zofia will publish. Ned owes the hero "
            "one, and says so in front of people.",
            people=("Zofia Brandt - has a colleague in the desert who collects bells",),
            leads=("A letter with a bazaar's seal, offering money for a name",),
        ),
    ),
)
