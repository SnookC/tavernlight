from __future__ import annotations

from dndllm26.game.prompts import (
    NARRATION_SYSTEM,
    build_dm_prompt,
    build_world_update_messages,
    combat_narration_is_grounded,
    ground_combat_narration,
    combat_transition_violations,
    protagonist_identity_violations,
    safe_combat_transition,
    safe_second_person_narration,
)
from dndllm26.game.text import (
    MAX_DM_CHARS,
    MAX_DM_WORDS,
    clean_choice_list,
    clean_extracted_text,
    extract_choices,
    trim_dm_text,
)
from dndllm26.game.types import CampaignContext, CharacterSnapshot, WorldSnapshot


def test_extract_choices_rejects_prompt_placeholders() -> None:
    text = """A locked gate shudders in the wind.\n\nChoices:\n1. Inspect the rusted lock.\n2. specific playable action\n3. Ask Mira about the sigil.\n"""
    assert extract_choices(text) == ["Inspect the rusted lock.", "Ask Mira about the sigil."]


def test_choice_cleanup_deduplicates_case_insensitively() -> None:
    assert clean_choice_list(["1. Open the door", "open the door", {"action": "Wait"}]) == [
        "Open the door",
        "Wait",
    ]


def test_placeholder_state_falls_back() -> None:
    assert (
        clean_extracted_text(
            "short current location",
            "Old Gate",
            limit=120,
            default="Unknown",
        )
        == "Old Gate"
    )


def test_dm_output_is_bounded_and_meta_removed() -> None:
    source = "Here is a possible response: " + "word " * 400
    output = trim_dm_text(source)
    assert len(output) <= MAX_DM_CHARS
    assert len(output.split()) <= MAX_DM_WORDS
    assert not output.lower().startswith("here is")


def test_dm_output_removes_leaked_choices_and_incomplete_tail() -> None:
    source = (
        "The merchant lowers his voice. The square grows quiet as a patrol passes.\n\n"
        "You have the following options:\n1. Ask about the ruins.\n2. Follow"
    )
    assert trim_dm_text(source) == (
        "The merchant lowers his voice. The square grows quiet as a patrol passes."
    )


def test_authoritative_narration_contract_forbids_choices() -> None:
    lower = NARRATION_SYSTEM.casefold()
    assert "no choices" in lower
    assert "3000" in lower
    assert "260 words" in lower
    assert "end with" not in lower


def _inn_context() -> CampaignContext:
    return CampaignContext(
        campaign_id=1,
        title="The Gate",
        setting="A frontier inn",
        tone="heroic",
        characters=(),
        turns=(),
        world=WorldSnapshot(
            current_location="Red Griffin Inn",
            active_objective="Survive the fight",
            scene_summary="A bandit attacks.",
            choices=(),
            npcs=("Bartender", "Patrons of the Red Griffin Inn"),
        ),
        lore_documents=(),
    )


def test_combat_narration_requires_authoritative_ledger_and_rejects_redirected_attack() -> None:
    context = _inn_context()
    events = ("Mira Voss hits Bandit for 6 damage.",)
    assert combat_narration_is_grounded(
        context,
        "Mira Voss hits Bandit for 6 damage. The bandit reels into a table.",
        events,
    )
    assert not combat_narration_is_grounded(
        context,
        "Your short sword slices into the Bartender as the patrons gasp.",
        events,
    )
    assert not combat_narration_is_grounded(
        context,
        "Mira Voss hits Bandit for 6 damage. You then stab the Bartender.",
        events,
    )


def test_game_writes_the_fight_facts_and_the_gm_only_adds_story() -> None:
    context = _inn_context()
    events = ("You hit the Bandit for 6 damage.", "The Bandit misses you.")

    told = ground_combat_narration(context, "The bandit reels into a table, snarling.", events)
    assert (
        told
        == "You hit the Bandit for 6 damage. The Bandit misses you.\n\nThe bandit reels into a table, snarling."
    )

    copied = ground_combat_narration(
        context, "You hit the Bandit for 6 damage. The bandit reels into a table.", events
    )
    assert copied is not None and copied.count("6 damage") == 1

    ledger = "You hit the Bandit for 6 damage. The Bandit misses you."
    assert ground_combat_narration(context, "You then stab the Bartender.", events) == ledger
    assert (
        ground_combat_narration(context, "You then stab the Bartender. The bandit snarls.", events)
        == f"{ledger}\n\nThe bandit snarls."
    )
    assert (
        ground_combat_narration(context, "", events)
        == "You hit the Bandit for 6 damage. The Bandit misses you."
    )


