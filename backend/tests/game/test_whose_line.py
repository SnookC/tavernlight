"""What the hero says is the player's to write."""

from __future__ import annotations

import pytest

from dndllm26.game.text import (
    before_a_stumble,
    called_rightly,
    leave_to_player,
    mend_quotes,
    runs_on,
    stop_where_the_hero_speaks,
    without_parrots,
    without_stock_endings,
)

MOVE = "I lower my rapier. Dobbin! It's me, Cora. What are you doing in here, and what's in that notebook?"
FIRST = (
    "Dobbin Marsh regards you warily but his demeanor softens as he recognizes you. \"Cora, I didn't "
    'expect to see you here," he says, lowering the notebook. "I was following up on some leads."'
)


def test_a_scene_ends_where_the_hero_would_answer() -> None:
    told = (
        f'{FIRST}\n\n"What leads, Dobbin? And why at night?"\n\n'
        'Dobbin gestures to the notebook. "These notes contain sightings."'
    )
    assert stop_where_the_hero_speaks(told, MOVE) == FIRST
    assert leave_to_player(told, MOVE) == FIRST


def test_you_consider_and_then_offer() -> None:
    told = f'{FIRST}\n\nYou consider his words, then offer a compromise. "Let\'s work together."\n\nHe nods.'
    assert stop_where_the_hero_speaks(told, MOVE) == FIRST


def test_a_bare_line_that_gets_an_answer_was_the_heros() -> None:
    told = f'{FIRST}\n\n"Tell me more about it."\n\n"Bits and pieces," he replies.'
    assert stop_where_the_hero_speaks(told, MOVE) == FIRST


def test_others_may_talk_on() -> None:
    goes_on = f'{FIRST}\n\n"It is a long story."\n\nRain drums on the roof.'
    assert stop_where_the_hero_speaks(goes_on, MOVE) == goes_on
    another = f'{FIRST}\n\nA rat runs over your boot. "Shoo," says Dobbin.'
    assert stop_where_the_hero_speaks(another, MOVE) == another
    # What the player really wrote may be told.
    own = f'{FIRST}\n\n"What are you doing in here, and what\'s in that notebook?"\n\nHe sighs.'
    assert stop_where_the_hero_speaks(own, MOVE) == own
    short = 'Dobbin nods. "Yes."\n\n"Why, Dobbin?"\n\n"Because," he says.'
    assert stop_where_the_hero_speaks(short, MOVE) == short


def test_endings_that_say_nothing_are_left_out() -> None:
    told = (
        'You hold the map up to the light. "Worth fifty gold," says Dobbin, and his eyes narrow.\n\n'
        "You and Dobbin now stand ready to delve deeper into the mystery.\n\n"
        "The ancient map and your new ally await your next move."
    )
    assert without_stock_endings(told).endswith("his eyes narrow.")
    ghost = "The ghost vanishes into the wall, leaving you with no answers and a sense of unease."
    assert without_stock_endings(ghost) == "The ghost vanishes into the wall."
    mill = (
        '"I was waiting for a scholar named Elric," says Dobbin. "He didn\'t come."\n\nYou and Dobbin '
        "now stand ready to explore the mill, the map in hand. The rain falls outside, its gentle "
        "patter a reminder of the mystery that lies within."
    )
    assert without_stock_endings(mill).endswith('"He didn\'t come."')
    ponder = "She closes the door, leaving you to ponder the strange encounter. Rain falls."
    assert without_stock_endings(ponder) == "She closes the door. Rain falls."


def test_other_endings_stay() -> None:
    for told in (
        'The captain folds his arms. "We await your answer," he says.',
        "A long table, and at its end a chair that is far too small. Somebody has just left it.",
        "The mystery deepens.",
        "He is gone, leaving you the key.",
    ):
        assert without_stock_endings(told) == told


def test_a_halfling_is_called_a_halfling() -> None:
    told = (
        '"What do you want, human?" it asks. A human, tall and thin, looks up. "Come in, Halfling."'
    )
    assert called_rightly(told, "Halfling") == (
        '"What do you want, halfling?" it asks. A human, tall and thin, looks up. "Come in, Halfling."'
    )
    assert called_rightly(told, "") == told


