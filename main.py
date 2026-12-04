"""CLI entry point for the Multi-Agent Theoretical Physics & Historical Research Sandbox."""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from sandbox.agents import (
    AgentAPIError,
    DryRunGeminiAgent,
    DryRunGroqAgent,
    DryRunSummarizerAgent,
    GeminiLeadPhysicist,
    GroqSkepticalReviewer,
    LeadPhysicistAgent,
    OpenRouterLeadPhysicist,
    PhysicsAgent,
    SummarizerAgent,
)
from sandbox.config import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    DEFAULT_MAX_ROUNDS,
    DEFAULT_MODE,
    DEFAULT_OPENROUTER_MODEL,
    DEFAULT_RATE_LIMIT_DELAY,
    HARD_MAX_ROUNDS,
    ConfigurationError,
    SandboxConfig,
    load_config,
)
from sandbox.input_loader import InputLoadError, load_research_context
from sandbox.orchestrator import DebateOrchestrator
from sandbox.prompts import (
    SIMPLE_SUMMARY_SYSTEM_PROMPT,
    SUPPORTED_MODES,
    build_simple_summary_prompt,
)
from sandbox.report_writer import (
    render_markdown_report,
    write_markdown_report_with_archive,
    write_summary_report,
)

MAX_SUMMARY_INPUT_CHARS = 12_000


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="physics-sandbox",
        description=(
            "Multi-Agent Research Sandbox: runs a structured, grounded debate between "
            "Agent 1 (OpenRouter primary with automatic Gemini fallback) and Agent 2 (Groq), "
            "exports research_log.md + a timestamped archive in runs/, and generates a "
            "beginner-friendly plain-English summary in summaries/ (OpenRouter 1st -> Groq 2nd)."
        ),
    )
    parser.add_argument(
        "--mode",
        choices=list(SUPPORTED_MODES),
        default=DEFAULT_MODE,
        help=(
            "Research persona mode: 'physics' (Theoretical Physics / Past Time Travel, default) "
            "or 'history' (Archaeological & Historical Reconstruction)."
        ),
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("inputs"),
        help="Path to a local .txt/.md file or directory of context files (default: inputs).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("research_log.md"),
        help="Destination path for the latest Markdown report (default: research_log.md).",
    )
    parser.add_argument(
        "--runs-dir",
        type=Path,
        default=None,
        help="Directory for timestamped run archives (default: runs/ next to --output).",
    )
    parser.add_argument(
        "--summaries-dir",
        type=Path,
        default=None,
        help="Directory for plain-English summaries (default: summaries/ next to --output).",
    )
    parser.add_argument(
        "--summarize-file",
        type=Path,
        default=None,
        help="Skip the debate and directly generate a plain-English summary in summaries/ for an existing .md report.",
    )
    parser.add_argument(
        "--max-rounds",
        type=int,
        default=None,
        help=(
            f"Number of debate rounds (default: {DEFAULT_MAX_ROUNDS} or MAX_ROUNDS in .env; "
            f"hard cap: {HARD_MAX_ROUNDS})."
        ),
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=None,
        help=(
            f"Rate-limit delay in seconds between API calls "
            f"(default: {DEFAULT_RATE_LIMIT_DELAY}s or RATE_LIMIT_DELAY_SECONDS in .env)."
        ),
    )
    parser.add_argument(
        "--question",
        type=str,
        default=None,
        help="Optional custom research question to guide the debate.",
    )
    parser.add_argument(
        "--openrouter-model",
        type=str,
        default=None,
        help=(
            f"Override the OpenRouter primary model for Agent 1 & Summarizer "
            f"(default: OPENROUTER_MODEL in .env or {DEFAULT_OPENROUTER_MODEL})."
        ),
    )
    parser.add_argument(
        "--gemini-model",
        type=str,
        default=None,
        help=(
            f"Override the Gemini fallback model for Agent 1 "
            f"(default: GEMINI_MODEL in .env or {DEFAULT_GEMINI_MODEL})."
        ),
    )
    parser.add_argument(
        "--groq-model",
        type=str,
        default=None,
        help=(
            f"Override the Groq model for Agent 2 & Summarizer fallback "
            f"(default: GROQ_MODEL in .env or {DEFAULT_GROQ_MODEL})."
        ),
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help=(
            "Path to the .env file containing OPENROUTER_API_KEY, GEMINI_API_KEY, and GROQ_API_KEY "
            "(default: .env)."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run the full pipeline offline with mock agents (no API keys or quota used).",
    )
    return parser


def _create_agents(
    config: SandboxConfig,
) -> tuple[PhysicsAgent, PhysicsAgent, SummarizerAgent]:
    if config.dry_run:
        primary_mock = DryRunGeminiAgent(
            model=f"{config.openrouter_model} (dry-run)",
            mode=config.mode,
        )
        fallback_mock = DryRunGeminiAgent(
            model=f"{config.gemini_model} (dry-run)",
            mode=config.mode,
        )
        lead_agent = LeadPhysicistAgent(
            primary_agent=primary_mock,
            fallback_agent=fallback_mock,
            mode=config.mode,
        )
        skeptic_agent = DryRunGroqAgent(
            model=f"{config.groq_model} (dry-run)",
            mode=config.mode,
        )
        summarizer_agent = SummarizerAgent(
            primary_agent=DryRunSummarizerAgent(model=f"{config.openrouter_model} (dry-run)"),
            fallback_agent=DryRunSummarizerAgent(model=f"{config.groq_model} (dry-run)"),
        )
        return lead_agent, skeptic_agent, summarizer_agent

    primary_agent: PhysicsAgent | None = None
    fallback_agent: PhysicsAgent | None = None

    if config.has_openrouter_key:
        primary_agent = OpenRouterLeadPhysicist(
            api_key=config.openrouter_api_key,
            model=config.openrouter_model,
            mode=config.mode,
        )
    if config.has_gemini_key:
        fallback_agent = GeminiLeadPhysicist(
            api_key=config.gemini_api_key,
            model=config.gemini_model,
            mode=config.mode,
        )

    lead_agent = LeadPhysicistAgent(
        primary_agent=primary_agent,
        fallback_agent=fallback_agent,
        mode=config.mode,
    )
    skeptic_agent = GroqSkepticalReviewer(
        api_key=config.groq_api_key,
        model=config.groq_model,
        mode=config.mode,
    )
    summarizer_agent = SummarizerAgent(
        primary_agent=primary_agent,
        fallback_agent=skeptic_agent,
    )
    return lead_agent, skeptic_agent, summarizer_agent


def _trim_for_summary(markdown_text: str) -> str:
    if len(markdown_text) <= MAX_SUMMARY_INPUT_CHARS:
        return markdown_text
    return (
        markdown_text[:MAX_SUMMARY_INPUT_CHARS].rstrip()
        + "\n\n[...later transcript trimmed to stay within free-tier summarizer token limits...]"
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config(
            env_file=args.env_file,
            input_path=args.input,
            output_path=args.output,
            runs_dir=args.runs_dir,
            mode=args.mode,
            max_rounds=args.max_rounds,
            rate_limit_delay=args.delay,
            openrouter_model=args.openrouter_model,
            gemini_model=args.gemini_model,
            groq_model=args.groq_model,
            research_question=args.question,
            dry_run=args.dry_run,
        )
        resolved_summaries_dir = (
            args.summaries_dir
            if args.summaries_dir is not None
            else (config.output_path.resolve().parent / "summaries")
        )
        lead_agent, skeptic_agent, summarizer_agent = _create_agents(config)

        # Standalone summary mode for an existing report
        if args.summarize_file is not None:
            source_file = args.summarize_file.resolve()
            if not source_file.exists():
                raise InputLoadError(f"Report file to summarize does not exist: {args.summarize_file}")
            raw_report = source_file.read_text(encoding="utf-8", errors="replace").strip()
            print(f"[Summary] Generating plain-English summary for {source_file.name} via {summarizer_agent.name}...")
            summary_prompt = build_simple_summary_prompt(
                research_question=config.research_question,
                report_markdown=_trim_for_summary(raw_report),
                mode=config.mode,
            )
            summary_body = summarizer_agent.generate(SIMPLE_SUMMARY_SYSTEM_PROMPT, summary_prompt)
            summary_path = write_summary_report(
                summary_body=summary_body,
                created_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
                archive_timestamp=datetime.now().strftime("%Y-%m-%d_%H%M%S"),
                mode=config.mode,
                provider_used=summarizer_agent.provider_used or summarizer_agent.model,
                fallback_triggered=summarizer_agent.fallback_triggered,
                source_report_name=source_file.name,
                research_question=config.research_question,
                summaries_dir=resolved_summaries_dir,
                dry_run=config.dry_run,
            )
            print(f"\nPlain-English summary saved to:     {summary_path}")
            return 0

        # Full multi-round debate + archive + plain-English summary
        context = load_research_context(
            config.input_path,
            max_context_chars=config.max_context_chars,
        )
        orchestrator = DebateOrchestrator(
            config=config,
            lead_agent=lead_agent,
            skeptic_agent=skeptic_agent,
        )
        result = orchestrator.run(context)
        latest_path, archive_path = write_markdown_report_with_archive(
            result,
            config.output_path,
            runs_dir=config.runs_dir,
        )

        # Plain-English Summarizing Layer (OpenRouter 1st -> Groq 2nd)
        if config.rate_limit_delay > 0:
            time.sleep(config.rate_limit_delay)
        print(f"[Summary] Generating plain-English summary via {summarizer_agent.name}...")
        full_report_md = render_markdown_report(result)
        summary_prompt = build_simple_summary_prompt(
            research_question=result.research_question,
            report_markdown=_trim_for_summary(full_report_md),
            mode=result.mode,
        )
        summary_path: Path | None = None
        try:
            summary_body = summarizer_agent.generate(SIMPLE_SUMMARY_SYSTEM_PROMPT, summary_prompt)
            summary_path = write_summary_report(
                summary_body=summary_body,
                created_at_utc=result.created_at_utc,
                archive_timestamp=result.archive_timestamp,
                mode=result.mode,
                provider_used=summarizer_agent.provider_used or summarizer_agent.model,
                fallback_triggered=summarizer_agent.fallback_triggered,
                source_report_name=archive_path.name,
                research_question=result.research_question,
                summaries_dir=resolved_summaries_dir,
                dry_run=result.dry_run,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[Summary] Warning: plain-English summary step failed ({exc}).", file=sys.stderr)

    except (ConfigurationError, InputLoadError, AgentAPIError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted by user. Exiting cleanly.", file=sys.stderr)
        return 130

    print(f"\nLatest research report exported to: {latest_path}")
    print(f"Timestamped archive saved to:       {archive_path}")
    if summary_path is not None:
        print(f"Plain-English summary saved to:     {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
