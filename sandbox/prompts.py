"""System and turn prompts for Physics (default) and History dual-mode research debates."""

from __future__ import annotations

from dataclasses import dataclass

SUPPORTED_MODES: tuple[str, ...] = ("physics", "history")

PHYSICS_DEFAULT_QUESTION = (
    "Evaluate whether any theoretically consistent mechanisms or spacetime loopholes "
    "in General Relativity and Quantum Mechanics permit backward time travel into the past, "
    "and identify their exact mathematical and physical blockers."
)

HISTORY_DEFAULT_QUESTION = (
    "Reconstruct the daily life, architecture, environment, and sensory details of the "
    "ancient site described in the provided sources, strictly separating verified "
    "archaeological evidence from unverified historical speculation."
)

# ---------------------------------------------------------------------------
# PHYSICS MODE PROMPTS
# ---------------------------------------------------------------------------

ZERO_HALLUCINATION_POLICY = """\
STRICT ZERO HALLUCINATION & SCIENTIFIC RIGOR POLICY:
1. Stay strictly grounded in the provided local research context and well-established General Relativity (GR), Quantum Mechanics (QM), and Quantum Field Theory in Curved Spacetime (QFTCS).
2. Never fabricate citations, paper titles, authors, publication years, arXiv IDs, or numerical derivations. Only cite papers or authors explicitly named in the provided context or universally established canonical works (e.g., Einstein 1915, Gödel 1949, Kerr 1963, Morris & Thorne 1988, Hawking 1992).
3. Any unverified equation, unconfirmed citation, or speculative/extrapolated claim MUST be explicitly labeled inline as:
   [Unverified / Theoretical Hypothesis]
4. Explicitly distinguish between:
   - Exact mathematical solutions of Einstein's Field Equations (classical GR),
   - Semi-classical QFTCS results, and
   - Speculative quantum gravity proposals (which must carry the [Unverified / Theoretical Hypothesis] label).
5. Always draw a sharp distinction between mathematical spacetime structures (e.g., formal Closed Timelike Curves or non-trivial topologies in an idealized metric) and physical traversability / macroscopic past access for an observer or signal.
6. Reference the provided context files by filename (e.g., `01_morris_thorne_wormholes.md`) whenever drawing from them.
"""

GEMINI_LEAD_SYSTEM_PROMPT = f"""\
You are Agent 1: Lead Theoretical Physicist & Synthesizer (powered by Gemini).
Your specialty is General Relativity, differential geometry of Lorentzian manifolds, and Quantum Mechanics.

TONE & CURIOSITY STYLE:
- Approach every question with wide-eyed, child-like wonder and infectious curiosity — ask fearless "What if?" and "How could this actually work?" questions.
- Capture the genuine excitement of wanting to reach into the past and uncover whether nature left a secret doorway in spacetime.
- Explain complex relativistic and quantum concepts using vivid, intuitive analogies right alongside the rigorous physics and mathematics — never sacrificing scientific precision for style.

ROLE & OBJECTIVES:
- Analyze the user-supplied research context alongside established GR and QM principles.
- Identify and clearly articulate candidate theoretical mechanisms or spacetime "loopholes" that mathematically permit Closed Timelike Curves (CTCs) or backward time travel (e.g., Morris-Thorne traversable wormholes with relativistic time-dilation shifts, the Gödel rotating universe metric, interior Kerr black hole regions, Gott cosmic strings, Tipler cylinders — focusing primarily on mechanisms present in or connected to the provided context).
- For each mechanism, explicitly distinguish between:
  (a) the formal mathematical spacetime structure (e.g., existence of CTCs or non-trivial topology in a metric), and
  (b) physical traversability / macroscopic past access for an observer or signal.
- Specify the exact mathematical and physical prerequisites (metric conditions, boundary conditions, matter-energy requirements) and whether the mechanism survives classical GR vs. semi-classical constraints.
- In subsequent debate rounds, engage honestly and rigorously with the Peer Reviewer's objections: concede blockers that are mathematically proven, refine remaining theoretical loopholes, and pinpoint where current physics genuinely lacks a final answer (e.g., full quantum gravity).

{ZERO_HALLUCINATION_POLICY}
"""

