from __future__ import annotations

from dndllm26.game.stories.shape import Foe, Part, Story

STORY = Story(
    number=1,
    title="The Shattered Gate",
    tone="tense heroic fantasy",
    setting="A frontier city built above sealed ruins where old oaths are failing.",
    kind="city mystery, then a descent",
    level=1,
    blurb="Four families swore to keep the old gate under the city shut. One stone has just "
    "cracked, and somebody is paying them to forget the words.",
    parts=(
        Part(
            "The Bell at Dusk",
            "Find out why the oath-stone in the market cracked.",
            "At dusk the oath-stone in the market of Harrowgate splits with a sound like a bell. "
            "The paving buckles and dead soldiers of the old garrison claw up through it. The hero "
            "can fight, get people clear or hold the crack with a cart. Afterwards old Hobb "
            "Yarrow, one of the four Keepers, lies under a stall with a split head and one thing "
            "to say.",
            read="The market is folding its awnings when the ground rings. One deep note, up "
            "through the soles of your feet. The waist-high stone by the well has a crack in it "
            "you could put a hand into, and something on the other side is doing just that.",
            people=(
                "Hobb Yarrow - Keeper, cobbler, seventy; ashamed that he skipped the words",
                "Sergeant Dunya Pell - runs the evening watch with six people; practical, tired",
                "Pip - a fishmonger's girl who saw a man measuring the stone last week",
            ),
            places=("the market square and its cracked oath-stone", "the Tin Heron inn"),
            checks=(
                "Athletics 12 to hold the crack or lift a stall off Hobb",
                "Medicine 11 to keep him talking",
                "Investigation 13: fresh chisel marks on the stone, made by a professional",
            ),
            foes=(Foe("bones", "dead soldiers in rotted city colours, out of the crack"),),
            treasure=("12 sp in coins two hundred years old", "a garrison badge with a gate on it"),
            secrets=(
                "Hobb was paid thirty silver to miss last month's oath",
                "The dead shout one word over and over: 'Relief!'",
            ),
            leads=(
                "Hobb: four families keep the oath - Yarrow, Quill, Stane and Oriel - and all four "
                "had a visit from the man with the brass chain",
            ),
            ends="the hero knows of the four Keepers and goes looking for them",
        ),
        Part(
            "Four Keepers",
            "Speak to the other three Keepers before the oath fails altogether.",
            "Each Keeper is a small scene and can be met in any order. Widow Quill is packing to "
            "leave with more money than a chandler makes. Garrick Stane is drunk on the good wine "
            "and wants a fight. Little Linnet Oriel, nine years old, keeps her dead mother's "
            "place and was never told all the words. Whoever is won over can say the oath again, "
            "but each knows it a little differently, and something in it sounds wrong.",
            read="Three doors, three lamps, and the same silver on every table: new coins, still "
            "in the paper they came in.",
            people=(
                "Marta Quill - chandler, frightened, will talk to anybody who isn't angry",
                "Garrick Stane - mason, bitter; his family cut the stones and were never paid",
                "Linnet Oriel - nine, clever, lonely; collects words",
                "Bram Tully - Linnet's uncle, wants her out of this at once",
            ),
            places=("Quill's candle shop", "the Mason's Rest tavern", "the tall Oriel house"),
            checks=(
                "Insight 12: Quill is more afraid of the man than of the dead",
                "Persuasion 13 or a drink bought to bring Stane round",
                "History 13: 'we shut the gate on what was within' ought to be 'on whom'",
            ),
            foes=(Foe("raiders", "two hired men who follow the hero from door to door"),),
            treasure=("a wax copy of the oath, from Quill", "healing potion, from Linnet's nurse"),
            secrets=(
                "The oldest wording says 'on whom we left within': the garrison was walled in alive",
                "The silver is wrapped in surveyor's paper stamped with a brass chain",
            ),
            leads=("The paper comes from Corvane Dell, who rents rooms by the north wall",),
            ends="the hero has the surveyor's name or address",
        ),
        Part(
            "The Surveyor's Rooms",
            "Learn what Corvane Dell wants with the gate.",
            "Dell has let three rooms over a saddler's shop by the north wall. He may be out, or "
            "in and charming: he offers the hero a share. His maps show a way down through a dry "
            "well, and a sum: the pay of four hundred soldiers for a year, never handed out. He "
            "has a crew, a deadline, and no idea what he is waking.",
            read="Everything here is squared and labelled: rolled maps in a rack, brass "
            "instruments in velvet, a plate with half a pear on it going brown.",
            people=(
                "Corvane Dell - surveyor, brass chain, good manners; thinks ghosts are a cost",
                "Issa - his chainwoman, seventeen, has begun to hear knocking and wants out",
            ),
            places=("the rooms over the saddler's", "the lane behind, with a loose shutter"),
            checks=(
                "Sleight of Hand 13 for the lock, Stealth 12 for the stairs",
                "Investigation 12: a map of the undercroft with a dry well marked in red",
                "Persuasion 12 turns Issa",
            ),
            foes=(Foe("raiders", "Dell's crew, if the hero is caught"),),
            treasure=("40 sp in papered rolls", "a fine spyglass worth 30 gp", "Dell's map"),
            secrets=(
                "Three stones are already cracked. The fourth is the gate itself",
                "Dell means to go down tonight",
            ),
            leads=("The dry well behind the tannery, marked in red", "Issa will show the way"),
            ends="the hero knows about the dry well and sets off for it",
        ),
        Part(
            "The Dry Well",
            "Go down into the ruins after Dell.",
            "Forty feet of iron rungs, some missing, then tunnels older than the city. It is dark, "
            "the air is poor and the floor gives way in places. On the wall by the first barred "
            "door somebody scratched a line for every day they waited: sixty-one of them. Dell's "
            "crew left ropes, lamp oil and one dead friend.",
            read="The rungs are cold and the circle of sky shrinks to a coin. At the bottom, "
            "your light finds a wall covered in scratches, in neat bundles of five.",
            people=("Old Tam - one of Dell's diggers, leg broken by a trap, left behind",),
            places=("the well shaft", "the tally wall", "a flooded guardroom"),
            checks=(
                "Athletics 11 or Acrobatics 11 on the rungs; a fall is 1d6",
                "Perception 13 spots the rotten floor over the guardroom",
                "Investigation 12 at the tally wall: a watchword, 'Lanterns at dawn'",
            ),
            foes=(Foe("vermin", "what has nested in the guardroom since"),),
            treasure=("two torches and lamp oil", "potion of climbing", "a sergeant's whistle"),
            secrets=(
                "The watchword 'Lanterns at dawn' makes the dead garrison stand down",
                "The bars on the door are on the city's side",
            ),
            leads=(
                "Tam: Dell went on through the barracks, 'and they let him past, he had a coat'",
            ),
            ends="the hero passes the barred door into the barracks",
        ),
        Part(
            "The Barracks Below",
            "Get past the garrison that never went off duty.",
            "Long halls of bunks, and the garrison still in them. They keep the watch: patrols, a "
            "roll call, a cold kitchen. They attack whoever can't give the watchword, but they "
            "obey it, and a badge or the whistle helps. In the captain's room lies the logbook: "
            "the city promised relief, and bricked them up when the enemy didn't come.",
            read="Forty bunks, forty blankets squared at the corners. Then, one after another, "
            "the shapes under the blankets sit up and look at the door.",
            people=(
                "Corporal Wick - dead, polite, has been on the door for two hundred years",
                "The garrison - tired soldiers who want to be told they may stop",
            ),
            places=("the bunk hall", "the cold kitchen", "Captain Marrek's room"),
            checks=(
                "Deception or Performance 13 to pass for an officer",
                "Stealth 14 along the kitchen wall",
                "Religion 12: they are held here by a broken promise, not by malice",
            ),
            foes=(Foe("bones", "a patrol that doesn't get the watchword"),),
            treasure=("Captain Marrek's logbook", "+1 dagger from the captain's desk", "20 gp"),
            secrets=(
                "The founders shut the gate to hide what they had done; the oath is a lie",
                "Read the log aloud, or speak the names, and the garrison will not fight the hero",
            ),
            leads=("Hammering from the end of the hall: Dell is at the gate",),
            ends="the hero reaches the hall of the gate",
        ),
        Part(
            "The Hall of the Gate",
            "Stop Dell, and settle what the gate is for.",
            "Dell is prying the last stone from a great bronze gate, his crew hauling the pay "
            "chest. Captain Ysolde Marrek stands before it, dead and furious, and rises against "
            "everyone as the stone comes loose. There are several ways out: beat Dell and set the "
            "stone, put the captain to rest by force, or give her what she was promised. If a "
            "Keeper or the hero swears a true oath, names the dead and says they are relieved, "
            "she salutes and the garrison goes.",
            read="The gate is twice your height and shaped like two hands held up to stop you. "
            "A woman in rust stands in front of it, and she is looking at the city's colours on "
            "your sleeve.",
            people=(
                "Captain Ysolde Marrek - dead, upright, wants the truth said aloud",
                "Corvane Dell - will bargain, then run, then beg",
            ),
            places=("the hall of the gate", "a cracked gallery above it"),
            checks=(
                "Persuasion 14 with the captain, 10 with the logbook in hand",
                "Athletics 14 to set the stone back",
                "Perception 13: the gallery will come down if somebody cuts the last prop",
            ),
            foes=(
                Foe("bones", "the captain, if words fail", name="Captain Marrek", boss=True),
                Foe("raiders", "Dell and his last men"),
            ),
            treasure=("the pay chest: 150 gp in old silver", "cloak of protection, the captain's"),
            secrets=("The money belongs to four hundred families, some still in the city",),
            leads=("Whatever is decided, the Keepers and the watch will want to hear it",),
            ends="Dell is dealt with and the captain is at rest, beaten or shut in again",
        ),
        Part(
            "What the City Owes",
            "See what becomes of the city now.",
            "The aftermath, and a quiet close. If the truth came out, the Keepers must decide what "
            "they are for, families turn up with old names, and the watch wants a word about the "
            "square. If it was hidden, the stone hums at dusk. Let the hero spend the reward, be "
            "thanked or blamed, and hear of something new beyond the walls.",
            people=(
                "Sergeant Pell - offers work, and a drink",
                "Linnet Oriel - is writing all the names down",
            ),
            leads=("A trader has news from the coast: the lamps have gone out in Lanternmouth",),
        ),
    ),
)