def test_a_scene_stops_before_the_model_stumbles() -> None:
    fine = (
        "Lucan's eyes widen as he recognizes the items. “You’ve resolved the matter with Ines "
        "Valdry?” he asks, his voice tinged with relief."
    )
    told = f"{fine} “Yes, she wontheses4552\n\n“Thank you, Cora. You’ve done the city a great service.”"
    assert before_a_stumble(told) == fine
    for good in ("Room 101 is open.", "He counts 250gp onto the table.", "The B52 flies on.", fine):
        assert before_a_stumble(good) == good


def test_what_somebody_says_about_you_stays() -> None:
    told = (
        'Bertrand frowns at the crate. "These are fine goods," he says. "If you agree to pay the tax, '
        "I'll take them. The authorities might come knocking otherwise.\" You decide to pay the tax. "
        "A cart rattles by."
    )
    kept = leave_to_player(told, "I offer him the spices")
    assert "If you agree to pay the tax, I'll take them. The authorities" in kept
    assert "You decide" not in kept and kept.endswith("A cart rattles by.")


BERTRAND = (
    'Bertrand frowns at the crate. "These are good, but you\'ve paid no tax on them," he says, '
    "his tone cautious. The authorities might come knocking, and I don't want to be caught.\""
)


@pytest.mark.parametrize(
    ("scene", "mended"),
    [
        (BERTRAND, BERTRAND.replace("cautious. The", 'cautious. "The')),
        # Never opened: the paragraph is all talk.
        ('Come in, come in! Mind the step."', '"Come in, come in! Mind the step."'),
        # Never closed before somebody else speaks.
        (
            '"Forty gold, and not a copper less. She folds her arms. "Well?"',
            '"Forty gold, and not a copper less." She folds her arms. "Well?"',
        ),
        ('Mara leans in. "Not here.', 'Mara leans in. "Not here."'),
        # A speech that runs on over two paragraphs is written like this.
        (
            '"It began in spring.\n\n"Then it stopped."',
            '"It began in spring.\n\n"Then it stopped."',
        ),
        ('"Well," he says, "come in." He waits.', '"Well," he says, "come in." He waits.'),
        ('A 6" nail lies on the bench.', 'A 6" nail lies on the bench.'),
        ("“Well,” he says. Come in.”", "“Well,” he says. “Come in.”"),
    ],
)
def test_quotation_marks_come_in_pairs(scene: str, mended: str) -> None:
    assert mend_quotes(scene) == mended


KAEL = (
    'Kael traces the faded lines. "This is quite the find," he says. "I can offer you 50 gold '
    'pieces for it, but I suspect it could fetch more."'
)
SOLD = (
    "You thank Kael and accept his offer, handing over the map in exchange for the 50 gold pieces. "
    "As you leave Kael's stall, you feel a sense of accomplishment."
)


@pytest.mark.parametrize(
    "move",
    [
        "Is this worth anything? I found it. What would you give me for it?",
        "I show Kael the map and ask what it's worth.",
        "I haggle with Kael over the map.",
    ],
)
def test_the_deal_is_struck_by_the_player(move: str) -> None:
    assert leave_to_player(f"{KAEL}\n\n{SOLD}", move) == KAEL
    assert leave_to_player(f"{KAEL} {SOLD} He bows.", move) == KAEL


@pytest.mark.parametrize(
    "move",
    [
        "I sell Kael the map.",
        "Deal! It's yours.",
        "Can I buy that rope? I give him the map for it.",
        "I accept.",
        "Fine, 50 it is.",
    ],
)
def test_a_deal_the_player_wanted_goes_through(move: str) -> None:
    assert "accept his offer" in leave_to_player(f"{KAEL}\n\n{SOLD}", move)


def test_a_price_named_only_in_the_deal_is_kept() -> None:
    told = "Kael nods slowly and lays the map flat. You agree on a price of 60 gold, and he counts it out."
    assert "60 gold" in leave_to_player(told, "I haggle with Kael over the map.")


@pytest.mark.parametrize(
    "ending",
    [
        "You thank Kael and head towards his stall, eager to see if he can offer you a fair price.",
        "As you leave Kael's stall, you feel a sense of accomplishment.",
        "You thank him and turn to leave.",
        "You feel a sense of accomplishment and step out of the bazaar, ready to face the night.",
    ],
)
def test_where_the_hero_goes_next_is_the_players(ending: str) -> None:
    told = f"{KAEL}\n\n{ending}"
    assert leave_to_player(told, "Who buys old maps? I ask around the bazaar.") == KAEL


