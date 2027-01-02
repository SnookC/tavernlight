"""“I need a hand,” said the sergeant, and two scenes later the hero had killed him, because a stranger with a scar had asked who was there."""

from dndllm26.game.combat import assess_combat

SERGEANT = ["Sergeant Rainbird"]
BEFORE = "Sergeant Rainbird’s eyes widen with relief as you approach. “Thank the gods, I was starting to lose hope,” he says."
SCENE = (
    "A group of men in rough cloaks sit around a fire. A burly man with a scar turns and spots you. “Who's this?” he growls, "
    "stepping forward with a menacing glare. “We don't take kindly to intruders.”"
)


def test_somebody_wary_of_an_ambush_does_not_make_one() -> None:
    move = (
        "I follow the tracks silently, my instincts guiding me through the forest, wary of ambush."
    )
    assert not assess_combat(move, SCENE, known_npcs=SERGEANT, context_text=BEFORE).starts
    for move in ("I watch for an ambush.", "I expect the ambush behind the trees."):
        assert not assess_combat(move, known_npcs=SERGEANT, context_text=BEFORE).starts
    assert assess_combat("I ambush the bandits at the fire.", known_npcs=SERGEANT).starts


def test_the_one_who_asked_for_help_is_not_the_foe() -> None:
    fight = assess_combat("I draw my sword and attack!", SCENE, known_npcs=SERGEANT, context_text=BEFORE)  # fmt: skip
    assert "Sergeant Rainbird" not in fight.display_names
    betrayed = assess_combat("I attack Sergeant Rainbird.", known_npcs=SERGEANT, context_text=BEFORE)  # fmt: skip
    assert betrayed.display_names == ("Sergeant Rainbird",)
