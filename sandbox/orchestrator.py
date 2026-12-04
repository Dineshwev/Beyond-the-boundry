"""Multi-turn debate orchestrator with strict round caps and rate-limit delays."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from sandbox.agents import PhysicsAgent
from sandbox.config import HARD_MAX_ROUNDS, SandboxConfig
from sandbox.input_loader import ResearchContextBundle
from sandbox.prompts import (
    build_lead_round_prompt,
    build_skeptic_round_prompt,
    build_synthesis_prompt,
    get_prompt_profile,
)

# Free-tier prompt budgets (keeps Groq requests safely under 8,000 TPM)
MAX_SKEPTIC_CONTEXT_CHARS: int = 4_000
MAX_SKEPTIC_TRANSCRIPT_CHARS: int = 3_500
MAX_SKEPTIC_LATEST_LEAD_CHARS: int = 4_500
MAX_LEAD_TRANSCRIPT_CHARS: int = 12_000


@dataclass(frozen=True)
class DebateRound:
    """One full turn of proposal/rebuttal (Agent 1) and peer review (Agent 2)."""

    round_number: int
    lead_response: str
    skeptic_response: str


@dataclass(frozen=True)
class DebateResult:
    """Complete output of a multi-agent research debate."""

    created_at_utc: str
    research_question: str
    lead_agent_name: str
    lead_model: str
    skeptic_agent_name: str
    skeptic_model: str
    max_rounds: int
    rate_limit_delay: float
    dry_run: bool
    source_names: tuple[str, ...]
    context_was_truncated: bool
    rounds: tuple[DebateRound, ...]
    synthesis_markdown: str
    lead_primary_model: str = ""
    lead_fallback_model: str = ""
    fallback_triggered: bool = False
    fallback_reason: str | None = None
    total_context_chars: int = 0
    mode: str = "physics"
    archive_timestamp: str = ""


class DebateOrchestrator:
    """Runs a bounded multi-turn research debate between Agent 1 and Agent 2."""

    def __init__(
        self,
        *,
        config: SandboxConfig,
        lead_agent: PhysicsAgent,
        skeptic_agent: PhysicsAgent,
        sleep_fn: Callable[[float], None] = time.sleep,
        progress_fn: Callable[[str], None] | None = None,
    ) -> None:
        config.validate()
        self._config = config
        self._profile = get_prompt_profile(config.mode)
        self._lead_agent = lead_agent
        self._skeptic_agent = skeptic_agent
        self._sleep = sleep_fn
        self._progress = progress_fn or print

    def run(self, context: ResearchContextBundle) -> DebateResult:
        """Execute up to config.max_rounds debate turns, then synthesize the report."""
        capped_rounds = min(self._config.max_rounds, HARD_MAX_ROUNDS)
        rounds: list[DebateRound] = []

        self._progress(
            f"Starting {self._profile.mode} debate: {capped_rounds} round(s), "
            f"rate-limit delay={self._config.rate_limit_delay:.1f}s, "
            f"sources={len(context.documents)}, context_chars={context.total_chars}"
        )

        for round_num in range(1, capped_rounds + 1):
            lead_transcript = _truncate_tail(
                _format_transcript(rounds, self._profile.lead_role, self._profile.skeptic_role),
                MAX_LEAD_TRANSCRIPT_CHARS,
            )

            self._progress(f"[Round {round_num}/{capped_rounds}] Querying {self._lead_agent.name}...")
            lead_prompt = build_lead_round_prompt(
                round_number=round_num,
                max_rounds=capped_rounds,
                research_question=self._config.research_question,
                context_text=context.combined_text,
                transcript_summary=lead_transcript,
                mode=self._profile.mode,
            )
            lead_reply = self._lead_agent.generate(self._profile.lead_system_prompt, lead_prompt)
            self._pause_for_rate_limit()

            skeptic_context = (
                _truncate_head(context.combined_text, MAX_SKEPTIC_CONTEXT_CHARS)
                if round_num == 1
                else f"Sources already reviewed in Round 1: {', '.join(context.source_names)}"
            )
            skeptic_transcript = _truncate_tail(
                _format_transcript(rounds, self._profile.lead_role, self._profile.skeptic_role),
                MAX_SKEPTIC_TRANSCRIPT_CHARS,
            )
            skeptic_latest_lead = _truncate_head(lead_reply, MAX_SKEPTIC_LATEST_LEAD_CHARS)

            self._progress(f"[Round {round_num}/{capped_rounds}] Querying {self._skeptic_agent.name}...")
            skeptic_prompt = build_skeptic_round_prompt(
                round_number=round_num,
                max_rounds=capped_rounds,
                research_question=self._config.research_question,
                context_text=skeptic_context,
                latest_lead_response=skeptic_latest_lead,
                transcript_summary=skeptic_transcript,
                mode=self._profile.mode,
            )
            skeptic_reply = self._skeptic_agent.generate(self._profile.skeptic_system_prompt, skeptic_prompt)

            rounds.append(
                DebateRound(
                    round_number=round_num,
                    lead_response=lead_reply,
                    skeptic_response=skeptic_reply,
                )
            )
            self._pause_for_rate_limit()

        self._progress(f"[Synthesis] Generating final structured report via {self._lead_agent.name}...")
        full_transcript = _format_transcript(rounds, self._profile.lead_role, self._profile.skeptic_role)
        synthesis_prompt = build_synthesis_prompt(
            research_question=self._config.research_question,
            source_names=context.source_names,
            full_transcript=full_transcript,
            mode=self._profile.mode,
        )
        try:
            synthesis_md = self._lead_agent.generate(self._profile.synthesis_system_prompt, synthesis_prompt)
        except Exception as lead_exc:  # noqa: BLE001
            self._progress(
                f"[Synthesis] Agent 1 synthesis failed ({lead_exc}) -> falling back to {self._skeptic_agent.name}..."
            )
            self._pause_for_rate_limit()
            compact_synthesis_prompt = build_synthesis_prompt(
                research_question=self._config.research_question,
                source_names=context.source_names,
                full_transcript=_truncate_tail(full_transcript, MAX_SKEPTIC_TRANSCRIPT_CHARS * 2),
                mode=self._profile.mode,
            )
            try:
                synthesis_md = self._skeptic_agent.generate(
                    self._profile.synthesis_system_prompt,
                    compact_synthesis_prompt,
                )
            except Exception as skeptic_exc:  # noqa: BLE001
                self._progress(
                    f"[Synthesis] Warning: backup synthesis also failed ({skeptic_exc}). "
                    "Preserving full multi-round debate transcript in the exported report."
                )
                headings = "\n\n".join(
                    f"{heading}\n\n*(Synthesis unavailable due to API error: {skeptic_exc}. See full debate transcript below.)*"
                    for heading in self._profile.required_sections
                )
                synthesis_md = headings

        now_utc = datetime.now(timezone.utc)
        now_local = datetime.now()

        return DebateResult(
            created_at_utc=now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
            archive_timestamp=now_local.strftime("%Y-%m-%d_%H%M%S"),
            research_question=self._config.research_question,
            lead_agent_name=self._lead_agent.name,
            lead_model=self._lead_agent.model,
            lead_primary_model=getattr(self._lead_agent, "primary_model", self._lead_agent.model),
            lead_fallback_model=getattr(self._lead_agent, "fallback_model", "Not configured"),
            fallback_triggered=bool(getattr(self._lead_agent, "fallback_triggered", False)),
            fallback_reason=getattr(self._lead_agent, "fallback_reason", None),
            skeptic_agent_name=self._skeptic_agent.name,
            skeptic_model=self._skeptic_agent.model,
            max_rounds=capped_rounds,
            rate_limit_delay=self._config.rate_limit_delay,
            dry_run=self._config.dry_run,
            source_names=tuple(context.source_names),
            context_was_truncated=context.was_truncated,
            total_context_chars=context.total_chars,
            mode=self._profile.mode,
            rounds=tuple(rounds),
            synthesis_markdown=synthesis_md.strip(),
        )

    def _pause_for_rate_limit(self) -> None:
        if self._config.rate_limit_delay > 0:
            self._sleep(self._config.rate_limit_delay)


def _format_transcript(rounds: list[DebateRound], lead_role: str, skeptic_role: str) -> str:
    if not rounds:
        return ""
    blocks: list[str] = []
    for item in rounds:
        blocks.append(
            f"--- ROUND {item.round_number} ---\n"
            f"[Agent 1 — {lead_role}]:\n{item.lead_response}\n\n"
            f"[Agent 2 — {skeptic_role}]:\n{item.skeptic_response}"
        )
    return "\n\n".join(blocks)


def _truncate_head(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rstrip() + "\n[...trimmed for API token budget...]"


def _truncate_tail(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return "[...earlier rounds trimmed for API token budget...]\n" + text[-max_chars:].lstrip()
