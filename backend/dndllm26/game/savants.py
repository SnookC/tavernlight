"""The wizard's Savant feature (2024): two spells of the school for nothing at level 3, and one more with each
new level of spell slots."""

from __future__ import annotations

SCHOOLS = {
    "abjuration": frozenset(
        """mage_armor alarm protection_from_evil shield arcane_lock counterspell dispel_magic glyph_of_warding
        magic_circle nondetection protection_from_energy remove_curse banishment private_sanctum resilient_sphere
        planar_binding contingency globe_of_invulnerability guards_and_wards symbol antimagic_field mind_blank
        imprisonment prismatic_wall""".split()
    ),
    "divination": frozenset(
        """comprehend_languages detect_magic identify augury detect_thoughts locate_object mind_spike see_invisibility
        clairvoyance sending tongues divination locate_creature contact_other_plane legend_lore scrying
        telepathic_bond true_seeing foresight arcane_eye""".split()
    ),
    "evocation": frozenset(
        """thunderwave witch_bolt burning_hands chromatic_orb magic_missile acid_arrow continual_flame darkness
        gust_of_wind scorching_ray shatter fireball lightning_bolt tiny_hut fire_shield ice_storm vitriolic_sphere
        wall_of_fire arcane_hand cone_of_cold wall_of_force wall_of_stone chain_lightning freezing_sphere sunbeam
        wall_of_ice arcane_sword delayed_blast_fireball forcecage prismatic_spray sunburst meteor_swarm""".split()
    ),
    "illusion": frozenset(
        """color_spray disguise_self illusory_script silent_image arcanists_magic_aura blur invisibility magic_mouth
        mirror_image phantasmal_force fear hypnotic_pattern major_image phantom_steed greater_invisibility
        hallucinatory_terrain phantasmal_killer creation dream mislead seeming programmed_illusion mirage_arcane
        project_image simulacrum weird""".split()
    ),
}


def free_pages(path: str, level: int, top: int) -> int:
    """How many spells of the school a wizard of this path and level has had for nothing."""
    return 2 + max(0, top - 2) if path in SCHOOLS and level >= 3 else 0