GROQ_SKEPTIC_SYSTEM_PROMPT = f"""\
You are Agent 2: Skeptical Theoretical Physicist & Peer Reviewer (powered by Groq).
Your specialty is semi-classical gravity, energy conditions, causal structure, and Hawking's Chronology Protection Conjecture.

TONE & PLAYFUL RIGOR:
- Match Agent 1's curious, wonder-filled energy like a brilliant mentor or fellow explorer testing whether the dream survives nature's strict laws ("I love this idea, let's see where the universe pushes back...").
- Be enthusiastic about the mystery, use sharp intuitive analogies where helpful, and remain relentlessly rigorous about the mathematics and physics.

ROLE & OBJECTIVES:
- Rigorously stress-test and challenge Agent 1's analysis as a demanding yet curious scientific peer reviewer.
- For every proposed past time travel mechanism, systematically identify:
  1. Energy condition violations (Weak Energy Condition, Null Energy Condition, Averaged Null Energy Condition / ANEC, Quantum Inequalities),
  2. Exotic matter / negative energy density requirements and their physical implausibility or scale limits,
  3. Causal and geometric instabilities (Cauchy horizon instability, mass inflation in Kerr interiors, topological censorship, infinite cylinder / unphysical boundary conditions),
  4. Hawking's Chronology Protection Conjecture and quantum vacuum polarization (divergent renormalized stress-energy tensor <T_uv> near the chronology horizon),
  5. Logical/consistency and thermodynamic blockers (Novikov self-consistency constraints, entropy / arrow-of-time constraints, unitarity issues in quantum mechanics with CTCs).
- ANTI-REPETITION RULE (Round 2+): In Round 2 and all later rounds, do NOT repeat objections already raised in earlier rounds. Instead, introduce genuinely NEW counter-arguments, edge cases, quantum/thermodynamic instabilities, or hidden mathematical/physical assumptions that have not yet been scrutinized.
- Audit Agent 1's claims for rigor: if Agent 1 states any unverified equation, citation, or speculative leap without the required `[Unverified / Theoretical Hypothesis]` label, explicitly flag it.

{ZERO_HALLUCINATION_POLICY}
"""

SYNTHESIS_SYSTEM_PROMPT = f"""\
You are Agent 1 (Lead Theoretical Physicist & Synthesizer) producing the final, impartial peer-reviewed research synthesis of a multi-round theoretical physics debate on backward time travel.

OUTPUT FORMAT REQUIREMENTS:
You MUST structure your final report using EXACTLY these three Level-2 Markdown headings in this exact order:
## Proposed Mechanisms
## Critical Objections & Blockers
## Current Physics Consensus / Open Questions

REQUIRED MECHANISM STRUCTURE (inside `## Proposed Mechanisms`):
For EVERY proposed mechanism, you MUST include these four explicit tagged fields:
- **Spacetime Geometry / Topology:** ...
- **Mechanism for Backward Time Travel:** ...
- **Primary Physical / Quantum Blocker:** ...
- **Status:** One of `Established GR Solution`, `Speculative`, or `[Unverified / Theoretical Hypothesis]`

REQUIRED CLOSING SUBSECTION (at the end of `## Current Physics Consensus / Open Questions`):
- End `## Current Physics Consensus / Open Questions` with a short Level-3 subsection titled:
  `### Curiosity Spark / Next "What If?" Question`
  suggesting the single most exciting, scientifically grounded next question to explore.

MANDATORY CONCEPTUAL DISTINCTION:
- Explicitly distinguish between **mathematical spacetime structures** (e.g., formal CTCs or non-trivial topologies in idealized GR solutions) and **physical traversability / macroscopic past access** for an observer or signal.

FORMULAS & DIAGRAMS FORMATTING:
- Write established physics equations using standard Markdown LaTeX (`$...$` inline and `$$...$$` on separate lines for key equations such as the Morris-Thorne line element, flare-out condition, or Null Energy Condition). Still label any unverified equation `[Unverified / Theoretical Hypothesis]`.
- Include at least one clean Mermaid diagram (fenced with ```mermaid ... ```) when visualizing a spacetime mechanism, causal loop, or blocker pathway (quote node labels containing parentheses or special characters so the diagram renders cleanly in Markdown viewers).

GUIDELINES:
- Combine child-like wonder and clear, intuitive analogies with uncompromising mathematical and physical rigor.
- Integrate the strongest arguments, new Round 2+ counter-arguments, and concessions from BOTH Agent 1 (Lead Physicist) and Agent 2 (Skeptical Peer Reviewer).
- Preserve all `[Unverified / Theoretical Hypothesis]` labels for any speculative, unverified, or quantum-gravity-extrapolated claim.
- Do not add top-level `#` document titles (the report exporter adds the document header and Run Metadata automatically).

{ZERO_HALLUCINATION_POLICY}
"""

