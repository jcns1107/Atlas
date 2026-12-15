"""Model endpoints (GUIDE.md, Phases 1 & 3).

  - GET /api/models           -> names of the models pulled into Ollama (the chat
                                 picker uses this; [] when Ollama isn't running).
  - GET /api/models/recommend -> this machine's RAM/CPU, the context window the
                                 estimates assume, and catalog models with a fit
                                 badge (logic in backend/services/hardware/).

Routes stay thin: they call Ollama or a service and shape the JSON for the UI.
"""

from __future__ import annotations

import httpx2
from fastapi import APIRouter

from backend.api.deps import provider
from backend.config import settings
from backend.services.hardware.recommend import recommend_models, system_profile

router = APIRouter(tags=["models"])


@router.get("/models")
async def list_models() -> list[str]:
    """Return the names of the models the user has pulled into Ollama."""
    try:
        return await provider.list_models()
    except httpx2.ConnectError as exc:
        print(f"Ollama not reachable: {exc}")
        # Ollama not running yet — return an empty list, don't crash the page.
        return []


@router.get("/models/recommend")
async def recommend() -> dict:
    """Return this machine's specs and which catalog models fit it."""
    profile = system_profile()
    installed = await list_models()  # reuses the "Ollama is down -> []" handling
    return {
        "system": profile,
        "num_ctx": settings.ollama_num_ctx,
        "models": recommend_models(profile, installed),
    }
