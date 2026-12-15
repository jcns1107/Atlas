


from backend.services.hardware.recommend import estimate_model_memory, recommend_models, model_catalog, estimate_model_memory
from backend.services.hardware.recommend import model_catalog

PROFILE_16GB = {
    "ram_total_bytes": 16 * 10**9,
    "ram_available_bytes": 0,
    "cpu_physical": 4,
    "cpu_logical": 8,
}


MODEL = model_catalog[0]                      # qwen3:1.7b
TAG = MODEL.ollamatag
NEED = int(estimate_model_memory(MODEL) * 10**9)

PROFILE_CONFORTABLE_0_65 = {
    "ram_total_bytes": NEED / 0.65 + 1000,
    "ram_available_bytes": 0,
    "cpu_physical": 4,
    "cpu_logical": 8,
}

PROFILE_TIGHT_0_65 = {
    "ram_total_bytes": NEED / 0.65 - 1000,
    "ram_available_bytes": 0,
    "cpu_physical": 4,
    "cpu_logical": 8,
}

PROFILE_TIGHT_0_80 = {
    "ram_total_bytes": NEED / 0.80 - 1000,
    "ram_available_bytes": 0,
    "cpu_physical": 4,
    "cpu_logical": 8,
}

PROFILE_TOO_LARGE_0_80 = {
    "ram_total_bytes": NEED / 0.80 - 1000,
    "ram_available_bytes": 0,
    "cpu_physical": 4,
    "cpu_logical": 8,
}

def by_tag(result):
    #The result is a list, a dict keyed by tag lets you write results ["qwen3:4b"]
    return {model["tag"]: model for model in result}


def test_installed_flag():
    result = by_tag(recommend_models(PROFILE_16GB, installed=["qwen3:4b"]))
    assert result["qwen3:4b"]["installed"] is True
    assert result["qwen3:8b"]["installed"] is False

def fit_with_ram(ram_total_bytes):
    """The badge MODEL gets on a machine with this much RAM."""
    result = by_tag(recommend_models({"ram_total_bytes": ram_total_bytes}, []))
    return result[TAG]["fit"]

def test_fit_boundaries():
    # 65% line: comfortable vs tight
    assert fit_with_ram(NEED / 0.65 + 1000) == "comfortable"
    assert fit_with_ram(NEED / 0.65 - 1000) == "tight"
    # 80% line: tight vs too_large
    assert fit_with_ram(NEED / 0.80 + 1000) == "tight"
    assert fit_with_ram(NEED / 0.80 - 1000) == "too_large"