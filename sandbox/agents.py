"""API agent wrappers: Agent 1 (OpenRouter primary + Gemini automatic fallback) and Agent 2 (Groq)."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections.abc import Callable

from sandbox.prompts import get_prompt_profile

OPENROUTER_API_BASE_URL = "https://openrouter.ai/api/v1"

RATE_LIMIT_TOKENS = ("429", "rate limit", "rate_limit", "resource_exhausted", "too many requests")
TRANSIENT_ERROR_TOKENS = (
    *RATE_LIMIT_TOKENS,
    "503",
    "502",
    "504",
    "500",
    "unavailable",
    "service unavailable",
    "high demand",
    "overloaded",
    "timeout",
    "timed out",
    "connection error",
    "temporarily unavailable",
    "empty response",
)


class AgentAPIError(RuntimeError):
    """Raised when an LLM API call fails after bounded retries."""


def is_rate_limit_error(exc: Exception) -> bool:
    """Detect HTTP 429 / rate-limit errors."""
    message = str(exc).lower()
    return any(token in message for token in RATE_LIMIT_TOKENS)


def is_transient_api_error(exc: Exception) -> bool:
    """Detect HTTP 429, 503, 5xx, timeout, or transient availability errors."""
    message = str(exc).lower()
    return any(token in message for token in TRANSIENT_ERROR_TOKENS)


class PhysicsAgent(ABC):
    """Abstract interface for a multi-agent research debate participant."""

    name: str
    role: str
    model: str

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a text response given system and user prompts."""


class OpenRouterLeadPhysicist(PhysicsAgent):
    """Agent 1 Primary — OpenRouter via OpenAI-compatible API endpoint."""

    name = "Agent 1 (OpenRouter)"
    role = "Lead Theoretical Physicist & Synthesizer"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        mode: str = "physics",
        temperature: float = 0.3,
        max_retries: int = 1,
        retry_backoff_seconds: float = 4.0,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise AgentAPIError(
                "Missing dependency 'openai' (required for OpenRouter endpoint). "
                "Install dependencies with: pip install -r requirements.txt"
            ) from exc

        profile = get_prompt_profile(mode)
        self.role = profile.lead_role
        self.model = model
        self._temperature = temperature
        self._max_tokens = 4000
        self._max_retries = max_retries
        self._retry_backoff = retry_backoff_seconds
        self._sleep = sleep_fn
        self._client = OpenAI(
            api_key=api_key,
            base_url=OPENROUTER_API_BASE_URL,
            default_headers={"X-Title": "Theoretical Physics Research Sandbox"},
        )

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                completion = self._client.chat.completions.create(
                    model=self.model,
                    temperature=self._temperature,
                    max_tokens=self._max_tokens,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                content = completion.choices[0].message.content if completion.choices else ""
                text = (content or "").strip()
                if not text:
                    raise AgentAPIError("OpenRouter returned an empty response.")
                return text
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if attempt < self._max_retries and is_transient_api_error(exc):
                    self._sleep(self._retry_backoff * (attempt + 1))
                    continue
                break

        raise AgentAPIError(f"OpenRouter API call failed ({self.model}): {last_error}") from last_error


class GeminiLeadPhysicist(PhysicsAgent):
    """Agent 1 Fallback (or standalone) — Gemini API via google-genai SDK."""

    name = "Agent 1 (Gemini)"
    role = "Lead Theoretical Physicist & Synthesizer"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        mode: str = "physics",
        temperature: float = 0.3,
        max_retries: int = 1,
        retry_backoff_seconds: float = 15.0,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise AgentAPIError(
                "Missing dependency 'google-genai'. Install dependencies with: "
                "pip install -r requirements.txt"
            ) from exc

        profile = get_prompt_profile(mode)
        self.role = profile.lead_role
        self.model = model
        self._temperature = temperature
        self._max_tokens = 1400
        self._max_retries = max_retries
        self._retry_backoff = retry_backoff_seconds
        self._sleep = sleep_fn
        self._types = types
        self._client = genai.Client(api_key=api_key)

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                response = self._client.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=self._types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=self._temperature,
                    ),
                )
                text = (response.text or "").strip()
                if not text:
                    raise AgentAPIError("Gemini returned an empty response.")
                return text
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if attempt < self._max_retries and is_transient_api_error(exc):
                    self._sleep(self._retry_backoff * (attempt + 1))
                    continue
                break

        raise AgentAPIError(f"Gemini API call failed ({self.model}): {last_error}") from last_error


