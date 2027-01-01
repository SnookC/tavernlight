from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy.engine import Engine

from dndllm26.core.settings import Settings

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService
    from dndllm26.rag.store import RagStore
    from dndllm26.rag.worker import LoreIndexWorker
    from dndllm26.rehearsal.lessons import LessonBook
    from dndllm26.rehearsal.night import Rehearsals
    from dndllm26.rehearsal.notebook import Notebook
    from dndllm26.storyteller.service import Storyteller


@dataclass(slots=True)
class AppResources:
    settings: Settings
    engine: Engine
    models: "ModelService"
    rag: "RagStore"
    lore_worker: "LoreIndexWorker"
    narration_style: str = "balanced"
    storyteller: "Storyteller | None" = None
    lessons: "LessonBook | None" = None  # what the storyteller has learned
    notebook: "Notebook | None" = None  # its last scenes, as first written
    rehearsals: "Rehearsals | None" = None