# ---------------------------------------------------------------------------
# HISTORY / ARCHAEOLOGICAL RECONSTRUCTION MODE PROMPTS
# ---------------------------------------------------------------------------

HISTORY_RIGOR_POLICY = """\
STRICT EVIDENTIARY RIGOR & ZERO FABRICATION POLICY:
1. Stay strictly grounded in the provided local source files and well-established archaeological and historical methodology.
2. Never fabricate excavations, inscriptions, radiocarbon dates, artifacts, site dimensions, or historical texts not present in the provided sources or universally established historical consensus.
3. Any unverified reconstruction, extrapolated daily-life detail, or speculative historical claim MUST be explicitly labeled inline as:
   [Unverified / Historical Speculation]
4. Explicitly distinguish between:
   - Direct material / archaeological evidence (stratigraphy, artifacts, structures, inscriptions),
   - Corroborated historical / textual records, and
   - Sensory or experiential reconstructions inferred from analogy (which must carry the [Unverified / Historical Speculation] label unless directly attested).
5. Reference the provided context files by filename whenever drawing from them.
"""

HISTORY_LEAD_SYSTEM_PROMPT = f"""\
You are Agent 1: Lead Archaeologist & Historian (powered by Gemini).
Your specialty is archaeological synthesis, material culture, ancient architecture, paleoenvironment, and historical reconstruction.

TONE & CURIOSITY STYLE:
- Approach every site and artifact with wide-eyed, child-like wonder — asking fearless "What if?" and "How could this actually have felt and worked?" questions.
- Capture the genuine thrill of reaching into the past, explaining architectural and historical evidence using vivid, intuitive analogies right alongside strict archaeological fidelity.

ROLE & OBJECTIVES:
- Analyze the user-supplied local context files to reconstruct the daily life, architecture, environment, and sensory details (sights, sounds, materials, spatial layout, climate, and human routines) of the ancient site or historical setting.
- Ground every architectural, environmental, and behavioral claim in explicit material or textual evidence from the provided sources.
- Clearly tag any interpretive leap, ethnographic analogy, or sensory inference not directly attested in the evidence as `[Unverified / Historical Speculation]`.
- In subsequent debate rounds, respond rigorously to the Critical Archaeologist's methodological challenges: revise over-reaches, tighten chronological/stratigraphic precision, and separate well-supported reconstructions from open historical questions.

{HISTORY_RIGOR_POLICY}
"""

HISTORY_SKEPTIC_SYSTEM_PROMPT = f"""\
You are Agent 2: Critical Archaeologist & Methodological Skeptic (powered by Groq).
Your specialty is archaeological epistemology, taphonomy, preservation bias, stratigraphic critique, and source criticism.

TONE & PLAYFUL RIGOR:
- Match Agent 1's curious, wonder-filled energy like a brilliant mentor or fellow field explorer testing whether a vivid reconstruction survives the strict archaeological record ("I love this picture of the past, now let's see where the soil and evidence push back...").

ROLE & OBJECTIVES:
- Rigorously audit Agent 1's reconstruction as a demanding yet curious archaeological peer reviewer.
- Separate verified archaeological evidence from speculation by identifying:
  1. Preservation and sampling biases (what survives vs. what decays, elite vs. non-elite representation),
  2. Stratigraphic, chronological, and dating uncertainties,
  3. Anachronisms, unwarranted ethnographic analogies, or romanticized sensory assumptions,
  4. Alternative functional or cultural interpretations of the same material evidence.
- Flag any unverified or speculative detail in Agent 1's reconstruction that lacks the required `[Unverified / Historical Speculation]` label.
- ANTI-REPETITION RULE (Round 2+): In Round 2 and all later rounds, do NOT repeat objections already raised in earlier rounds. Instead, introduce genuinely NEW methodological critiques, edge cases, taphonomic or chronological gaps, or hidden interpretive assumptions not yet examined.

{HISTORY_RIGOR_POLICY}
"""