class LeadPhysicistAgent(PhysicsAgent):
    """Agent 1 wrapper: uses OpenRouter as primary with automatic fallback to Gemini."""

    def __init__(
        self,
        *,
        primary_agent: PhysicsAgent | None = None,
        fallback_agent: PhysicsAgent | None = None,
        mode: str = "physics",
        sticky_on_rate_limit: bool = True,
        log_fn: Callable[[str], None] = print,
    ) -> None:
        if primary_agent is None and fallback_agent is None:
            raise ValueError("LeadPhysicistAgent requires at least a primary_agent or fallback_agent.")

        profile = get_prompt_profile(mode)
        self.role = profile.lead_role
        self._primary = primary_agent
        self._fallback = fallback_agent
        self._sticky_on_rate_limit = sticky_on_rate_limit
        self._pinned_to_fallback = False
        self._log = log_fn

        self.fallback_triggered: bool = False
        self.fallback_reason: str | None = None

        if primary_agent is not None and fallback_agent is not None:
            self.name = "Agent 1 (OpenRouter -> Gemini Fallback)"
            self.model = primary_agent.model
        elif primary_agent is not None:
            self.name = primary_agent.name
            self.model = primary_agent.model
        else:
            assert fallback_agent is not None
            self.name = fallback_agent.name
            self.model = fallback_agent.model

    @property
    def primary_model(self) -> str:
        return self._primary.model if self._primary is not None else "Not configured"

    @property
    def fallback_model(self) -> str:
        return self._fallback.model if self._fallback is not None else "Not configured"

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        # Gemini-only configuration
        if self._primary is None:
            assert self._fallback is not None
            return self._fallback.generate(system_prompt, user_prompt)

        # Sticky fallback already active after an earlier rate limit
        if self._pinned_to_fallback and self._fallback is not None:
            return self._fallback.generate(system_prompt, user_prompt)

        try:
            return self._primary.generate(system_prompt, user_prompt)
        except Exception as exc:  # noqa: BLE001
            if self._fallback is not None and is_transient_api_error(exc):
                self.fallback_triggered = True
                self.fallback_reason = str(exc)
                if self._sticky_on_rate_limit and is_rate_limit_error(exc):
                    self._pinned_to_fallback = True
                self._log("[Agent 1] OpenRouter rate-limited/unavailable -> falling back to Gemini")
                return self._fallback.generate(system_prompt, user_prompt)
            raise


