from __future__ import annotations

import json
from collections.abc import AsyncIterator

# The package is "httpx2" and so is the module name. `import httpx` only worked
# by accident, because the unused `ollama` package pulls the old httpx in.
import httpx2
from pydantic import BaseModel, Field

from backend.config import settings
from backend.core.llm.base import Message, StreamChunk



class ModelInfo(BaseModel):
    """Information about a model."""
    
    ref: str = Field(..., description="The model reference (name or tag)")
    capabilities: list[str] = Field(..., description="The capabilities of the model")
    parameter_size: str | None = Field(default=None, description="The parameter size of the model, if known")
    quant: str | None = Field(default=None, description="The quantization of the model, if known")
    context_length: int | None = Field(default=None, description="The context length of the model, if known")

def parse_show(ref, data: dict) -> ModelInfo:
    """Parse the response from the Ollama show API into a ModelInfo object."""
    return ModelInfo(
        ref=ref,
        capabilities=data.get("capabilities", []),
        parameter_size=data.get("details", {}).get("parameter_size"),
        quant=data.get("details", {}).get("quant"),
        
        context_length=data.get("details", {}).get("context_length"),
    )

class OllamaSource:
    """Talk to a local Ollama server (default http://localhost:11434)."""

    def __init__(self) -> None:
        """Initialize the OllamaSource."""
        self.base_url = settings.ollama_base_url

    async def show(self, ref: str) -> ModelInfo:
        """Return information about a model."""
        url = f"{self.base_url}/api/show"
        payload = {"model": ref}
        async with httpx2.AsyncClient() as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return parse_show(ref, data)


