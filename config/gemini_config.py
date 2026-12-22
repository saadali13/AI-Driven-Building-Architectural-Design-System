"""
Backward-compatibility adapter redirecting to generation.gemini_config.
"""

from generation.gemini_config import (
    GeminiConfig,
    mask_secret,
    get_script_models,
    get_requirement_models,
    SCRIPT_MODELS,
    REQUIREMENT_MODELS,
    ACTIVE_MODELS,
)

__all__ = [
    "GeminiConfig",
    "mask_secret",
    "get_script_models",
    "get_requirement_models",
    "SCRIPT_MODELS",
    "REQUIREMENT_MODELS",
    "ACTIVE_MODELS",
]
