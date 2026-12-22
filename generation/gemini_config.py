"""
Centralized Gemini Model Configuration, Key Management, and Generation Profiles.

Single source of truth for:
- Profiles: "standard" (default) and "free" (strict quota preservation)
- Generation Knobs:
  - GROUND_CANDIDATES
  - SCRIPT_CANDIDATES_FIRST
  - SCRIPT_CANDIDATES_REPAIR
  - STAGE_ROUNDS
  - MAX_SCRIPT_ROUNDS
  - FRESH_STARTS
  - CONCEPT_COUNT
  - ARCHITECT_REVIEW
  - THINKING_LEVEL_FALLBACK
  - SCRIPT_MODELS
  - STOP_ON_429
  - TIMEOUT_SECONDS (stays 90s in both)
- Secret masking (showing at most the first 4 characters)
- Native google-genai SDK configuration
"""

import os
from dataclasses import dataclass
from typing import List, Optional


def _load_env_file(force: bool = False):
    """Loads .env file into os.environ if present and keys not already set (or if force=True)."""
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip('"').strip("'")
                        if k and (force or k not in os.environ or not os.environ[k]):
                            os.environ[k] = v
        except Exception:
            pass


_load_env_file()


def mask_secret(secret: Optional[str]) -> str:
    """Masks sensitive strings like API keys. Shows at most the first 4 characters."""
    if not secret:
        return "[NOT SET]"
    s = str(secret).strip()
    if len(s) <= 4:
        return "****"
    return f"{s[:4]}...****"


def _clean_models(model_str: str) -> List[str]:
    """Parses a comma-separated model string, strips whitespace, and removes preview models."""
    models = []
    for m in model_str.split(","):
        cleaned = m.strip()
        if not cleaned:
            continue
        if cleaned.startswith("models/"):
            cleaned = cleaned[len("models/"):]
        if "preview" in cleaned.lower():
            continue
        if cleaned not in models:
            models.append(cleaned)
    return models


DEFAULT_SCRIPT_MODELS = "gemini-3.6-flash,gemini-3.8-flash,gemini-3.1-flash-lite"
DEFAULT_REQUIREMENT_MODELS = "gemini-3.1-flash-lite,gemini-3.6-flash"


@dataclass(frozen=True)
class GeminiProfileConfig:
    name: str
    concept_count: int
    ground_candidates: int
    script_candidates_first: int
    script_candidates_repair: int
    stage_rounds: int
    max_script_rounds: int
    fresh_starts: int
    enable_architect_review: bool
    enable_thinking_fallback: bool
    script_models: List[str]
    stop_on_429: bool
    timeout_seconds: int = 90


STANDARD_PROFILE = GeminiProfileConfig(
    name="standard",
    concept_count=4,
    ground_candidates=4,
    script_candidates_first=3,
    script_candidates_repair=2,
    stage_rounds=3,
    max_script_rounds=4,
    fresh_starts=2,
    enable_architect_review=True,
    enable_thinking_fallback=True,
    script_models=["gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.1-flash-lite"],
    stop_on_429=False,
    timeout_seconds=90,
)

FREE_PROFILE = GeminiProfileConfig(
    name="free",
    concept_count=1,
    ground_candidates=1,
    script_candidates_first=1,
    script_candidates_repair=1,
    stage_rounds=2,
    max_script_rounds=2,
    fresh_starts=0,
    enable_architect_review=False,
    enable_thinking_fallback=False,
    script_models=["gemini-3.6-flash", "gemini-3.1-flash-lite"],
    stop_on_429=True,
    timeout_seconds=90,
)


def get_active_profile() -> GeminiProfileConfig:
    """Returns the profile configured via ARCHAI_GEMINI_PROFILE in .env or os.environ."""
    _load_env_file()
    p_name = os.environ.get("ARCHAI_GEMINI_PROFILE", "standard").strip().lower()
    return FREE_PROFILE if p_name == "free" else STANDARD_PROFILE


def get_script_models() -> List[str]:
    """Returns the ordered list of script generation models."""
    prof = get_active_profile()
    if prof.name == "free":
        return list(prof.script_models)
    _load_env_file()
    raw = os.environ.get("GEMINI_SCRIPT_MODELS", DEFAULT_SCRIPT_MODELS)
    res = _clean_models(raw)
    return res if res else list(STANDARD_PROFILE.script_models)


def get_requirement_models() -> List[str]:
    """Returns the ordered list of brief / requirement extraction models."""
    _load_env_file()
    raw = os.environ.get("GEMINI_REQUIREMENT_MODELS", DEFAULT_REQUIREMENT_MODELS)
    res = _clean_models(raw)
    return res if res else _clean_models(DEFAULT_REQUIREMENT_MODELS)


# Plain module-level lists preserved for external compatibility (e.g. config/gemini_config.py adapter)
SCRIPT_MODELS: List[str] = list(STANDARD_PROFILE.script_models)
REQUIREMENT_MODELS: List[str] = list(DEFAULT_REQUIREMENT_MODELS.split(","))
ACTIVE_MODELS: List[str] = SCRIPT_MODELS


class GeminiConfig:
    """Singleton helper for accessing active Gemini configuration."""

    @classmethod
    def get_api_key(cls) -> str:
        """Returns the configured API key from environment, freshly reloading from .env."""
        _load_env_file(force=True)
        from generation.ai_provider import active_key   # Gemini or Claude, as chosen in the admin console
        return active_key()

    @classmethod
    def get_masked_api_key(cls) -> str:
        """Returns masked API key for logging purposes (at most 4 visible chars)."""
        return mask_secret(cls.get_api_key())

    @classmethod
    def get_profile(cls) -> GeminiProfileConfig:
        return get_active_profile()

    @classmethod
    def get_script_models(cls) -> List[str]:
        return get_script_models()

    @classmethod
    def get_requirement_models(cls) -> List[str]:
        return get_requirement_models()

    @classmethod
    def get_model_cascade(cls, is_strong_task: bool = False) -> List[str]:
        if is_strong_task:
            return get_script_models()
        return get_requirement_models()
