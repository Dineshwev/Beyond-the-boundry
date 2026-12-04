"""Configuration and safety guardrails for the Multi-Agent Research Sandbox."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from sandbox.prompts import PHYSICS_DEFAULT_QUESTION, SUPPORTED_MODES, get_prompt_profile

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - fallback when running dry-run before pip install
    def load_dotenv(*_args, **_kwargs) -> bool:
        return False


HARD_MAX_ROUNDS: int = 5
DEFAULT_MAX_ROUNDS: int = 3
DEFAULT_RATE_LIMIT_DELAY: float = 10.0
MIN_LIVE_RATE_LIMIT_DELAY: float = 0.5
DEFAULT_MAX_CONTEXT_CHARS: int = 60_000
DEFAULT_MODE: str = "physics"

DEFAULT_OPENROUTER_MODEL: str = "openrouter/free"
DEFAULT_GEMINI_MODEL: str = "gemini-2.5-flash"
DEFAULT_GROQ_MODEL: str = "openai/gpt-oss-120b"

PLACEHOLDER_KEY_PREFIXES = ("your_", "replace_", "changeme", "sk-placeholder")


class ConfigurationError(ValueError):
    """Raised when required configuration or safety constraints are invalid."""


def _is_valid_api_key(value: str) -> bool:
    cleaned = (value or "").strip()
    if not cleaned:
        return False
    lowered = cleaned.lower()
    return not any(lowered.startswith(prefix) for prefix in PLACEHOLDER_KEY_PREFIXES)


def _validate_required_api_key(env_name: str, value: str) -> None:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ConfigurationError(
            f"Missing {env_name}. Copy .env.example to .env and set {env_name}."
        )
    lowered = cleaned.lower()
    if any(lowered.startswith(prefix) for prefix in PLACEHOLDER_KEY_PREFIXES):
        raise ConfigurationError(
            f"{env_name} still contains a placeholder value. "
            f"Please replace it in your .env file with a real API key."
        )


@dataclass(frozen=True)
class SandboxConfig:
    """Validated runtime configuration for a research debate session."""

    gemini_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    openrouter_model: str = DEFAULT_OPENROUTER_MODEL
    gemini_model: str = DEFAULT_GEMINI_MODEL
    groq_model: str = DEFAULT_GROQ_MODEL
    max_rounds: int = DEFAULT_MAX_ROUNDS
    rate_limit_delay: float = DEFAULT_RATE_LIMIT_DELAY
    max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS
    input_path: Path = Path("inputs")
    output_path: Path = Path("research_log.md")
    runs_dir: Path | None = None
    mode: str = DEFAULT_MODE
    research_question: str = PHYSICS_DEFAULT_QUESTION
    dry_run: bool = False

    @property
    def has_openrouter_key(self) -> bool:
        return _is_valid_api_key(self.openrouter_api_key)

    @property
    def has_gemini_key(self) -> bool:
        return _is_valid_api_key(self.gemini_api_key)

    def validate(self) -> None:
        """Enforce API safety, mode validity, loop caps, and rate-limit guardrails."""
        if self.mode not in SUPPORTED_MODES:
            raise ConfigurationError(
                f"Unsupported mode {self.mode!r}. Expected one of: {', '.join(SUPPORTED_MODES)}."
            )

        if self.max_rounds < 1:
            raise ConfigurationError("max_rounds must be at least 1.")
        if self.max_rounds > HARD_MAX_ROUNDS:
            raise ConfigurationError(
                f"max_rounds={self.max_rounds} exceeds the hard safety cap "
                f"(HARD_MAX_ROUNDS={HARD_MAX_ROUNDS}) designed to prevent runaway loops "
                "and API quota exhaustion."
            )

        if self.rate_limit_delay < 0:
            raise ConfigurationError("rate_limit_delay must be non-negative.")
        if not self.dry_run and self.rate_limit_delay < MIN_LIVE_RATE_LIMIT_DELAY:
            raise ConfigurationError(
                f"In live API mode, rate_limit_delay must be at least "
                f"{MIN_LIVE_RATE_LIMIT_DELAY}s to protect API quotas."
            )

        if self.max_context_chars < 500:
            raise ConfigurationError("max_context_chars must be at least 500.")

        if not self.dry_run:
            _validate_required_api_key("GROQ_API_KEY", self.groq_api_key)
            if not (self.has_openrouter_key or self.has_gemini_key):
                raise ConfigurationError(
                    "Agent 1 requires at least one valid API key: set OPENROUTER_API_KEY (primary) "
                    "and/or GEMINI_API_KEY (automatic fallback) in your .env file."
                )


def _parse_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(f"Environment variable {name} must be an integer, got: {raw!r}") from exc


def _parse_float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(f"Environment variable {name} must be a number, got: {raw!r}") from exc


def load_config(
    *,
    env_file: Path | str | None = ".env",
    input_path: Path | str = "inputs",
    output_path: Path | str = "research_log.md",
    runs_dir: Path | str | None = None,
    mode: str = DEFAULT_MODE,
    max_rounds: int | None = None,
    rate_limit_delay: float | None = None,
    openrouter_model: str | None = None,
    gemini_model: str | None = None,
    groq_model: str | None = None,
    research_question: str | None = None,
    dry_run: bool = False,
) -> SandboxConfig:
    """Load configuration from .env and apply explicit CLI overrides."""
    if env_file is not None:
        env_path = Path(env_file)
        if env_path.exists():
            load_dotenv(dotenv_path=env_path, override=False)

    normalized_mode = (mode or DEFAULT_MODE).strip().lower()
    try:
        profile = get_prompt_profile(normalized_mode)
    except ValueError as exc:
        raise ConfigurationError(str(exc)) from exc

    resolved_max_rounds = (
        max_rounds
        if max_rounds is not None
        else _parse_int_env("MAX_ROUNDS", DEFAULT_MAX_ROUNDS)
    )
    resolved_delay = (
        rate_limit_delay
        if rate_limit_delay is not None
        else _parse_float_env("RATE_LIMIT_DELAY_SECONDS", DEFAULT_RATE_LIMIT_DELAY)
    )
    resolved_max_chars = _parse_int_env("MAX_CONTEXT_CHARS", DEFAULT_MAX_CONTEXT_CHARS)

    config = SandboxConfig(
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", "").strip(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        openrouter_model=(
            openrouter_model or os.getenv("OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL
        ).strip(),
        gemini_model=(gemini_model or os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip(),
        groq_model=(groq_model or os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODEL).strip(),
        max_rounds=resolved_max_rounds,
        rate_limit_delay=resolved_delay,
        max_context_chars=resolved_max_chars,
        input_path=Path(input_path),
        output_path=Path(output_path),
        runs_dir=Path(runs_dir) if runs_dir is not None else None,
        mode=normalized_mode,
        research_question=research_question or profile.default_research_question,
        dry_run=dry_run,
    )
    config.validate()
    return config
