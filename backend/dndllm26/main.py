from __future__ import annotations

from contextlib import asynccontextmanager, suppress
import logging
import sys
from typing import AsyncIterator

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlmodel import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from dndllm26 import __version__
from dndllm26.api.middleware import (
    LocalOnlyMiddleware,
    RequestContextMiddleware,
    RequestLimitsMiddleware,
)
from dndllm26.api.routes import router
from dndllm26.core.errors import AppError
from dndllm26.core.logging import configure_logging
from dndllm26.core.model_preferences import get_or_create_model_preferences, remember_model
from dndllm26.core.resources import AppResources
from dndllm26.core.settings import Settings
from dndllm26.db.models import Hero  # noqa: F401 - ensures SQLModel metadata is registered
from dndllm26.db.session import initialise_database
from dndllm26.game.adventure_guide import AdventureWorker
from dndllm26.game.chronicle import ChronicleWorker
from dndllm26.game.campaigns import grant_missing_starting_coins, seed_default_heroes
from dndllm26.game.openings import recover_openings
from dndllm26.game.play import recover_stale_operations
from dndllm26.llm.client import ModelService
from dndllm26.rag.store import RagStore
from dndllm26.rag.worker import LoreIndexWorker
from dndllm26.rehearsal.lessons import LessonBook
from dndllm26.rehearsal.night import Rehearsals
from dndllm26.rehearsal.notebook import Notebook
from dndllm26.storyteller.service import Storyteller
from dndllm26 import desktop
from dndllm26.vault import VaultWorker