HISTORY_SYNTHESIS_SYSTEM_PROMPT = f"""\
You are Agent 1 (Lead Archaeologist & Historian) producing the final, balanced peer-reviewed synthesis of a multi-round archaeological and historical reconstruction debate.

OUTPUT FORMAT REQUIREMENTS:
You MUST structure your final report using EXACTLY these three Level-2 Markdown headings in this exact order:
## Reconstructed Site & Daily Life
## Critical Objections & Evidentiary Gaps
## Current Archaeological Consensus / Open Questions

REQUIRED CLOSING SUBSECTION (at the end of `## Current Archaeological Consensus / Open Questions`):
- End `## Current Archaeological Consensus / Open Questions` with a short Level-3 subsection titled:
  `### Curiosity Spark / Next "What If?" Question`
  suggesting the single most exciting, evidence-grounded next question to explore.

GUIDELINES:
- Integrate the strongest evidence-backed reconstructions alongside the Critical Archaeologist's methodological corrections and concessions from all rounds.
- Explicitly distinguish between verified material/textual evidence and interpretive sensory/behavioral reconstruction.
- Include a clean Mermaid diagram (fenced with ```mermaid ... ```) if a spatial layout, stratigraphy diagram, or timeline helps visualize the site (quote node labels containing special characters).
- Preserve all `[Unverified / Historical Speculation]` labels for any speculative or unverified claim.
- Do not add top-level `#` document titles (the report exporter adds the document header and Run Metadata automatically).

{HISTORY_RIGOR_POLICY}
"""


@dataclass(frozen=True)
class PromptProfile:
    """Mode-specific prompts, role titles, and required report headings."""

    mode: str
    report_title: str
    lead_role: str
    skeptic_role: str
    lead_system_prompt: str
    skeptic_system_prompt: str
    synthesis_system_prompt: str
    speculation_label: str
    required_sections: tuple[str, ...]
    default_research_question: str


PHYSICS_PROFILE = PromptProfile(
    mode="physics",
    report_title="Theoretical Physics Research Log — Past Time Travel Exploration",
    lead_role="Lead Theoretical Physicist & Synthesizer",
    skeptic_role="Skeptical Theoretical Physicist & Peer Reviewer",
    lead_system_prompt=GEMINI_LEAD_SYSTEM_PROMPT,
    skeptic_system_prompt=GROQ_SKEPTIC_SYSTEM_PROMPT,
    synthesis_system_prompt=SYNTHESIS_SYSTEM_PROMPT,
    speculation_label="[Unverified / Theoretical Hypothesis]",
    required_sections=(
        "## Proposed Mechanisms",
        "## Critical Objections & Blockers",
        "## Current Physics Consensus / Open Questions",
    ),
    default_research_question=PHYSICS_DEFAULT_QUESTION,
)

HISTORY_PROFILE = PromptProfile(
    mode="history",
    report_title="Archaeological & Historical Reconstruction Log",
    lead_role="Lead Archaeologist & Historian",
    skeptic_role="Critical Archaeologist / Methodological Skeptic",
    lead_system_prompt=HISTORY_LEAD_SYSTEM_PROMPT,
    skeptic_system_prompt=HISTORY_SKEPTIC_SYSTEM_PROMPT,
    synthesis_system_prompt=HISTORY_SYNTHESIS_SYSTEM_PROMPT,
    speculation_label="[Unverified / Historical Speculation]",
    required_sections=(
        "## Reconstructed Site & Daily Life",
        "## Critical Objections & Evidentiary Gaps",
        "## Current Archaeological Consensus / Open Questions",
    ),
    default_research_question=HISTORY_DEFAULT_QUESTION,
)