RUN_ON = (
    'Bertrand rubs his hands and looks you over from hat to boots. "A stall like this? Two hundred '
    'gold, and I throw in the awning."\n\n"Would you take a hundred and fifty?" you ask, looking at '
    'the awning.\n\nHe laughs. "One ninety, Cora."\n\n'
)


def _written_until_stopped(scene: str, action: str) -> str:
    """The scene as the model writes it, a few letters at a time."""
    for end in range(4, len(scene) + 4, 4):
        if runs_on(scene[:end], action):
            return scene[:end]
    return scene


def test_the_writing_stops_where_the_hero_would_speak() -> None:
    told = _written_until_stopped(RUN_ON, "I ask Bertrand what the stall costs.")
    assert len(told) < RUN_ON.index("He laughs") + 6
    assert leave_to_player(told, "I ask Bertrand what the stall costs.").endswith('the awning."')


def test_it_stops_at_a_yes_that_nobody_said() -> None:
    told = _written_until_stopped(
        f"{KAEL}\n\n{SOLD} He bows. The night goes on.", "What is it worth?"
    )
    assert len(told) < len(KAEL) + 40


@pytest.mark.parametrize(
    "scene",
    [
        KAEL + '\n\n"How much for the lot?" Mara asks from the next stall. "I collect maps."',
        'Kael grins. "You accept my offer, then?"\n\n"He always says that," says Mara. "Ask for more."\n\n',
        "“You take his deal and you hand over the map,” Kael says, “and you’re robbed.” He winks.",
    ],
)
def test_other_people_talk_as_long_as_they_like(scene: str) -> None:
    assert _written_until_stopped(scene, "What is it worth?") == scene


HANDS_OVER = (
    "“This is intriguing indeed. I’ll give you 150 gold pieces for it.” You hand over the scroll, and "
    "Eldric counts out the coins, placing them in your palm. “Good luck,” he adds."
)


@pytest.mark.parametrize(
    ("move", "sold"),
    [
        (
            "I look at the stalls. Could a scroll with runes be worth something to anybody here?",
            False,
        ),
        ("I sell him the scroll.", True),
        ("I give it to him.", True),
    ],
)
def test_handing_it_over_for_coins_is_the_players_to_say(move: str, sold: bool) -> None:
    kept = leave_to_player(f"Eldric looks up from his scrolls. {HANDS_OVER}", move)
    assert ("You hand over the scroll" in kept) is sold and "150 gold" in kept
    paid = "“Two silver,” says the barmaid. You hand over the coins, and she brings the ale."
    assert leave_to_player(paid, "I order an ale.") == paid


JORAN = (
    "Joran, the kitchen boy, jumps at your sudden appearance and clutches his chest, visibly shaken. "
    '"Wh-who are you?" he stammers, backing away from you.\n\n'
    '"Relax, Joran. I’m here to help you," you say, holding out the vial. "Who paid you to do it?"\n\n'
)
ANSWER = (
    'He stares at the vial. "A cook. From the other guild. He said it would only make them sneeze."'
)


def test_the_players_own_question_is_answered_before_the_scene_stops() -> None:
    move = 'I step out, friendly: "Morning, Joran. I\'m not here to hurt you. Who gave you this?"'
    assert not runs_on(JORAN, move)
    kept = leave_to_player(JORAN + ANSWER, move)
    assert "A cook. From the other guild." in kept
    # A question the player never asked is still the player's to ask.
    assert runs_on(JORAN, "I step out from behind the sacks and show him the vial.")
    more = JORAN + ANSWER + '\n\n"And where does he live?" you ask, stepping closer.\n\n'
    assert runs_on(more, move)


@pytest.mark.parametrize(
    "ending",
    [
        "With the source identified, you feel a sense of accomplishment and a clearer path to resolving the "
        "well's issue.",
        "With this information in hand, you feel a step closer to resolving the issue with the well.",
        "With the transaction complete, you feel a sense of satisfaction and relief, knowing that you've once "
        "again delivered on your promises.",
        "A sense of contentment washes over you as you prepare to leave, wondering what your next venture "
        "might bring.",
        "You feel a sense of excitement about the adventure that lies ahead.",
    ],
)
def test_feelings_about_progress_are_no_ending(ending: str) -> None:
    told = "The man pours a murky liquid into the pipe and hurries back to the market, glancing around."
    assert without_stock_endings(f"{told} {ending}") == told
    kept = "You feel a cold hand on your shoulder."
    assert without_stock_endings(f"{told} {kept}") == f"{told} {kept}"


