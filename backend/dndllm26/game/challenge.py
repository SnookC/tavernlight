"""How dangerous each monster is by the book: the challenge ratings of the System Reference Document
5.2.1 (CC-BY-4.0). Spells that change a shape go by them."""

from __future__ import annotations

_BY_RATING: dict[float, str] = {
    0: (
        "awakened_shrub baboon badger bat cat commoner crab deer eagle frog giant_fire_beetle "
        "goat hawk homunculus hyena jackal lemure lizard owl piranha rat raven scorpion spider "
        "vulture weasel"
    ),
    0.125: (
        "bandit blood_hawk camel cultist flying_snake giant_crab giant_rat giant_weasel "
        "goblin_minion guard kobold mastiff merfolk mule noble pony stirge venomous_snake"
    ),
    0.25: (
        "axe_beak blink_dog boar constrictor_snake draft_horse dretch elk giant_badger giant_bat "
        "giant_centipede giant_frog giant_lizard giant_owl giant_venomous_snake giant_wolf_spider "
        "goblin grimlock panther pseudodragon pteranodon riding_horse skeleton sprite "
        "steam_mephit swarm_of_bats swarm_of_rats swarm_of_ravens violet_fungus wolf zombie"
    ),
    0.5: (
        "ape black_bear cockatrice crocodile darkmantle dust_mephit giant_goat giant_seahorse "
        "giant_wasp gnoll gray_ooze hobgoblin ice_mephit insect_swarm lizardfolk magma_mephit "
        "magmin orc reef_shark rust_monster sahuagin satyr scout shadow thug troll_limb warhorse "
        "warhorse_skeleton worg"
    ),
    1: (
        "animated_armor brass_dragon_wyrmling brown_bear bugbear copper_dragon_wyrmling death_dog "
        "dire_wolf dryad ghoul giant_eagle giant_hyena giant_octopus giant_spider giant_toad "
        "giant_vulture goblin_boss harpy hippogriff imp lion pirate quasit specter "
        "sphinx_of_wonder spy swarm_of_piranhas tiger"
    ),
    2: (
        "allosaurus ankheg awakened_tree azer bandit_captain berserker black_dragon_wyrmling "
        "bronze_dragon_wyrmling centaur cultist_fanatic druid ettercap gargoyle gelatinous_cube "
        "ghast giant_boar giant_constrictor giant_elk gibbering_mouther green_dragon_wyrmling "
        "grick griffon hunter_shark merrow mimic minotaur_skeleton ochre_jelly ogre ogre_zombie "
        "pegasus plesiosaurus polar_bear priest rhinoceros saber_toothed_tiger sea_hag "
        "silver_dragon_wyrmling swarm_of_venomous_snakes wererat white_dragon_wyrmling "
        "will_o_wisp"
    ),
    3: (
        "ankylosaurus basilisk bearded_devil blue_dragon_wyrmling bugbear_stalker doppelganger "
        "giant_scorpion gold_dragon_wyrmling green_hag hell_hound hobgoblin_captain killer_whale "
        "knight manticore minotaur mummy nightmare owlbear phase_spider vampire_familiar veteran "
        "werewolf wight winter_wolf"
    ),
    4: (
        "archelon black_pudding chuul couatl dragon_wyrmling elephant ettin ghost guard_captain "
        "hippopotamus incubus lamia succubus wereboar weretiger"
    ),
    5: (
        "air_elemental barbed_devil bulette earth_elemental fire_elemental flesh_golem "
        "giant_crocodile giant_shark gladiator gorgon half_dragon hill_giant night_hag otyugh "
        "roper salamander shambling_mound triceratops troll unicorn vampire_spawn water_elemental "
        "werebear wraith xorn"
    ),
    6: (
        "chimera drider invisible_stalker mage mammoth medusa pirate_captain vrock wyvern "
        "young_brass_dragon young_white_dragon"
    ),
    7: (
        "giant_ape oni shield_guardian stone_giant young_black_dragon young_copper_dragon"
    ),
    8: (
        "assassin chain_devil cloaker frost_giant hezrou hydra spirit_naga tyrannosaurus_rex "
        "young_bronze_dragon young_green_dragon"
    ),
    9: (
        "bone_devil clay_golem cloud_giant fire_giant glabrezu treant young_blue_dragon "
        "young_silver_dragon"
    ),
    10: (
        "aboleth deva guardian_naga stone_golem young_dragon young_gold_dragon"
    ),
    11: (
        "behir djinni efreeti horned_devil remorhaz roc sphinx_of_lore"
    ),
    12: (
        "archmage erinyes"
    ),
    13: (
        "adult_brass_dragon adult_white_dragon nalfeshnee rakshasa storm_giant vampire"
    ),
    14: (
        "adult_black_dragon adult_copper_dragon ice_devil"
    ),
    15: (
        "adult_bronze_dragon adult_green_dragon mummy_lord purple_worm"
    ),
    16: (
        "adult_blue_dragon adult_silver_dragon iron_golem marilith planetar"
    ),
    17: (
        "adult_dragon adult_gold_dragon dragon_turtle sphinx_of_valor"
    ),
    19: (
        "balor"
    ),
    20: (
        "ancient_brass_dragon ancient_white_dragon pit_fiend"
    ),
    21: (
        "ancient_black_dragon ancient_copper_dragon lich solar"
    ),
    22: (
        "ancient_bronze_dragon ancient_green_dragon"
    ),
    23: (
        "ancient_blue_dragon ancient_silver_dragon kraken"
    ),
    24: (
        "ancient_gold_dragon ancient_red_dragon"
    ),
    30: (
        "tarrasque"
    ),
}  # fmt: skip

CHALLENGE: dict[str, float] = {
    key: rating for rating, keys in _BY_RATING.items() for key in keys.split()
}  # fmt: skip
