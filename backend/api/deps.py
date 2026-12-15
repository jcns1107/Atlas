"""Shared objects the API routes depend on."""

from __future__ import annotations

from functools import lru_cache
from typing import Any, cast

import httpx2
from huggingface_hub import ModelInfo

from backend.config import DATA_DIR
from backend.core.conversations.store import ConversationStore
from backend.core.llm.base import ChatProvider
from backend.core.llm.ollama_provider import OllamaProvider
from backend.core.model_hub.OllamaSource import OllamaSource

# The one provider the whole app uses. Typed as the Protocol, so routes only see the interface.
provider: ChatProvider = OllamaProvider()
source: OllamaSource = OllamaSource()


@lru_cache
def get_store() -> ConversationStore:
    """Return the one shared ConversationStore."""

    return ConversationStore(DATA_DIR / "conversations")

def show(ref: str) -> ModelInfo:
    return ModelInfo(**source.show(ref))