def test_pressing_somebody_is_speaking() -> None:
    told = (
        '"I am building a door to another realm," Eldric explains, though his words leave room for doubt, and he '
        "looks away at the symbols on his wall.\n\n"
    )
    more = '"I need to know more about this door. Can you show me?" you press, your curiosity piqued.\n\n'
    move = 'I knock. "Good evening, Eldric. What are you doing?"'
    assert runs_on(told + more, move)
    assert leave_to_player(told + more + 'He nods. "Follow me."', move) == told.strip()


INES = (
    '"Good morning, Cora," Ines greets you warmly. "I see you\'ve been quite busy." You nod, and Ines continues, '
    '"I need your help. My flock has been disappearing every Thursday night and returning with shaved heads." '
    'You ask, "Weren\'t you the lady with the smuggled goods under my baths, Ines?" Ines smiles faintly, "Ah, yes. '
    'Old habits die hard. Where do they meet? The tannery loft, as I said."'
)


def test_what_you_ask_next_takes_nothing_from_what_was_said_before() -> None:
    move = "I take her job. Weren't you the lady with the smuggled goods under my baths, Ines? Where do they meet?"
    assert leave_to_player(INES, move) == INES.replace("You nod, and Ines", "Ines")
    kept = leave_to_player(INES, "I take her job.")
    assert "shaved heads" in kept and "smuggled goods" not in kept
    assert "Old habits die hard" in kept


MIRABEL = (
    "“Excellent,” she says, handing you the scroll. “It grows near the old mill. Good luck, Cora.” The air "
    "is cool and crisp. As you approach the river, you see Tam Weir standing by the barges, Grist nearby. "
    "Grist nods respectfully, ready to follow your lead."
)


def test_the_gm_doesnt_walk_the_hero_to_the_river() -> None:
    kept = leave_to_player(MIRABEL, '"Yes, I\'ll take the job, Mirabel!"')
    assert kept.endswith("The air is cool and crisp.")
    for move in ("I go to the river.", "I walk around.", "I follow Grist.", "I look for Tam."):
        assert "Tam Weir" in leave_to_player(MIRABEL, move), move
    stall = "He grins. As you approach the counter, he lifts the cloth. “Fresh today.”"
    assert leave_to_player(stall, "I ask what he sells.") == stall


GRIST = (
    "Grist shrugs. “Salt and cloth,” he says. As you and Grist talk, the sun continues to rise, casting a "
    "warm glow over the river. The river reflects the golden hues of the sunrise, shimmering gently. Grist "
    "looks up at you and scratches his beard."
)


def test_the_sun_doesnt_rise_in_the_afternoon() -> None:
    from dndllm26.game.text import in_its_time

    kept = in_its_time(GRIST, "I ask what the barges carry.", "Day 79, afternoon")
    assert (
        kept
        == "Grist shrugs. “Salt and cloth,” he says. Grist looks up at you and scratches his beard."
    )
    assert in_its_time(GRIST, "I ask what they carry.", "Day 79, morning") == GRIST
    assert in_its_time(GRIST, "I wait until dawn.", "Day 79, night") == GRIST
    moon = "The alley is narrow. Moonlight falls on the wet stones. A door creaks open behind the barrels."
    assert "Moonlight" not in in_its_time(moon, "I look around.", "Day 3, morning")
    assert "Moonlight" in in_its_time(moon, "I look around.", "Day 3, evening")
    assert "Moonlight" in in_its_time(moon, "I travel to the old mill.", "Day 3, afternoon")
    said = "He shrugs. “We sail at sunrise, not before.” Then he spits in the water and turns away."
    assert in_its_time(said, "I ask when we sail.", "Day 3, afternoon") == said


def test_the_scene_doesnt_end_on_a_hint_from_the_author() -> None:
    from dndllm26.game.text import without_stock_endings

    told = "He closes the door firmly, leaving Lena outside. She grasps the pouch more tightly."
    hint = " Lena's hesitation and the pouch she carries suggest she might know something about Myles Voss."
    assert without_stock_endings(told + hint) == told