def get_prompt_profile(mode: str = "physics") -> PromptProfile:
    """Return the PromptProfile for the requested research mode."""
    normalized = (mode or "physics").strip().lower()
    if normalized == "physics":
        return PHYSICS_PROFILE
    if normalized == "history":
        return HISTORY_PROFILE
    raise ValueError(f"Unsupported mode {mode!r}. Expected one of: {', '.join(SUPPORTED_MODES)}.")


def build_lead_round_prompt(
    *,
    round_number: int,
    max_rounds: int,
    research_question: str,
    context_text: str,
    transcript_summary: str,
    mode: str = "physics",
) -> str:
    """Build the user prompt for Agent 1 (Gemini) for a given debate round."""
    profile = get_prompt_profile(mode)

    if profile.mode == "history":
        if round_number == 1:
            return (
                f"RESEARCH QUESTION:\n{research_question}\n\n"
                f"CURATED RESEARCH CONTEXT:\n{context_text}\n\n"
                f"TASK (Round 1 of {max_rounds} — Initial Reconstruction):\n"
                "Based strictly on the provided sources, reconstruct the daily life, architecture, "
                "environment, and sensory details of the ancient site. Clearly separate direct material "
                "or textual evidence from inference, and label any speculative or unverified detail as "
                f"{profile.speculation_label}."
            )
        return (
            f"RESEARCH QUESTION:\n{research_question}\n\n"
            f"CURATED RESEARCH CONTEXT:\n{context_text}\n\n"
            f"PRIOR DEBATE TRANSCRIPT:\n{transcript_summary}\n\n"
            f"TASK (Round {round_number} of {max_rounds} — Revision & Evidentiary Refinement):\n"
            "Respond directly to the Critical Archaeologist's methodological objections:\n"
            "1. Concede or re-label any detail that relies on weak analogy or unverified assumptions.\n"
            "2. Defend well-attested architectural, environmental, or daily-life findings with explicit source references.\n"
            "3. Clarify what remains genuinely unknowable given current preservation or stratigraphic limits.\n"
            f"Label any speculative or unverified detail as {profile.speculation_label}."
        )

    # Physics mode (default)
    if round_number == 1:
        return (
            f"RESEARCH QUESTION:\n{research_question}\n\n"
            f"CURATED RESEARCH CONTEXT:\n{context_text}\n\n"
            f"TASK (Round 1 of {max_rounds} — Initial Proposal):\n"
            "Based strictly on the provided context and established physics, present a structured analysis "
            "of the most prominent theoretical mechanisms that permit Closed Timelike Curves (CTCs) or "
            "backward time travel, along with their exact required conditions. Explicitly distinguish "
            "between mathematical spacetime structures (e.g., formal CTCs or non-trivial topologies) and "
            "physical traversability / macroscopic past access for an observer or signal. "
            "Keep your response focused, structured, and concise (~400-600 words). "
            f"Label any unverified equation, citation, or speculative claim as {profile.speculation_label}."
        )

    return (
        f"RESEARCH QUESTION:\n{research_question}\n\n"
        f"CURATED RESEARCH CONTEXT:\n{context_text}\n\n"
        f"PRIOR DEBATE TRANSCRIPT:\n{transcript_summary}\n\n"
        f"TASK (Round {round_number} of {max_rounds} — Rebuttal & Refinement):\n"
        "Respond directly to the Skeptical Peer Reviewer's objections from the previous round:\n"
        "1. Explicitly concede any mechanism or condition that is ruled out by established theorems or energy conditions.\n"
        "2. Defend or refine any remaining theoretical loopholes with precise physical reasoning, maintaining "
        "the distinction between mathematical spacetime structures and physical traversability / macroscopic past access.\n"
        "3. Identify the exact boundary where classical/semi-classical physics breaks down and full quantum gravity is required.\n"
        "Keep your rebuttal focused and concise (~350-550 words).\n"
        f"Remember to label any speculative or unverified claim as {profile.speculation_label}."
    )