logger = logging.getLogger(__name__)


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def create_app(
    settings: Settings | None = None,
    *,
    stage: tuple[ModelService, LessonBook, Notebook] | None = None,
) -> FastAPI:
    """The game. On a `stage` it shares the storyteller with the real one, and nothing else."""
    resolved_settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(resolved_settings.log_level)
        engine = initialise_database(resolved_settings)
        models = (
            stage[0]
            if stage
            else ModelService(
                resolved_settings,
                remember=resolved_settings.lore_index_dir.parent / "model_window.json",
            )
        )
        with Session(engine) as session:
            preference = get_or_create_model_preferences(session, resolved_settings)
        if not stage:
            models.configure_models(
                chat_model=preference.chat_model,
                utility_model=preference.utility_model,
                embed_model=preference.embed_model,
            )
        rag = RagStore(resolved_settings, models)
        worker = LoreIndexWorker(resolved_settings, engine, rag)
        resources = AppResources(
            settings=resolved_settings,
            engine=engine,
            models=models,
            rag=rag,
            lore_worker=worker,
            narration_style=preference.narration_style,
        )
        app.state.resources = resources

        def use(model: str) -> None:
            with Session(engine) as session:
                remember_model(session, resolved_settings, model)
            models.configure_models(
                chat_model=model, utility_model=model, embed_model=models.embed_model
            )

        if stage:
            app.state.on_stage = True
            _, resources.lessons, resources.notebook = stage
        else:
            home = resolved_settings.resolved_rehearsal_dir
            book = resources.lessons = LessonBook(home / "lessons.json")
            resources.notebook = Notebook(heard=lambda slips: book.count(models.chat_model, slips))
            resources.rehearsals = Rehearsals(
                home, resolved_settings, models, book, resources.notebook
            )
            resources.storyteller = Storyteller(
                resolved_settings.resolved_storyteller_dir, models, use
            )
            await resources.storyteller.start()
        with Session(engine) as session:
            seed_default_heroes(session)
            grant_missing_starting_coins(session)
        recovered = recover_stale_operations(engine)
        if recovered:
            logger.warning(
                "Recovered interrupted gameplay operations", extra={"duration_ms": recovered}
            )
        recovered_openings = recover_openings(engine)
        if recovered_openings:
            logger.warning(
                "Recovered interrupted campaign openings",
                extra={"duration_ms": recovered_openings},
            )
        await worker.start()
        adventure_worker = AdventureWorker(engine, resolved_settings, models, lore_worker=worker)
        await adventure_worker.start()
        chronicle_worker = ChronicleWorker(engine, models)
        await chronicle_worker.start()
        vault_worker = None
        vault_dir = resolved_settings.resolved_vault_dir
        if vault_dir is not None:
            vault_worker = VaultWorker(
                engine,
                vault_dir,
                resolved_settings.vault_sync_seconds,
                resolved_settings.resolved_upload_dir,
            )
            try:
                await vault_worker.start()
            except OSError:
                logger.exception("Could not start the Obsidian vault writer")
                vault_worker = None
        try:
            yield
        finally:
            if vault_worker is not None:
                with suppress(Exception):
                    await vault_worker.stop()
            with suppress(Exception):
                await adventure_worker.stop()
                await chronicle_worker.stop()
            with suppress(Exception):
                await worker.stop()
            with suppress(Exception):
                if resources.rehearsals is not None:
                    await resources.rehearsals.stop()
                if resources.storyteller is not None:
                    await resources.storyteller.stop()
            with suppress(Exception):
                if not stage:
                    await models.close()
            engine.dispose()
            app.state.resources = None

    app = FastAPI(
        title=desktop.APP_NAME,
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = resolved_settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )
    app.add_middleware(RequestLimitsMiddleware, settings=resolved_settings)
    app.add_middleware(LocalOnlyMiddleware, settings=resolved_settings)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(desktop.ActivityMiddleware)
    app.include_router(router, prefix="/api")
    app.include_router(desktop.router, prefix="/api")
    from dndllm26.api.routes.voice import router as voice_router
    from dndllm26.hearing import HearingService
    from dndllm26.voice import VoiceService

    app.include_router(voice_router, prefix="/api")
    app.state.voice = VoiceService(
        resolved_settings.resolve_path(resolved_settings.voice_dir),
        narrator=resolved_settings.voice_narrator,
        addon_requirements=desktop.APP_DIR / "requirements-voice.txt",
    )
    app.state.hearing = HearingService(
        resolved_settings.resolve_path(resolved_settings.voice_dir) / "hearing",
        addon_requirements=desktop.APP_DIR / "requirements-voice.txt",
    )

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": exc.code,
                "message": exc.message,
                "retryable": exc.retryable,
                "request_id": _request_id(request),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "code": "request_validation_error",
                "message": "The request did not satisfy the API contract.",
                "retryable": False,
                "request_id": _request_id(request),
                "errors": [
                    {
                        "type": error.get("type"),
                        "location": list(error.get("loc", ())),
                        "message": error.get("msg"),
                    }
                    for error in exc.errors()
                ],
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        codes = {
            404: "not_found",
            409: "conflict",
            413: "upload_too_large" if request.url.path == "/api/lore/upload" else "body_too_large",
            422: "validation_error",
        }
        message = (
            exc.detail if isinstance(exc.detail, str) else "The request could not be completed."
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": codes.get(exc.status_code, "http_error"),
                "message": message,
                "retryable": exc.status_code >= 500,
                "request_id": _request_id(request),
            },
            headers=exc.headers,
        )

    from dndllm26.game import style as gm_style

    gm_style.configure(resolved_settings.gm_style)
    # Must come last: the interface catches every path the API did not.
    desktop.mount_interface(app, resolved_settings.resolved_frontend_dist)
    return app


app = create_app()


def run() -> None:
    settings: Settings = app.state.settings
    uvicorn.run(
        "dndllm26.main:app",
        host=settings.api_host,
        port=settings.api_port,
        # Uvicorn reload uses a selector loop on Windows, which cannot spawn PDF workers.
        reload=settings.api_reload and sys.platform != "win32",
        log_config=None,
        proxy_headers=False,
        server_header=False,
        ws="none",
        limit_concurrency=32,
        timeout_graceful_shutdown=5,
    )


if __name__ == "__main__":
    run()
