"""Hardware-aware model recommendations (Phase 3, Step 1).

Answers "which models could this machine run?" with no network calls: read the
machine with psutil, estimate each catalog model's memory (weights + KV cache
for the context window + runtime overhead) and give it a fit badge:
"comfortable", "tight" or "too_large".

  - system_profile()   -> RAM (bytes) and CPU cores of this machine.
  - estimate_model_memory(model) -> rough GiB needed to load one model.
  - recommend_models(profile, installed, num_ctx) -> the catalog with badges,
    in the shape GET /api/models/recommend returns (GUIDE_PHASE_3.md, Part 3).

The catalog is hand-written: Ollama has no documented API to browse its library,
so sizes are copied from https://ollama.com/library. Installed models get exact
numbers later from /api/show (Step 2).
"""

from __future__ import annotations

from pydantic import BaseModel

from backend.config import settings


class model_catalog_entry(BaseModel):
    name: str
    ollamatag: str
    params: str
    approx_gb_needed: float
    num_ctx: int


model_catalog = [
    model_catalog_entry(
        name="qwen3:1.7b",
        ollamatag="qwen3:1.7b",
        params="1.7B",
        approx_gb_needed=1.4,
        num_ctx=settings.ollama_num_ctx,
    ),
    model_catalog_entry(
        name="qwen3:4b",
        ollamatag="qwen3:4b",
        params="4B",
        approx_gb_needed=2.5,
        num_ctx=settings.ollama_num_ctx,
    ),
    model_catalog_entry(
        name="qwen3:8b",
        ollamatag="qwen3:8b",
        params="8B",
        approx_gb_needed=5.2,
        num_ctx=settings.ollama_num_ctx,
    ),
    model_catalog_entry(
        name="qwen3:14b",
        ollamatag="qwen3:14b",
        params="14B",
        approx_gb_needed=9.3,
        num_ctx=settings.ollama_num_ctx,
    ),
    model_catalog_entry(
        name="gemma4:12b",
        ollamatag="gemma4:12b",
        params="12B",
        approx_gb_needed=8,
        num_ctx=settings.ollama_num_ctx,
    ),
    model_catalog_entry(
        name="gpt-oss:20b",
        ollamatag="gpt-oss:20b",
        params="20B",
        approx_gb_needed=14,
        num_ctx=settings.ollama_num_ctx,
    ),
]


def system_profile() -> dict:
    """Return a snapshot of the machine's RAM (bytes) and CPU cores."""
    import psutil

    mem = psutil.virtual_memory()
    return {
        "ram_total_bytes": mem.total,
        "ram_available_bytes": mem.available,
        # cpu_count(logical=False) can return None on some systems.
        "cpu_physical": psutil.cpu_count(logical=False),
        "cpu_logical": psutil.cpu_count(logical=True),
    }


def estimate_model_memory(model: model_catalog_entry) -> float:
    """Estimate the GB needed to load a model: weights + KV cache + runtime overhead.

    Weights = the download size from the catalog. KV cache = num_ctx tokens at
    ~144 KiB each (qwen3:4b's figure from Lesson 2, used for every model).
    """
    overhead_gigabytes = 0.7  # You can adjust this if you want to account for additional overhead

    # shortcut: one KiB-per-token figure for all models; use /api/show layer counts once installed.
    context_window_overhead = model.num_ctx * 144 * 1024 / (10**9)  # Convert KiB to GB

    # The GGUF download size is the weights' size in memory.
    memory_gigabytes = model.approx_gb_needed

    recommendation = (
        memory_gigabytes + overhead_gigabytes + context_window_overhead
    )  # Add overhead if specified

    return round(recommendation, 2)


def recommend_models(profile: dict, installed: list[str]) -> list[dict]:
    """Return every catalog model with its memory estimate and fit badge."""
    # Available RAM changes every second, so we use total RAM for stable badges.
    total_ram = profile["ram_total_bytes"]
    recommendations = []
    for model in model_catalog:
        # estimate_model_memory returns GB (10**9 bytes); the contract wants bytes.
        estimated_bytes = int(estimate_model_memory(model) * 10**9)
        if estimated_bytes <= total_ram * 0.65:
            fit = "comfortable"
        elif estimated_bytes <= total_ram * 0.8:  # Allow some buffer
            fit = "tight"
        else:
            fit = "too_large"

        recommendations.append(
            {
                "name": model.name,
                "tag": model.ollamatag,
                "params": model.params,
                "est_bytes": estimated_bytes,
                "fit": fit,
                "installed": model.ollamatag in installed,
            }
        )
    return recommendations