def test_combat_transition_sanitizer_stops_before_resolved_exchange() -> None:
    unsafe = (
        "Mira closes the distance and raises her blade. "
        "The guard blocks her strike and forces her backward. Another soldier attacks."
    )
    assert combat_transition_violations(unsafe) == (
        "resolved hit or defense",
        "resolved impact or forced movement",
        "unregistered attacker",
    )
    assert (
        safe_combat_transition(
            unsafe,
            hero_name="Mira",
            opponent_names=("Guard",),
        )
        == "Mira closes the distance and raises her blade."
    )


def test_combat_transition_sanitizer_has_deterministic_fallback() -> None:
    result = safe_combat_transition(
        "The guard hits Mira for six damage.",
        hero_name="Mira",
        opponent_names=("Guard",),
    )
    assert "You close on Guard" in result
    assert not combat_transition_violations(result)


def test_second_person_repair_removes_independent_protagonist() -> None:
    text = "Mira Voss signals to you, then Mira draws her blade."
    assert protagonist_identity_violations(text, "Mira Voss")
    assert safe_second_person_narration(text, "Mira Voss") == (
        "You signal, then you draw your blade."
    )


def test_prompt_marks_protagonist_as_player_and_hides_corrupt_npc_memory() -> None:
    hero = CharacterSnapshot(
        name="Mira Voss",
        role="protagonist",
        level=1,
        ancestry="Human",
        character_class="Rogue",
        backstory="A scout.",
        abilities=(),
        current_hp=9,
        max_hp=9,
        armor_class=14,
        skills=(),
        inventory=(),
        conditions=(),
    )
    context = CampaignContext(
        campaign_id=2,
        title="Arena",
        setting="A crowded arena",
        tone="heroic",
        characters=(hero,),
        turns=(),
        world=WorldSnapshot(
            current_location="Arena",
            active_objective="Advance",
            scene_summary="The crowd waits.",
            choices=(),
            npcs=("Mira Voss: hooded scout", "Arena Guard"),
        ),
        lore_documents=(),
    )
    _, prompt = build_dm_prompt(context, "Approach the guard", ())
    assert "PLAYER-CONTROLLED PROTAGONIST" in prompt
    assert '"you" and "your" mean Mira Voss' in prompt
    assert "Known NPCs: Arena Guard" in prompt
    assert "Known NPCs: Mira Voss" not in prompt
    _, world_prompt = build_world_update_messages(
        "You approach the guard.",
        context.world,
        protagonist="Mira Voss",
        party_names=("Mira Voss",),
    )
    assert "Known NPCs: Arena Guard" in world_prompt
    assert "Known NPCs: Mira Voss" not in world_prompt


def test_fight_lines_about_the_hero_read_as_you() -> None:
    lines = (
        "Vex hits Guard for 10 damage. Guard hits Vex for 6 damage. Vex misses Guard. "
        "Vex suffers 3 damage. Vex stabilizes. Vex fails a death save. Vex succeeds. "
        "Vex rolls 12. Vex slips. Vex tries again. Vex uses Second Wind. Vex restores 7 HP. Vex dies."
    )
    assert safe_second_person_narration(lines, "Vex") == (
        "You hit Guard for 10 damage. Guard hits you for 6 damage. You miss Guard. "
        "You suffer 3 damage. You stabilize. You fail a death save. You succeed. "
        "You roll 12. You slip. You try again. You use Second Wind. You restore 7 HP. You die."
    )