def test_what_is_put_in_your_hand_can_be_read() -> None:
    from dndllm26.game.text import scene_ideas

    told = "“It might help you.” She hands the paper to you, her eyes watching your face."
    assert scene_ideas(told)[0] == "Read the paper."
    assert "Read the map." not in scene_ideas("A map hangs on the wall.")


def test_a_link_word_goes_with_the_line_it_linked_to() -> None:
    from dndllm26.game.text import without_echoes

    told = ["Kellen steps closer. “If you have evidence, bring it to the authorities.”"]
    now = (
        "Kellen steps out of the hall, his eyes on you. “If you have evidence, bring it to the authorities. "
        "Otherwise, leave this matter alone.” He turns up his collar and waits."
    )
    assert "Leave this matter alone.”" in without_echoes(now, told)
    assert "Otherwise" in without_echoes(now, ["The hall is empty."])


def test_weighing_the_options_is_the_player_s() -> None:
    told = (
        "Kellen presses closer, his sword pointed at you. “Hand over the bag.” You consider your options, the "
        "bag clutched tightly in one hand. The door to the chamber remains open."
    )
    kept = leave_to_player(told, "I take the tax bag and lead Myles out.")
    assert "options" not in kept and kept.endswith("remains open.")


def test_knowing_the_culprit_isnt_an_ending() -> None:
    from dndllm26.game.text import without_stock_endings

    told = (
        "You ease the door open, and a figure scurries away. You catch a glimpse of a hooded cloak."
    )
    empty = " You now know the culprit, and the cause of the disturbances is clear."
    assert without_stock_endings(told + empty) == told


def test_the_answer_after_a_retelling_stays() -> None:
    move = (
        'I go to the river and ask Grist and Tam Weir: "I want my six barges to earn more. What if I fill them '
        'with salt of my own and sell it upstream? What can go wrong?"'
    )
    told = (
        "You head to the riverbank, where Grist and Tam Weir are busy with the cargo. Tam Weir greets you with a "
        'nod. "Morning, Cora. Ready to ask about those barges?"\n\nYou explain your idea of filling the barges '
        "with your own salt and selling it upstream. Grist, the burly steersman, grins and leans against his "
        "barge. \"That's a smart idea, but you'll need to buy the salt from Corvin Ashlock.\""
    )
    kept = leave_to_player(told, move)
    assert kept.endswith('from Corvin Ashlock."') and "You explain" not in kept


def test_waiting_for_your_decision_isnt_an_ending() -> None:
    from dndllm26.game.text import without_stock_endings

    told = 'Mirabel Finch crosses her arms. "If you can rid us of Fang, you\'ll earn 1,900 gold pieces."'
    empty = (
        " As you consider the offer, Mirabel Finch stands by the notice board, clearly waiting for your "
        "decision. The gravel hills loom in the distance, a place of mystery and danger."
    )
    assert without_stock_endings(told + empty) == told


def test_a_question_doesnt_take_you_to_the_village_hall() -> None:
    told = (
        "Nessa sighs. “He owes me forty gold pieces since spring. I last saw him at the village hall.” She hands "
        "you a small note.\n\nAs you leave the cooper’s yard, the rain becomes a steady drizzle. The village hall "
        "stands a short walk away, its doors slightly ajar, inviting you inside."
    )
    kept = leave_to_player(told, "Nessa, who is it that owes you forty, and where do I find him?")
    assert kept.endswith("a small note.")
    assert "village hall stands" in leave_to_player(told, "I ask who owes her, and go there.")


def test_what_is_found_isnt_carried_off_at_once() -> None:
    told = (
        "You notice a set of muddy boots near a storage area, and find a tattered map of the river tucked inside "
        "a chest. Satisfied with your findings, you return to Isolde Marsh with the map and the boots as evidence."
    )
    move = "At night I creep around Corvin Ashlock's warehouse and look for muddy boots and a map of the river."
    assert leave_to_player(told, move).endswith("tucked inside a chest.")
    assert "Isolde" in leave_to_player(told, "I take them to Isolde and show her.")
    counter = "He grins, and you return to the counter with two mugs. The rain drums on the roof of the old inn."
    assert leave_to_player(counter, "I fetch two mugs for the counter.") == counter


