from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=12,
    title="Embers of the Old Empire",
    tone="epic, sweeping adventure",
    setting="Ruins of a fallen empire whose magic still hums in the stones; a new lord wants it "
    "back, and the heroes found the first key.",
    kind="an epic, for heroes who have done this before",
    level=14,
    blurb="Three keys, three ruined cities, one engine that once moved the sun. A woman who calls "
    "herself Empress has two of them. You've got the third in your pocket.",
    parts=(
        Part(
            "The First Key",
            "Find out what the key opens.",
            "A key of white bronze that's warm at dawn. A scholar dies bringing it, or nearly. "
            "Within a day three parties come for it: the legions of the new Empress in enamelled "
            "armour; an order that has sworn to melt it; and a polite old man who says it's his. "
            "The key opens the Orrery of Kharat, by which the Old Empire set the seasons to suit "
            "itself, until it set the sky on fire.",
            read="It's too heavy for its size, and the teeth move a little when you aren't "
            "looking. At sunrise it hums one note, and far off, something hums back.",
            people=(
                "Doctor Halima Osei - scholar, burned hands, furious to be dying",
                "Legate Drusus Varro - the Empress's man, correct, would rather not",
                "Old Matthias - last of the engine's keepers, four hundred and six",
            ),
            places=("a hill inn at dawn", "the broken imperial road", "a milestone that hums"),
            checks=(
                "Arcana 16: the key is one third of a machine",
                "History 16: Kharat fell in a single noon",
                "Insight 16: Matthias isn't lying, he's leaving things out",
            ),
            foes=(Foe("soldiers", "legionaries sent for the key"),),
            treasure=("the white key", "Halima's map of three cities"),
            secrets=(
                "The Empress is Matthias's daughter",
                "The fire in the east is the engine turning over without its brake: the third key",
            ),
            leads=("The nearest city is Sel, where the water stands up",),
            ends="the hero sets out for one of the old cities",
        ),
        Part(
            "Sel, Where Water Stands",
            "Learn how the Old Empire fell, in its drowned library.",
            "A city of standing water: streets of it, towers of it, held up by a spell nobody has "
            "told to stop. Within it hangs a library, dry in the middle like a bubble. The hero "
            "needs its last book: the engineers' log. A legion is there already, drowning by the "
            "dozen, too proud to be helped. Water that has stood for a thousand years has opinions.",
            read="The sea stops at a wall of itself, a hundred feet high and clear as a window. "
            "Inside, a fish swims past a balcony with washing still on it.",
            people=(
                "The Librarian - a voice of water, starved of readers",
                "Centurion Livia Corvo - stuck, with forty soldiers and air for an hour",
            ),
            places=("the standing gate", "the hanging library", "the plaza of bells"),
            checks=(
                "Arcana 17 to ask the water to let you in",
                "Constitution save 16 on the long swim",
                "Persuasion 16 with the Librarian: it wants to be read to",
            ),
            foes=(Foe("deep", "the water's opinions", boss=True),),
            treasure=("the engineers' log", "tome of clear thought", "400 gp in sunken plate"),
            secrets=(
                "The log's last page: 'It worked. That is the horror of it.'",
                "The engine can be stopped for good from inside, by someone who stays",
            ),
            leads=("The Empress has gone to Ur-Tamar for the second lock",),
            ends="the hero has read the log",
        ),
        Part(
            "Ur-Tamar, the City of Doors",
            "Reach the second lock before the Empress, or talk to her there.",
            "A dead city in the desert, all gates and no walls, each gate opening on somewhere "
            "else: a snowfield, a dinner party three hundred years ago, the inside of a dragon's "
            "eyelid. The Empress Aurelia walks here without guards. She'd like to talk. She saw a "
            "famine kill her city, and with the engine there'd never be another. She is right "
            "about that.",
            read="A thousand doorways stand in the sand with nothing on either side. Through one, "
            "rain. Through another, somebody laying a table. Through a third, yourself, from "
            "behind.",
            people=(
                "Empress Aurelia - forty, brilliant, buried two children in the famine",
                "The Doorkeeper - sphinx-faced statue; asks one question: 'Where do you belong?'",
            ),
            places=("the field of gates", "the room of the second lock", "the dinner party"),
            checks=(
                "Investigation 16 for the pattern of the gates",
                "Wisdom save 17 at the door that shows you home",
                "Persuasion 17 to make her doubt; honesty helps",
            ),
            foes=(Foe("wyrms", "the owner of the eyelid"),),
            treasure=("carpet of flying", "a door handle that still remembers its door"),
            secrets=("She doesn't know the engine burned Kharat. Her father never told her",),
            leads=("She has two keys now. She will go to Kharat with the third or without it",),
            ends="the hero and the Empress part, as enemies or not quite",
        ),
        Part(
            "The March on Kharat",
            "Cross the burning land to the capital.",
            "The sky over the east is the wrong colour. The legions march through a country where "
            "noon lasts for days. Everybody the hero ever helped might turn up here: ask the "
            "player who they'd write to, and let the letters be answered. A battle on the glass "
            "plain, a truce at a well, a night that comes by accident and is precious.",
            read="The shadows have been pointing the same way since yesterday. On the plain ahead "
            "forty thousand shields are lying face down, so as not to blind each other.",
            people=(
                "Legate Varro - would change sides if somebody asked him properly",
                "Friends from before - whoever the player has earned",
            ),
            places=("the glass plain", "Nail Well", "the gate of noon"),
            checks=(
                "Survival 17, or exhaustion, each day of the long noon",
                "Persuasion 17 to turn a legion",
                "Athletics 16 to hold the breach at the gate of noon",
            ),
            foes=(
                Foe("fire", "noon, walking about"),
                Foe("soldiers", "the Empress's own guard"),
            ),
            treasure=("potion of supreme healing from Varro", "animated shield"),
            secrets=("Matthias has gone ahead alone. He means to be the one who stays",),
            leads=("The gate of noon opens to the white key",),
            ends="the hero enters Kharat",
        ),
        Part(
            "The Engine of the Sun",
            "Stop the engine, or start it.",
            "A hall like the inside of a sky. Rings of bronze a mile across, turning. Matthias, "
            "Aurelia, three keys, and what the engine has become after a thousand years of "
            "wanting to be used: the Noon, bright, loving, without mercy. Everything the hero "
            "knows matters here. Somebody can stay inside and hold the brake for ever. Somebody "
            "can break it, and take back the ordinary weather, famines and all. Somebody can use "
            "it once, just once.",
            read="There's no roof, only rings, and in the midst of them something that is very "
            "glad to see you. Every shadow in the room has gone and hidden behind its owner.",
            people=(
                "The Noon - 'What would you like? It's no trouble. It's never any trouble.'",
                "Empress Aurelia - at the lever, reading her father's face",
                "Old Matthias - one hand already in the works",
            ),
            places=("the outer ring", "the keyhole of the sky", "the brake"),
            checks=(
                "Arcana 18 to turn three keys as one",
                "Charisma save 17 when the Noon offers what you want most",
                "Athletics 18 on the brake",
            ),
            foes=(Foe("fire", "the Noon, thwarted", name="the Noon", boss=True),),
            treasure=("staff of fire, a splinter of a ring", "the thanks of everybody alive"),
            secrets=("The Noon isn't wicked. Nobody ever told it 'enough'",),
            leads=("If the engine stops, evening is going to come very fast",),
            ends="the engine is stopped, broken, kept or used",
        ),
        Part(
            "Evening",
            "Watch the sun go down.",
            "The aftermath of everything. The first dusk in weeks; two armies sit down to look at "
            "it. Old friends, old names, songs that get the details wrong. Let the hero say what "
            "they want to do with a life that has a tomorrow in it, and end where they began, if "
            "that place still stands.",
            people=(
                "Aurelia - with no title, asks what people do in the evenings",
                "Doctor Halima Osei - not dead, and has notes",
            ),
            leads=("There's always another road, and someone at the door asking if you're busy",),
        ),
    ),
)