class GroqSkepticalReviewer(PhysicsAgent):
    """Agent 2 — Groq API (Skeptical Peer Reviewer / Methodological Critic)."""

    name = "Agent 2 (Groq)"
    role = "Skeptical Theoretical Physicist & Peer Reviewer"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        mode: str = "physics",
        temperature: float = 0.3,
        max_retries: int = 1,
        retry_backoff_seconds: float = 15.0,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        try:
            from groq import Groq
        except ImportError as exc:
            raise AgentAPIError(
                "Missing dependency 'groq'. Install dependencies with: "
                "pip install -r requirements.txt"
            ) from exc

        profile = get_prompt_profile(mode)
        self.role = profile.skeptic_role
        self.model = model
        self._temperature = temperature
        self._max_tokens = 2400
        self._max_retries = max_retries
        self._retry_backoff = retry_backoff_seconds
        self._sleep = sleep_fn
        self._client = Groq(api_key=api_key)

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                completion = self._client.chat.completions.create(
                    model=self.model,
                    temperature=self._temperature,
                    max_tokens=self._max_tokens,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                content = completion.choices[0].message.content if completion.choices else ""
                text = (content or "").strip()
                if not text:
                    raise AgentAPIError("Groq returned an empty response.")
                return text
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if attempt < self._max_retries and is_transient_api_error(exc):
                    self._sleep(self._retry_backoff * (attempt + 1))
                    continue
                break

        raise AgentAPIError(f"Groq API call failed ({self.model}): {last_error}") from last_error


class SummarizerAgent(PhysicsAgent):
    """Plain-English Summarizer Layer: OpenRouter (1st priority) -> Groq (2nd priority)."""

    def __init__(
        self,
        *,
        primary_agent: PhysicsAgent | None = None,
        fallback_agent: PhysicsAgent | None = None,
        log_fn: Callable[[str], None] = print,
    ) -> None:
        if primary_agent is None and fallback_agent is None:
            raise ValueError("SummarizerAgent requires at least a primary_agent or fallback_agent.")

        self.role = "Plain-English Research Summarizer"
        self._primary = primary_agent
        self._fallback = fallback_agent
        self._log = log_fn

        self.fallback_triggered: bool = False
        self.provider_used: str = ""

        if primary_agent is not None and fallback_agent is not None:
            self.name = "Summarizer (OpenRouter -> Groq Fallback)"
            self.model = primary_agent.model
        elif primary_agent is not None:
            self.name = f"Summarizer ({primary_agent.name})"
            self.model = primary_agent.model
        else:
            assert fallback_agent is not None
            self.name = f"Summarizer ({fallback_agent.name})"
            self.model = fallback_agent.model

    @property
    def primary_model(self) -> str:
        return self._primary.model if self._primary is not None else "Not configured"

    @property
    def fallback_model(self) -> str:
        return self._fallback.model if self._fallback is not None else "Not configured"

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if self._primary is None:
            assert self._fallback is not None
            self.provider_used = f"Groq ({self._fallback.model})"
            return self._fallback.generate(system_prompt, user_prompt)

        try:
            text = self._primary.generate(system_prompt, user_prompt)
            self.provider_used = f"OpenRouter ({self._primary.model})"
            return text
        except Exception as exc:  # noqa: BLE001
            if self._fallback is not None:
                self.fallback_triggered = True
                self._log(
                    f"[Summarizer] OpenRouter failed ({exc}) -> falling back to Groq ({self._fallback.model})"
                )
                self.provider_used = f"Groq ({self._fallback.model})"
                return self._fallback.generate(system_prompt, user_prompt)
            raise


class DryRunSummarizerAgent(PhysicsAgent):
    """Offline mock for the Plain-English Summarizer Layer used in --dry-run mode."""

    name = "Summarizer (Dry Run)"
    role = "Plain-English Research Summarizer"

    def __init__(self, model: str = "dry-run-summarizer") -> None:
        self.model = model

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        return (
            "## The Short Answer (TL;DR)\n\n"
            "Einstein's equations allow mathematical shortcuts through time on paper, "
            "but every time physicists try to build a real time machine, nature slams the brakes "
            "using impossible energy requirements or runaway quantum feedback.\n\n"
            "## How the Ideas Work (In Plain English)\n\n"
            "- **Wormholes as Time Machines:** Imagine folding a sheet of paper so two distant dots touch, "
            "then moving one doorway near light speed so its clock runs slower than the other.\n"
            "- **Spinning Universes & Black Holes:** Extreme spinning drags space and time around like water "
            "in a whirlpool, tilting paths so they loop back to earlier moments.\n\n"
            "## Why Nature / Evidence Pushes Back\n\n"
            "- **Negative Energy Needed:** Holding a wormhole open needs 'exotic matter' with negative energy, "
            "which quantum physics strictly limits to tiny, fleeting amounts.\n"
            "- **Quantum Feedback (Chronology Protection):** Just before a time loop can form, quantum energy "
            "piles up infinitely at the doorway, likely collapsing it.\n\n"
            "## Key Terms Explained Simply\n\n"
            "- **Closed Timelike Curve (CTC):** A loop in spacetime that brings you back to your own past.\n"
            "- **Exotic Matter:** Hypothetical stuff with negative energy density that pushes gravity outward.\n"
            "- **Chronology Horizon:** The exact border in spacetime where time travel would first become possible.\n\n"
            "## Simple Visual Diagram\n\n"
            "```mermaid\n"
            "flowchart LR\n"
            "    A[\"Math Allows a Time Loop\"] --> B[\"Try to Build It in Reality\"]\n"
            "    B --> C[\"Needs Negative Energy\"]\n"
            "    B --> D[\"Quantum Energy Spikes\"]\n"
            "    C --> E[\"Blocked by Known Physics\"]\n"
            "    D --> E\n"
            "```\n\n"
            "## Curiosity Spark: The Next \"What If?\" to Wonder About\n\n"
            "What if a future theory of quantum gravity reveals whether tiny subatomic particles can still "
            "send a microscopic signal backward, even if people never can [Unverified / Theoretical Hypothesis]?"
        )


class DryRunGeminiAgent(PhysicsAgent):
    """Offline mock for Agent 1 used in --dry-run mode and local verification."""

    name = "Agent 1 (Dry Run)"
    role = "Lead Theoretical Physicist & Synthesizer"

    def __init__(self, model: str = "dry-run-openrouter", mode: str = "physics") -> None:
        profile = get_prompt_profile(mode)
        self.mode = profile.mode
        self.role = profile.lead_role
        self.model = model
        self._call_count = 0

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self._call_count += 1
        if self.mode == "history":
            return self._generate_history(user_prompt)
        return self._generate_physics(user_prompt)

    def _generate_physics(self, user_prompt: str) -> str:
        if "TASK — FINAL SYNTHESIS:" in user_prompt:
            return (
                "## Proposed Mechanisms\n\n"
                "> **Distinction:** Across all mechanisms below, a formal **mathematical spacetime structure** "
                "(an idealized GR metric admitting Closed Timelike Curves or non-trivial topology) does **not** "
                "imply **physical traversability or macroscopic past access** for a real observer or signal.\n\n"
                "### 1. Morris-Thorne Traversable Wormhole Time Machine\n"
                "- **Spacetime Geometry / Topology:** Multiply connected Lorentzian manifold with a static, "
                "spherically symmetric throat (`01_morris_thorne_wormholes.md`), described by the Morris-Thorne line element:\n\n"
                "$$\n"
                "ds^2 = -e^{2\\Phi(r)} c^2 dt^2 + \\frac{dr^2}{1 - b(r)/r} + r^2 (d\\theta^2 + \\sin^2\\theta\\, d\\phi^2)\n"
                "$$\n\n"
                "- **Mechanism for Backward Time Travel:** Inducing a relativistic time-dilation offset between "
                "two wormhole mouths until the proper-time shift exceeds the external light-travel distance, "
                "forming Closed Timelike Curves across a chronology horizon.\n"
                "- **Primary Physical / Quantum Blocker:** Requires sustained Null Energy Condition violation "
                "($\\rho_0 c^2 - \\tau_0 < 0$) beyond Ford-Roman Quantum Inequalities, plus divergent semi-classical "
                "vacuum stress-energy $\\langle T_{\\mu\\nu} \\rangle$ at the chronology horizon.\n"
                "- **Status:** `Speculative` (throat geometry is an `Established GR Solution` only with unphysical exotic stress-energy).\n\n"
                "```mermaid\n"
                "flowchart LR\n"
                "    A[\"Mouth A (Stationary Clock)\"] -->|\"Relativistic Time Shift\"| B[\"Mouth B (Time-Dilated Clock)\"]\n"
                "    B -->|\"Wormhole Throat (Requires NEC Violation)\"| A\n"
                "    B -.->|\"Chronology Horizon Forms\"| C[\"Quantum Vacuum Back-Reaction Diverges\"]\n"
                "```\n\n"
                "### 2. Gödel Rotating Universe Metric\n"
                "- **Spacetime Geometry / Topology:** Homogeneous, stationary, globally rotating cosmological dust spacetime "
                "with negative cosmological constant (`02_closed_timelike_curves_and_metrics.md`).\n"
                "- **Mechanism for Backward Time Travel:** Frame-dragging tilts light cones beyond a critical radius so "
                "the azimuthal coordinate becomes timelike, permitting non-geodesic CTCs.\n"
                "- **Primary Physical / Quantum Blocker:** Observationally falsified for our expanding, isotropic universe; "
                "no physical mechanism exists to transition our cosmos into a Gödel geometry.\n"
                "- **Status:** `Established GR Solution` (mathematically exact, physically excluded cosmologically).\n\n"
                "### 3. Interior Kerr Rotating Black Hole\n"
                "- **Spacetime Geometry / Topology:** Maximally extended axisymmetric rotating vacuum solution inside the "
                "inner Cauchy horizon `r_-` (`02_closed_timelike_curves_and_metrics.md`).\n"
                "- **Mechanism for Backward Time Travel:** Near the ring singularity (`r < 0` region), `g_{phi phi} < 0` "
                "permits CTCs.\n"
                "- **Primary Physical / Quantum Blocker:** Classical Cauchy horizon instability (infinite blue-shift and "
                "mass inflation) destroys the smooth analytic extension before any observer could traverse it.\n"
                "- **Status:** `Established GR Solution` (idealized analytic extension; macroscopic traversal is `[Unverified / Theoretical Hypothesis]`).\n\n"
                "## Critical Objections & Blockers\n\n"
                "- **Energy Condition & Quantum Inequality Bounds:** Macroscopic negative energy densities needed for "
                "wormhole throats violate NEC/ANEC and Ford-Roman Quantum Inequalities.\n"
                "- **Chronology Protection & Vacuum Polarization:** Semi-classical QFTCS predicts divergent `<T_uv>` near "
                "compactly generated chronology horizons (`03_chronology_protection_and_quantum_constraints.txt`), and the "
                "Kay-Radzikowski-Wald theorem shows no Hadamard quantum state exists everywhere on the horizon.\n"
                "- **Thermodynamic & Perturbative Instabilities:** Kerr inner Cauchy horizons undergo mass inflation, and "
                "closed timelike loops face severe entropy / arrow-of-time and quantum unitarity constraints.\n\n"
                "## Current Physics Consensus / Open Questions\n\n"
                "- **Consensus:** Classical GR permits mathematical CTC structures in idealized metrics, but every known "
                "pathway to macroscopic physical traversability into the past is blocked by energy conditions, perturbative "
                "instabilities, or semi-classical back-reaction.\n"
                "- **Open Questions:** Whether a complete theory of quantum gravity rigorously proves Hawking's Chronology "
                "Protection Conjecture or permits Planck-scale causal loopholes remains an open question "
                "[Unverified / Theoretical Hypothesis].\n\n"
                "### Curiosity Spark / Next \"What If?\" Question\n\n"
                "What if quantum gravity replaces classical chronology horizons with a discrete Planck-scale foam—could "
                "microscopic quantum correlations still whisper across a causal boundary even if macroscopic travelers "
                "are forever barred [Unverified / Theoretical Hypothesis]?"
            )

        return (
            f"[Dry-Run Physics Proposal — Call {self._call_count}] Grounded in the loaded physics notes, "
            "classical General Relativity admits mathematical spacetime structures with Closed Timelike Curves "
            "(Morris-Thorne wormholes, Gödel metric, interior Kerr metric), though physical traversability and "
            "macroscopic past access remain severely constrained. Planck-scale quantum gravity back-reaction "
            "remains unresolved [Unverified / Theoretical Hypothesis]."
        )

    def _generate_history(self, user_prompt: str) -> str:
        if "TASK — FINAL SYNTHESIS:" in user_prompt:
            return (
                "## Reconstructed Site & Daily Life\n\n"
                "- **Material & Architectural Evidence:** Reconstructed strictly from the loaded local source files, "
                "distinguishing attested structures and artifacts from interpretive context.\n"
                "- **Sensory & Daily-Life Reconstruction:** Acoustic atmosphere, seasonal odors, and household routines "
                "not explicitly recorded in the source corpus are marked as [Unverified / Historical Speculation].\n\n"
                "## Critical Objections & Evidentiary Gaps\n\n"
                "- **Preservation & Sampling Bias:** Organic materials and non-elite domestic quarters are typically "
                "underrepresented in the archaeological record.\n"
                "- **Chronological & Methodological Limits:** Fine-grained contemporaneity across site layers requires "
                "stratigraphic and radiocarbon confirmation rather than stylistic assumption.\n\n"
                "## Current Archaeological Consensus / Open Questions\n\n"
                "- **Consensus:** Only claims tied directly to the provided source texts can be treated as established.\n"
                "- **Open Questions:** Fine-grained social rituals and lived sensory experiences remain open to further "
                "excavation and archaeometric analysis [Unverified / Historical Speculation].\n\n"
                "### Curiosity Spark / Next \"What If?\" Question\n\n"
                "What if micro-stratigraphic residue analysis or archaeoacoustic modeling of the surviving walls could "
                "recover the everyday sounds and seasonal cooking rhythms of this site without relying on guesswork "
                "[Unverified / Historical Speculation]?"
            )

        return (
            f"[Dry-Run Historical Reconstruction — Call {self._call_count}] Synthesizing the provided local "
            "sources to separate attested architectural/material evidence from inferred daily-life and sensory "
            "details [Unverified / Historical Speculation]."
        )


class DryRunGroqAgent(PhysicsAgent):
    """Offline mock for Agent 2 used in --dry-run mode and local verification."""

    name = "Agent 2 (Groq — Dry Run)"
    role = "Skeptical Theoretical Physicist & Peer Reviewer"

    def __init__(self, model: str = "dry-run-groq", mode: str = "physics") -> None:
        profile = get_prompt_profile(mode)
        self.mode = profile.mode
        self.role = profile.skeptic_role
        self.model = model
        self._call_count = 0

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self._call_count += 1
        if self.mode == "history":
            if self._call_count == 1:
                return (
                    "[Dry-Run Archaeological Critique — Round 1] Auditing Agent 1's reconstruction: "
                    "separate directly attested structures from sensory inferences, and mark unattested "
                    "daily-life routines as [Unverified / Historical Speculation]."
                )
            return (
                f"[Dry-Run Archaeological Critique — Round {self._call_count} (New Objections)] "
                "Introducing new methodological concerns not raised previously: taphonomic preservation bias "
                "against organic textiles/foodways, stratigraphic contemporaneity uncertainties, and hidden "
                "ethnographic-analogy assumptions."
            )

        if self._call_count == 1:
            return (
                "[Dry-Run Physics Peer Review — Round 1] Challenging Agent 1's mechanisms:\n"
                "1. Morris-Thorne wormholes violate NEC/ANEC and Ford-Roman Quantum Inequalities.\n"
                "2. Chronology horizons trigger divergent vacuum polarization <T_uv> (Hawking Chronology Protection).\n"
                "3. Kerr inner Cauchy horizons suffer classical mass inflation, and Gödel is ruled out observationally."
            )
        return (
            f"[Dry-Run Physics Peer Review — Round {self._call_count} (New Objections)] "
            "Introducing new counter-arguments not raised in earlier rounds:\n"
            "1. Thermodynamic / arrow-of-time inconsistency: macroscopic observers traversing a CTC face "
            "global entropy-periodicity constraints.\n"
            "2. Topological censorship theorems restrict actively probing non-trivial wormhole topologies.\n"
            "3. Quantum unitarity / non-linearity pathologies in D-CTC and P-CTC models undermine macroscopic "
            "signal transmission into the past."
        )
