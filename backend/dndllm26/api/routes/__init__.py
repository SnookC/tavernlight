from __future__ import annotations

from fastapi import APIRouter

from dndllm26.api.routes import (
    backups,
    catalog,
    campaigns,
    encounters,
    evening,
    health,
    heroes,
    lore,
    openings,
    play,
    rehearsal,
    settings,
    stories,
    storyteller,
)

router = APIRouter()
router.include_router(health.router)
router.include_router(campaigns.router)
router.include_router(openings.router)
router.include_router(heroes.router)
router.include_router(lore.router)
router.include_router(stories.router)
router.include_router(play.router)
router.include_router(encounters.router)
router.include_router(evening.router)
router.include_router(settings.router)
router.include_router(storyteller.router)
router.include_router(rehearsal.router)
router.include_router(catalog.router)
router.include_router(heroes.backgrounds_router)
router.include_router(backups.router)