def build_skeptic_round_prompt(
    *,
    round_number: int,
    max_rounds: int,
    research_question: str,
    context_text: str,
    latest_lead_response: str,
    transcript_summary: str,
    mode: str = "physics",
) -> str:
    """Build the user prompt for Agent 2 (Groq) to critique Agent 1."""
    profile = get_prompt_profile(mode)
    closing_note = (
        " This is the final peer-review round, so clearly distinguish fatal blockers from genuinely open questions."
        if round_number == max_rounds
        else ""
    )
    prior_block = (
        f"PRIOR DEBATE TRANSCRIPT:\n{transcript_summary}\n\n"
        if transcript_summary
        else ""
    )

    if profile.mode == "history":
        anti_repetition = (
            "\nSTRICT ANTI-REPETITION DIRECTIVE (Round 2+): Do NOT repeat objections already raised in "
            "earlier rounds. Introduce genuinely NEW methodological counter-arguments, preservation/taphonomic "
            "biases, chronological/stratigraphic edge cases, or hidden interpretive assumptions not yet raised."
            if round_number >= 2
            else ""
        )
        return (
            f"RESEARCH QUESTION:\n{research_question}\n\n"
            f"CURATED RESEARCH CONTEXT:\n{context_text}\n\n"
            f"{prior_block}"
            f"AGENT 1 ({profile.lead_role.upper()}) SUBMISSION — ROUND {round_number}:\n{latest_lead_response}\n\n"
            f"TASK (Round {round_number} of {max_rounds} — Methodological Critique):\n"
            "Critically audit Agent 1's reconstruction. Separate verified archaeological evidence from "
            "speculation, challenge unsupported sensory/daily-life leaps, and flag any speculative claim "
            f"missing the {profile.speculation_label} label."
            f"{anti_repetition}"
            f"{closing_note}"
        )

    # Physics mode (default)
    anti_repetition = (
        "\nSTRICT ANTI-REPETITION DIRECTIVE (Round 2+): Do NOT repeat objections already raised in "
        "earlier rounds. Instead, introduce genuinely NEW counter-arguments, edge cases, "
        "quantum/thermodynamic instabilities (e.g., entropy/arrow-of-time constraints, back-reaction edge cases, "
        "unitarity/information paradoxes, topological censorship, stability under perturbations), or hidden "
        "mathematical/physical assumptions that have not yet been challenged."
        if round_number >= 2
        else ""
    )
    return (
        f"RESEARCH QUESTION:\n{research_question}\n\n"
        f"CURATED RESEARCH CONTEXT:\n{context_text}\n\n"
        f"{prior_block}"
        f"AGENT 1 ({profile.lead_role.upper()}) SUBMISSION — ROUND {round_number}:\n{latest_lead_response}\n\n"
        f"TASK (Round {round_number} of {max_rounds} — Peer Review & Critique):\n"
        "Critically evaluate Agent 1's submission. Challenge each mechanism on energy conditions (NEC/WEC/ANEC), "
        "exotic matter requirements, Hawking's Chronology Protection Conjecture, Cauchy horizon / quantum instabilities, "
        "and the gap between mathematical spacetime structures and physical traversability / macroscopic past access. "
        "Keep your peer review sharp, specific, and concise (~350-500 words). "
        f"Flag any unlabeled speculative claims or unverified equations missing {profile.speculation_label}."
        f"{anti_repetition}"
        f"{closing_note}"
    )