def test_a_slip_isnt_told_on_from(engine) -> None:
    from sqlmodel import Session

    from dndllm26.db.models import Turn
    from dndllm26.game.campaigns import build_campaign_context
    from tests.game.test_gm_quests import _ready

    with Session(engine) as session:
        cid = _ready(session)
        session.add(Turn(campaign_id=cid, speaker="Player", content="I load the barges."))
        session.add(
            Turn(
                campaign_id=cid, speaker="DM", content="Tam nods and waves. 码头上聚集了一些村民。"
            )
        )
        session.commit()
        told = build_campaign_context(session, cid, turn_limit=5).turns
        assert told[-1].content == "Tam nods and waves."
        session.add(Turn(campaign_id=cid, speaker="Player", content="我等着。"))
        session.commit()
        told = build_campaign_context(session, cid, turn_limit=5).turns
        assert "村民" in told[-2].content


WIDOW = (
    'I go back to the Counting House and ask Elara over a cup of tea: "Is there a rich widow, a baron or a tired old '
    'merchant who wants to sell something big? I have eleven thousand gold and I am bored."'
)


def test_nobody_asks_the_heros_own_question_back() -> None:
    told = (
        'Elara Voss takes a seat across from you. "Cora, I’ve been concerned about your ventures," she says, pouring '
        'herself a cup of tea. "Is there a rich widow, a baron, or a tired old merchant who wants to sell something '
        'big? You have eleven thousand gold pieces and you’re bored?" she asks, her tone turning inquisitive. "Hadrak '
        'Goldvein is considering selling his shares in the Silver Vein," she explains.'
    )
    left = without_parrots(told, WIDOW)
    assert "rich widow" not in left and "inquisitive" not in left
    assert "pouring herself a cup of tea." in left and '"Hadrak Goldvein is considering' in left
    assert left == leave_to_player(told, WIDOW)


def test_the_hero_may_be_heard_and_others_may_take_it_up() -> None:
    heard = (
        'You walk up to a tall man with a stack of papers. "Is there a rich widow, a baron or a tired old merchant who '
        'wants to sell something big?" you ask. He looks up and laughs. "There is always one, and she is always tired."'
    )
    assert without_parrots(heard, WIDOW) == heard
    taken_up = (
        'Elara stirs her tea for a long time. "A rich widow? I know three of them, and two are lying about it," she '
        'says. "Why do you want to know, with eleven thousand gold in your purse?"'
    )
    assert without_parrots(taken_up, WIDOW) == taken_up
    assert without_parrots(heard, "I look around.") == heard


def test_nobody_promises_for_the_hero() -> None:
    told = (
        "The miners stand at the gate with their arms crossed.\n\n"
        "“Water’s pouring in from the east gallery,” says Grimbark. “We need pumps, and the captain is away.”\n\n"
        "“I’ll see what I can do. But for now, eat and stay dry.”"
    )
    move = "I ride to the mine with a cart of bread and ask them what is wrong."
    left = stop_where_the_hero_speaks(told, move)
    assert left.endswith("the captain is away.”")
    hers = told.replace(
        "“I’ll see what I can do. But for now, eat and stay dry.”",
        "“I’ll go,” says Elan, and coughs.",
    )
    assert stop_where_the_hero_speaks(hers, move) == hers


@pytest.mark.parametrize(
    ("told", "mended"),
    [
        (
            "“Tilly Copperpot's eyes widen in surprise, but she smiles warmly. I understand completely. Let me return "
            "your gold.” She hands it back.",
            "Tilly Copperpot's eyes widen in surprise, but she smiles warmly. “I understand completely. Let me return "
            "your gold.” She hands it back.",
        ),
        (
            "“Edric Voss emerges from a side room, his expression relieved. The house remains safe.” He counts out gold.",
            "Edric Voss emerges from a side room, his expression relieved. “The house remains safe.” He counts out gold.",
        ),
        (
            "“Brock Larkin wants it back,” she says. “He told me.”",
            "“Brock Larkin wants it back,” she says. “He told me.”",
        ),
        ("“Cora Thistledown, I presume?”", "“Cora Thistledown, I presume?”"),
    ],
)
def test_stage_directions_are_not_spoken(told: str, mended: str) -> None:
    assert mend_quotes(told) == mended
