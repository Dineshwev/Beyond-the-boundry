"""Structured Markdown report writer with compact Run Metadata and timestamped run archiving."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from sandbox.orchestrator import DebateResult
from sandbox.prompts import PHYSICS_PROFILE, get_prompt_profile

REQUIRED_SECTIONS: tuple[str, ...] = PHYSICS_PROFILE.required_sections


def render_markdown_report(result: DebateResult) -> str:
    """Render a DebateResult into a clean, publication-style Markdown report."""
    profile = get_prompt_profile(result.mode)
    mode_label = "Dry Run (Offline Mock)" if result.dry_run else "Live API Debate"
    input_files_inline = ", ".join(f"`{name}`" for name in result.source_names)
    truncation_note = (
        "\n> **Note:** Input context exceeded `MAX_CONTEXT_CHARS` and was truncated for API quota safety.\n"
        if result.context_was_truncated
        else ""
    )

    missing_sections = [
        heading for heading in profile.required_sections if heading not in result.synthesis_markdown
    ]
    section_warning = ""
    if missing_sections:
        missing_list = ", ".join(f"`{s}`" for s in missing_sections)
        section_warning = (
            f"\n> **Formatting Notice:** The synthesizer omitted expected heading(s): {missing_list}.\n"
        )

    transcript_parts: list[str] = []
    for item in result.rounds:
        transcript_parts.append(
            f"### Round {item.round_number}\n\n"
            f"#### {result.lead_agent_name} — {profile.lead_role}\n\n"
            f"{item.lead_response}\n\n"
            f"#### {result.skeptic_agent_name} — {profile.skeptic_role}\n\n"
            f"{item.skeptic_response}"
        )
    transcript_md = "\n\n---\n\n".join(transcript_parts)

    primary_model = result.lead_primary_model or result.lead_model
    fallback_model = result.lead_fallback_model or "Not configured"
    fallback_status = "Yes" if result.fallback_triggered else "No"

    return (
        f"# {profile.report_title}\n\n"
        "## Run Metadata\n\n"
        "| Field | Value |\n"
        "| --- | --- |\n"
        f"| **Timestamp** | {result.created_at_utc} |\n"
        f"| **Mode** | `{result.mode}` ({mode_label}) |\n"
        f"| **Agent 1 Primary (OpenRouter)** | `{primary_model}` |\n"
        f"| **Agent 1 Fallback (Gemini)** | `{fallback_model}` |\n"
        f"| **Agent 1 Fallback Triggered** | {fallback_status} |\n"
        f"| **Agent 2 (Groq)** | `{result.skeptic_model}` |\n"
        f"| **Rounds Executed** | {len(result.rounds)} (cap: {result.max_rounds}) |\n"
        f"| **Delay Used** | {result.rate_limit_delay:.1f}s |\n"
        f"| **Input Files Loaded** | {len(result.source_names)} ({input_files_inline}) |\n"
        f"| **Total Context Characters** | {result.total_context_chars:,} |\n\n"
        f"**Research Question:** {result.research_question}\n\n"
        f"**Verification Policy:** Unverified or speculative claims must be labeled `{profile.speculation_label}`.\n"
        f"{truncation_note}"
        f"{section_warning}\n"
        "---\n\n"
        f"{result.synthesis_markdown}\n\n"
        "---\n\n"
        "## Appendix: Multi-Round Debate Transcript\n\n"
        f"{transcript_md}\n"
    )


def _next_unique_archive_path(runs_dir: Path, timestamp_slug: str) -> Path:
    """Return a non-colliding archive file path inside runs_dir."""
    base_name = f"{timestamp_slug}_research"
    candidate = runs_dir / f"{base_name}.md"
    counter = 1
    while candidate.exists():
        candidate = runs_dir / f"{base_name}_{counter}.md"
        counter += 1
    return candidate


def write_markdown_report_with_archive(
    result: DebateResult,
    output_path: Path,
    *,
    runs_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Write the latest Markdown report and save a timestamped archive copy in runs/."""
    resolved_output = output_path.resolve()
    resolved_output.parent.mkdir(parents=True, exist_ok=True)

    resolved_runs_dir = (
        runs_dir.resolve() if runs_dir is not None else (resolved_output.parent / "runs")
    )
    resolved_runs_dir.mkdir(parents=True, exist_ok=True)

    timestamp_slug = result.archive_timestamp or datetime.now().strftime("%Y-%m-%d_%H%M%S")
    archive_path = _next_unique_archive_path(resolved_runs_dir, timestamp_slug)

    report_text = render_markdown_report(result)
    resolved_output.write_text(report_text, encoding="utf-8")
    archive_path.write_text(report_text, encoding="utf-8")
    return resolved_output, archive_path


def write_markdown_report(
    result: DebateResult,
    output_path: Path,
    *,
    runs_dir: Path | None = None,
) -> Path:
    """Write the latest Markdown report (and timestamped archive) and return the latest report path."""
    latest_path, _archive_path = write_markdown_report_with_archive(
        result,
        output_path,
        runs_dir=runs_dir,
    )
    return latest_path


def _next_unique_summary_path(summaries_dir: Path, timestamp_slug: str) -> Path:
    """Return a non-colliding summary file path inside summaries_dir."""
    base_name = f"{timestamp_slug}_summary"
    candidate = summaries_dir / f"{base_name}.md"
    counter = 1
    while candidate.exists():
        candidate = summaries_dir / f"{base_name}_{counter}.md"
        counter += 1
    return candidate


def render_summary_markdown(
    *,
    summary_body: str,
    created_at_utc: str,
    mode: str,
    provider_used: str,
    fallback_triggered: bool,
    source_report_name: str,
    research_question: str,
    dry_run: bool = False,
) -> str:
    """Render a beginner-friendly plain-English summary Markdown document."""
    mode_label = "Dry Run (Offline Mock)" if dry_run else "Live API Summary"
    fallback_status = "Yes (Fell back to Groq)" if fallback_triggered else "No (OpenRouter Primary)"
    return (
        "# Easy-to-Understand Research Summary\n\n"
        "## Summary Metadata\n\n"
        "| Field | Value |\n"
        "| --- | --- |\n"
        f"| **Timestamp** | {created_at_utc} |\n"
        f"| **Mode** | `{mode}` ({mode_label}) |\n"
        f"| **Summarizer Provider Used** | `{provider_used}` |\n"
        f"| **Summarizer Fallback Triggered** | {fallback_status} |\n"
        f"| **Source Research Report** | `{source_report_name}` |\n\n"
        f"**Research Question:** {research_question}\n\n"
        "---\n\n"
        f"{summary_body.strip()}\n"
    )


def write_summary_report(
    *,
    summary_body: str,
    created_at_utc: str,
    archive_timestamp: str,
    mode: str,
    provider_used: str,
    fallback_triggered: bool,
    source_report_name: str,
    research_question: str,
    summaries_dir: Path,
    dry_run: bool = False,
) -> Path:
    """Save a brand-new timestamped plain-English summary .md file inside summaries/."""
    resolved_dir = summaries_dir.resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)
    timestamp_slug = archive_timestamp or datetime.now().strftime("%Y-%m-%d_%H%M%S")
    summary_path = _next_unique_summary_path(resolved_dir, timestamp_slug)

    content = render_summary_markdown(
        summary_body=summary_body,
        created_at_utc=created_at_utc,
        mode=mode,
        provider_used=provider_used,
        fallback_triggered=fallback_triggered,
        source_report_name=source_report_name,
        research_question=research_question,
        dry_run=dry_run,
    )
    summary_path.write_text(content, encoding="utf-8")
    return summary_path