def test_second_person_repair_fixes_the_verbs_in_fight_results() -> None:
    from dndllm26.game.prompts import safe_second_person_narration

    text = (
        "Bandit hits Soak for 7 damage. Soak loses concentration and Bless ends. "
        "Soak recovers 2 HP. Soak regains Rage. Soak spends 1 hit dice. Soak becomes a wolf. "
        "Soak twists aside. Soak gains Inspiration. Soak survives the night. Soak casts Bless. "
        "Soak wakes up. Soak drops the torch."
    )
    fixed = safe_second_person_narration(text, "Soak")
    for verb in (
        "lose",
        "recover",
        "regain",
        "spend",
        "become",
        "twist",
        "gain",
        "survive",
        "cast",
        "wake",
        "drop",
    ):
        assert f"you {verb} " in fixed.replace("You ", "you ") or fixed.endswith(f"you {verb}.")
    assert "loses" not in fixed and "becomes" not in fixed


def test_any_verb_agrees_after_the_name_becomes_you() -> None:
    from dndllm26.game.prompts import safe_second_person_narration as fix

    assert fix("Vex throws down the blade and surrenders to the guard.", "Vex") == (
        "You throw down the blade and surrender to the guard."
    )
    assert (
        fix("Vex watches the door. Vex goes quiet.", "Vex") == "You watch the door. You go quiet."
    )
    assert fix("Then Vex hurries on.", "Vex") == "Then you hurry on."


def test_you_as_an_object_or_before_adverbs_is_left_alone() -> None:
    from dndllm26.game.prompts import safe_second_person_narration as fix

    assert fix("The guard gives Vex orders.", "Vex") == "The guard gives you orders."
    assert fix("Vex always guesses.", "Vex") == "You always guess."
    assert fix("Vex passes the gate.", "Vex") == "You pass the gate."
    assert fix("You cross the square.", "Vex") == "You cross the square."


def test_dialogue_and_before_you_are_left_alone() -> None:
    from dndllm26.game.prompts import safe_second_person_narration as fix

    assert fix('"Listen, you dogs," Vex snarls.', "Mara") == '"Listen, you dogs," Vex snarls.'
    assert fix("Before you stands a gate.", "Vex") == "Before you stands a gate."
    assert fix('Heart pounding, Vex watches. "Go," she says.', "Vex") == (
        'Heart pounding, you watch. "Go," she says.'
    )


AUCTION = (
    'Marlon hands the painting to Elric, the auctioneer. "This is a rare view of the gorge, ladies and '
    'gentlemen!" Elric calls. A moment passes, and a middle-aged nobleman raises his hand, bidding 300 '
    "gold pieces. Elric looks around the room, his eyes resting on you for a moment before continuing, "
    '"Do I hear 350?"\n\n"Here\'s 350!" shouts a woman in green.'
)


def test_a_scene_in_which_somebody_says_this_is_stays_whole() -> None:
    assert trim_dm_text(AUCTION) == AUCTION


def test_neither_does_here_is_or_this_is_my_cellar() -> None:
    told = (
        '"This is no business of yours, halfling," a voice growls from the dark.\n\nA group of '
        "adventurers, led by a burly dwarf named Thrain, exchange glances but continue their digging, "
        "undeterred by your presence.\n\nThrain, eyeing you with suspicion, says, "
        '"We have a map, and the map says dig."'
    )
    assert trim_dm_text(told) == told


def test_a_preface_is_still_taken_off() -> None:
    from dndllm26.game.text import strip_dm_meta_output

    scene = "Rain drums on the roof of the Dead Rat. " * 5
    for preface in ("Here is a possible first DM message:", "Sure! Here's an opening for you:"):
        assert strip_dm_meta_output(f'{preface} "{scene.strip()}"') == scene.strip()
    assert (
        strip_dm_meta_output("Here is the scene: Rain drums on the roof.")
        == "Rain drums on the roof."
    )
    assert strip_dm_meta_output('This is it: the gate. "Open up!"').startswith("This is it")


def test_the_second_verb_agrees_too() -> None:
    line = "Cora Thistledown twists aside and takes only half (Uncanny Dodge)."
    told = safe_second_person_narration(line, "Cora Thistledown")
    assert told == "You twist aside and take only half (Uncanny Dodge)."


def test_nobody_checks_a_person_for_traps() -> None:
    offered = ["Check Grim for traps", "Check the map for traps", "Check the chest for traps",
               "Search the old passage for hidden traps", "Look for traps"]  # fmt: skip
    assert clean_choice_list(offered, limit=9) == offered[2:]