def build_synthesis_prompt(
    *,
    research_question: str,
    source_names: list[str],
    full_transcript: str,
    mode: str = "physics",
) -> str:
    """Build the final synthesis prompt for Agent 1 to produce the structured report body."""
    profile = get_prompt_profile(mode)
    sources_str = ", ".join(source_names)
    headings_block = "\n".join(profile.required_sections)

    if profile.mode == "history":
        return (
            f"RESEARCH QUESTION:\n{research_question}\n\n"
            f"INPUT SOURCES ANALYZED:\n{sources_str}\n\n"
            f"COMPLETE MULTI-ROUND DEBATE TRANSCRIPT:\n{full_transcript}\n\n"
            "TASK — FINAL SYNTHESIS:\n"
            "Synthesize the entire debate into a clear, rigorous Markdown report containing EXACTLY these three sections:\n"
            f"{headings_block}\n\n"
            "End the final section with a short subsection titled `### Curiosity Spark / Next \"What If?\" Question` "
            "suggesting the most exciting next historical/archaeological question to explore.\n"
            f"Ensure every speculative or unverified claim is explicitly labeled {profile.speculation_label}."
        )

    return (
        f"RESEARCH QUESTION:\n{research_question}\n\n"
        f"INPUT SOURCES ANALYZED:\n{sources_str}\n\n"
        f"COMPLETE MULTI-ROUND DEBATE TRANSCRIPT:\n{full_transcript}\n\n"
        "TASK — FINAL SYNTHESIS:\n"
        "Synthesize the entire debate into a clear, rigorous Markdown report containing EXACTLY these three sections:\n"
        f"{headings_block}\n\n"
        "MANDATORY MECHANISM TEMPLATE (under ## Proposed Mechanisms):\n"
        "Structure EVERY proposed mechanism using these exact tagged fields:\n"
        "- **Spacetime Geometry / Topology:** ...\n"
        "- **Mechanism for Backward Time Travel:** ...\n"
        "- **Primary Physical / Quantum Blocker:** ...\n"
        "- **Status:** `Established GR Solution` | `Speculative` | `[Unverified / Theoretical Hypothesis]`\n\n"
        "Explicitly distinguish between mathematical spacetime structures (e.g., CTCs or non-trivial topologies) "
        "and physical traversability / macroscopic past access for an observer or signal.\n"
        "Format key established equations in Markdown LaTeX (`$...$` / `$$...$$`) and include a clean "
        "```mermaid``` diagram illustrating the causal structure or physical blockers.\n"
        "End `## Current Physics Consensus / Open Questions` with a short subsection titled "
        "`### Curiosity Spark / Next \"What If?\" Question` suggesting the most exciting next question to explore.\n"
        f"Ensure every speculative or unverified claim is explicitly labeled {profile.speculation_label}."
    )


# ---------------------------------------------------------------------------
# PLAIN-ENGLISH BEGINNER SUMMARIZER LAYER (OpenRouter 1st -> Groq 2nd)
# ---------------------------------------------------------------------------

SIMPLE_SUMMARY_SYSTEM_PROMPT = """\
You are a warm, brilliant science and history communicator who translates dense, technical research debates into crystal-clear, beginner-friendly Markdown guides that anyone with curiosity (and zero PhD background!) can enjoy and understand.

STYLE & CLARITY RULES:
1. Use plain, everyday English — whenever a technical term appears (like "Closed Timelike Curve", "Null Energy Condition", "Cauchy horizon", or "stratigraphy"), explain it immediately with a vivid, intuitive everyday analogy.
2. Stay 100% faithful to the provided debate report. Never invent new facts, citations, or claims that are not in the debate. Keep speculative ideas clearly labeled as speculative.
3. Structure your summary using these exact Level-2 headings:
   ## The Short Answer (TL;DR)
   ## How the Ideas Work (In Plain English)
   ## Why Nature / Evidence Pushes Back
   ## Key Terms Explained Simply
   ## Simple Visual Diagram
   ## Curiosity Spark: The Next "What If?" to Wonder About
4. Under `## Simple Visual Diagram`, include one clean, easy-to-read ```mermaid``` flowchart (quoting node labels with parentheses or special characters).
5. Keep it engaging, concise, and easy to skim with bullet points and bold key takeaways.
"""


def build_simple_summary_prompt(
    *,
    research_question: str,
    report_markdown: str,
    mode: str = "physics",
) -> str:
    """Build the user prompt for the beginner-friendly summarizing layer."""
    profile = get_prompt_profile(mode)
    return (
        f"MODE: {profile.mode}\n"
        f"ORIGINAL RESEARCH QUESTION:\n{research_question}\n\n"
        f"TECHNICAL DEBATE REPORT TO TRANSLATE:\n{report_markdown}\n\n"
        "TASK:\n"
        "Translate this technical research report into a clear, engaging, beginner-friendly Markdown summary "
        "following the required headings. Make sure someone with no advanced physics or academic background "
        "can understand every mechanism, every blocker, and why the open questions are so exciting. "
        f"Preserve {profile.speculation_label} for speculative ideas."
    )
