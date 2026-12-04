"""Unit tests for the Multi-Agent Theoretical Physics & Historical Research Sandbox."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from main import build_arg_parser
from sandbox.agents import (
    AgentAPIError,
    DryRunGeminiAgent,
    DryRunGroqAgent,
    LeadPhysicistAgent,
    PhysicsAgent,
    SummarizerAgent,
)
from sandbox.config import HARD_MAX_ROUNDS, ConfigurationError, SandboxConfig, load_config
from sandbox.input_loader import InputLoadError, load_research_context
from sandbox.orchestrator import DebateOrchestrator
from sandbox.prompts import (
    GEMINI_LEAD_SYSTEM_PROMPT,
    GROQ_SKEPTIC_SYSTEM_PROMPT,
    SYNTHESIS_SYSTEM_PROMPT,
    build_skeptic_round_prompt,
    build_synthesis_prompt,
    get_prompt_profile,
)
from sandbox.report_writer import (
    REQUIRED_SECTIONS,
    render_markdown_report,
    write_markdown_report,
    write_markdown_report_with_archive,
    write_summary_report,
)


class TestConfigGuardrails(unittest.TestCase):
    def test_rejects_missing_api_keys_in_live_mode(self) -> None:
        cfg = SandboxConfig(gemini_api_key="", groq_api_key="real-key", dry_run=False)
        with self.assertRaises(ConfigurationError):
            cfg.validate()

    def test_rejects_placeholder_api_keys_in_live_mode(self) -> None:
        cfg = SandboxConfig(
            gemini_api_key="your_gemini_api_key_here",
            groq_api_key="gsk_valid_key",
            dry_run=False,
        )
        with self.assertRaises(ConfigurationError):
            cfg.validate()

    def test_enforces_hard_max_rounds_cap(self) -> None:
        cfg = SandboxConfig(
            gemini_api_key="k1",
            groq_api_key="k2",
            max_rounds=HARD_MAX_ROUNDS + 1,
            dry_run=True,
        )
        with self.assertRaises(ConfigurationError):
            cfg.validate()

    def test_enforces_minimum_rate_limit_delay_in_live_mode(self) -> None:
        cfg = SandboxConfig(
            gemini_api_key="live-gemini-key",
            groq_api_key="live-groq-key",
            rate_limit_delay=0.1,
            dry_run=False,
        )
        with self.assertRaises(ConfigurationError):
            cfg.validate()

    def test_rejects_invalid_mode(self) -> None:
        with self.assertRaises(ConfigurationError):
            load_config(env_file=None, mode="astrology", dry_run=True)

    def test_accepts_openrouter_and_groq_without_gemini_in_live_mode(self) -> None:
        cfg = SandboxConfig(
            openrouter_api_key="sk-or-v1-live-key",
            gemini_api_key="",
            groq_api_key="gsk_live_key",
            dry_run=False,
        )
        cfg.validate()
        self.assertTrue(cfg.has_openrouter_key)
        self.assertFalse(cfg.has_gemini_key)

    def test_accepts_gemini_and_groq_without_openrouter_in_live_mode(self) -> None:
        cfg = SandboxConfig(
            openrouter_api_key="",
            gemini_api_key="gemini_live_key",
            groq_api_key="gsk_live_key",
            dry_run=False,
        )
        cfg.validate()
        self.assertFalse(cfg.has_openrouter_key)
        self.assertTrue(cfg.has_gemini_key)


class TestInputLoader(unittest.TestCase):
    def test_loads_txt_and_md_and_ignores_other_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a_notes.md").write_text("Morris-Thorne metric", encoding="utf-8")
            (root / "b_notes.txt").write_text("Chronology protection", encoding="utf-8")
            (root / "ignored.py").write_text("print('ignore me')", encoding="utf-8")

            bundle = load_research_context(root)
            self.assertEqual(bundle.source_names, ["a_notes.md", "b_notes.txt"])
            self.assertIn("Morris-Thorne metric", bundle.combined_text)
            self.assertIn("Chronology protection", bundle.combined_text)
            self.assertNotIn("ignore me", bundle.combined_text)
            self.assertFalse(bundle.was_truncated)

    def test_raises_when_no_supported_files_exist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(InputLoadError):
                load_research_context(root)

    def test_truncates_when_exceeding_max_context_chars(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "long.txt").write_text("A" * 2000, encoding="utf-8")
            bundle = load_research_context(root, max_context_chars=600)
            self.assertTrue(bundle.was_truncated)
            self.assertIn("[TRUNCATED:", bundle.combined_text)


class TestPromptsAndModes(unittest.TestCase):
    def test_zero_hallucination_label_present_in_all_system_prompts(self) -> None:
        required_label = "Unverified / Theoretical Hypothesis"
        self.assertIn(required_label, GEMINI_LEAD_SYSTEM_PROMPT)
        self.assertIn(required_label, GROQ_SKEPTIC_SYSTEM_PROMPT)
        self.assertIn(required_label, SYNTHESIS_SYSTEM_PROMPT)

    def test_anti_repetition_directive_applies_in_round_2_and_later(self) -> None:
        round1 = build_skeptic_round_prompt(
            round_number=1,
            max_rounds=3,
            research_question="Q",
            context_text="ctx",
            latest_lead_response="resp1",
            transcript_summary="",
            mode="physics",
        )
        round2 = build_skeptic_round_prompt(
            round_number=2,
            max_rounds=3,
            research_question="Q",
            context_text="ctx",
            latest_lead_response="resp2",
            transcript_summary="round 1 transcript",
            mode="physics",
        )
        self.assertNotIn("STRICT ANTI-REPETITION DIRECTIVE", round1)
        self.assertIn("STRICT ANTI-REPETITION DIRECTIVE", round2)
        self.assertIn("Do NOT repeat objections already raised", round2)

    def test_physics_synthesis_prompt_enforces_mechanism_tags_and_traversability_distinction(self) -> None:
        synth = build_synthesis_prompt(
            research_question="Q",
            source_names=["note.md"],
            full_transcript="transcript",
            mode="physics",
        )
        for required_tag in (
            "Spacetime Geometry / Topology",
            "Mechanism for Backward Time Travel",
            "Primary Physical / Quantum Blocker",
            "Status",
            "Established GR Solution",
            "Speculative",
            "[Unverified / Theoretical Hypothesis]",
            "mathematical spacetime structures",
            "physical traversability / macroscopic past access",
        ):
            self.assertIn(required_tag, synth)

    def test_history_mode_prompt_selection_and_cli_flag(self) -> None:
        parser = build_arg_parser()
        default_args = parser.parse_args([])
        self.assertEqual(default_args.mode, "physics")

        history_args = parser.parse_args(
            ["--mode", "history", "--openrouter-model", "openrouter/free", "--dry-run"]
        )
        self.assertEqual(history_args.mode, "history")
        self.assertEqual(history_args.openrouter_model, "openrouter/free")

        profile = get_prompt_profile("history")
        self.assertEqual(profile.mode, "history")
        self.assertIn("Lead Archaeologist", profile.lead_role)
        self.assertIn("Critical Archaeologist", profile.skeptic_role)
        self.assertEqual(profile.speculation_label, "[Unverified / Historical Speculation]")
        self.assertIn("[Unverified / Historical Speculation]", profile.lead_system_prompt)
        self.assertIn("[Unverified / Historical Speculation]", profile.skeptic_system_prompt)
        self.assertIn("do NOT repeat objections already raised", profile.skeptic_system_prompt)

    def test_curiosity_wonder_tone_and_curiosity_spark_in_prompts(self) -> None:
        self.assertIn("child-like wonder", GEMINI_LEAD_SYSTEM_PROMPT)
        self.assertIn("What if?", GEMINI_LEAD_SYSTEM_PROMPT)
        self.assertIn("let's see where the universe pushes back", GROQ_SKEPTIC_SYSTEM_PROMPT)
        self.assertIn('Curiosity Spark / Next "What If?" Question', SYNTHESIS_SYSTEM_PROMPT)

        physics_synth = build_synthesis_prompt(
            research_question="Q",
            source_names=["note.md"],
            full_transcript="transcript",
            mode="physics",
        )
        history_synth = build_synthesis_prompt(
            research_question="Q",
            source_names=["site.md"],
            full_transcript="transcript",
            mode="history",
        )
        self.assertIn('Curiosity Spark / Next "What If?" Question', physics_synth)
        self.assertIn('Curiosity Spark / Next "What If?" Question', history_synth)
        self.assertIn("LaTeX", physics_synth)
        self.assertIn("```mermaid```", physics_synth)


class TestOrchestratorArchivingAndMetadata(unittest.TestCase):
    def test_orchestrator_runs_exact_rounds_applies_sleep_and_exports_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_dir = root / "inputs"
            input_dir.mkdir()
            (input_dir / "sample.md").write_text("Closed timelike curves note.", encoding="utf-8")
            output_file = root / "research_log.md"

            sleep_calls: list[float] = []
            cfg = SandboxConfig(
                gemini_api_key="",
                groq_api_key="",
                max_rounds=3,
                rate_limit_delay=1.5,
                input_path=input_dir,
                output_path=output_file,
                dry_run=True,
            )

            bundle = load_research_context(input_dir)
            orchestrator = DebateOrchestrator(
                config=cfg,
                lead_agent=DryRunGeminiAgent(mode="physics"),
                skeptic_agent=DryRunGroqAgent(mode="physics"),
                sleep_fn=sleep_calls.append,
                progress_fn=lambda _msg: None,
            )
            result = orchestrator.run(bundle)

            self.assertEqual(len(result.rounds), 3)
            # 2 pauses per round (after lead, after skeptic) across 3 rounds = 6 rate-limit pauses
            self.assertEqual(sleep_calls, [1.5] * 6)

            written = write_markdown_report(result, output_file)
            self.assertTrue(written.exists())
            report = render_markdown_report(result)
            for heading in REQUIRED_SECTIONS:
                self.assertIn(heading, report)
            self.assertIn("Unverified / Theoretical Hypothesis", report)
            self.assertIn("### Round 1", report)
            self.assertIn("### Round 3", report)

    def test_run_metadata_block_and_timestamped_archive_prevent_overwrites(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_dir = root / "inputs"
            input_dir.mkdir()
            (input_dir / "01_wormhole.md").write_text("Morris-Thorne throat.", encoding="utf-8")
            (input_dir / "02_kerr.txt").write_text("Kerr Cauchy horizon.", encoding="utf-8")
            output_file = root / "research_log.md"
            runs_dir = root / "runs"

            bundle = load_research_context(input_dir)
            cfg = SandboxConfig(
                gemini_api_key="",
                groq_api_key="",
                openrouter_model="openrouter/free",
                gemini_model="gemini-2.5-flash",
                groq_model="openai/gpt-oss-120b",
                max_rounds=2,
                rate_limit_delay=0.0,
                input_path=input_dir,
                output_path=output_file,
                runs_dir=runs_dir,
                mode="physics",
                dry_run=True,
            )
            lead_wrapper = LeadPhysicistAgent(
                primary_agent=DryRunGeminiAgent(model=cfg.openrouter_model, mode="physics"),
                fallback_agent=DryRunGeminiAgent(model=cfg.gemini_model, mode="physics"),
                mode="physics",
            )
            orchestrator = DebateOrchestrator(
                config=cfg,
                lead_agent=lead_wrapper,
                skeptic_agent=DryRunGroqAgent(model=cfg.groq_model, mode="physics"),
                sleep_fn=lambda _s: None,
                progress_fn=lambda _msg: None,
            )
            result = orchestrator.run(bundle)

            latest_1, archive_1 = write_markdown_report_with_archive(
                result, output_file, runs_dir=runs_dir
            )
            latest_2, archive_2 = write_markdown_report_with_archive(
                result, output_file, runs_dir=runs_dir
            )

            self.assertTrue(latest_1.exists())
            self.assertTrue(archive_1.exists())
            self.assertTrue(archive_2.exists())
            self.assertNotEqual(archive_1, archive_2)
            self.assertEqual(latest_1, latest_2)
            self.assertRegex(
                archive_1.name,
                re.compile(r"^\d{4}-\d{2}-\d{2}_\d{6}_research\.md$"),
            )

            report_text = latest_1.read_text(encoding="utf-8")
            self.assertEqual(report_text, archive_1.read_text(encoding="utf-8"))
            for metadata_label in (
                "## Run Metadata",
                "**Timestamp**",
                "**Agent 1 Primary (OpenRouter)**",
                "**Agent 1 Fallback (Gemini)**",
                "**Agent 1 Fallback Triggered**",
                "**Agent 2 (Groq)**",
                "**Rounds Executed**",
                "**Delay Used**",
                "**Input Files Loaded**",
                "**Total Context Characters**",
                "openrouter/free",
                "gemini-2.5-flash",
                f"{bundle.total_chars:,}",
                "01_wormhole.md",
                "02_kerr.txt",
            ):
                self.assertIn(metadata_label, report_text)

    def test_history_mode_dry_run_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_dir = root / "site_notes"
            input_dir.mkdir()
            (input_dir / "pompeii_house.md").write_text(
                "Atrium impluvium and carbonized bread loaves attested in excavation layers.",
                encoding="utf-8",
            )
            output_file = root / "research_log.md"
            runs_dir = root / "runs"

            cfg = load_config(
                env_file=None,
                input_path=input_dir,
                output_path=output_file,
                runs_dir=runs_dir,
                mode="history",
                max_rounds=2,
                rate_limit_delay=0.0,
                dry_run=True,
            )
            bundle = load_research_context(input_dir)
            orchestrator = DebateOrchestrator(
                config=cfg,
                lead_agent=DryRunGeminiAgent(model=cfg.gemini_model, mode="history"),
                skeptic_agent=DryRunGroqAgent(model=cfg.groq_model, mode="history"),
                sleep_fn=lambda _s: None,
                progress_fn=lambda _msg: None,
            )
            result = orchestrator.run(bundle)
            latest_path, archive_path = write_markdown_report_with_archive(
                result, output_file, runs_dir=runs_dir
            )

            text = latest_path.read_text(encoding="utf-8")
            self.assertTrue(archive_path.exists())
            self.assertIn("# Archaeological & Historical Reconstruction Log", text)
            self.assertIn("## Reconstructed Site & Daily Life", text)
            self.assertIn("## Critical Objections & Evidentiary Gaps", text)
            self.assertIn("## Current Archaeological Consensus / Open Questions", text)
            self.assertIn("[Unverified / Historical Speculation]", text)
            self.assertIn("`history`", text)


class _StubAgent(PhysicsAgent):
    def __init__(self, name: str, model: str, *, error: Exception | None = None, reply: str = "ok") -> None:
        self.name = name
        self.role = "Lead"
        self.model = model
        self._error = error
        self._reply = reply
        self.calls = 0

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self.calls += 1
        if self._error is not None:
            raise self._error
        return self._reply


class TestOpenRouterPrimaryGeminiFallback(unittest.TestCase):
    def test_openrouter_called_first_when_both_providers_exist(self) -> None:
        openrouter = _StubAgent("Agent 1 (OpenRouter)", "openrouter/free", reply="from-openrouter")
        gemini = _StubAgent("Agent 1 (Gemini)", "gemini-2.5-flash", reply="from-gemini")
        logs: list[str] = []

        lead = LeadPhysicistAgent(primary_agent=openrouter, fallback_agent=gemini, log_fn=logs.append)
        output = lead.generate("sys", "user")

        self.assertEqual(output, "from-openrouter")
        self.assertEqual(openrouter.calls, 1)
        self.assertEqual(gemini.calls, 0)
        self.assertFalse(lead.fallback_triggered)
        self.assertEqual(logs, [])

    def test_openrouter_429_triggers_sticky_gemini_fallback(self) -> None:
        openrouter = _StubAgent(
            "Agent 1 (OpenRouter)",
            "openrouter/free",
            error=AgentAPIError("OpenRouter API call failed: 429 Too Many Requests"),
        )
        gemini = _StubAgent("Agent 1 (Gemini)", "gemini-2.5-flash", reply="from-gemini")
        logs: list[str] = []

        lead = LeadPhysicistAgent(primary_agent=openrouter, fallback_agent=gemini, log_fn=logs.append)
        first = lead.generate("sys", "round 1")
        second = lead.generate("sys", "round 2")

        self.assertEqual(first, "from-gemini")
        self.assertEqual(second, "from-gemini")
        self.assertEqual(openrouter.calls, 1)  # Pinned to Gemini after 429
        self.assertEqual(gemini.calls, 2)
        self.assertTrue(lead.fallback_triggered)
        self.assertIn("[Agent 1] OpenRouter rate-limited/unavailable -> falling back to Gemini", logs)

    def test_openrouter_503_triggers_gemini_fallback_without_failing_run(self) -> None:
        openrouter = _StubAgent(
            "Agent 1 (OpenRouter)",
            "openrouter/free",
            error=AgentAPIError("OpenRouter API call failed: 503 Service Unavailable"),
        )
        gemini = _StubAgent("Agent 1 (Gemini)", "gemini-2.5-flash", reply="from-gemini-503")
        logs: list[str] = []

        lead = LeadPhysicistAgent(primary_agent=openrouter, fallback_agent=gemini, log_fn=logs.append)
        output = lead.generate("sys", "round 1")

        self.assertEqual(output, "from-gemini-503")
        self.assertEqual(openrouter.calls, 1)
        self.assertEqual(gemini.calls, 1)
        self.assertTrue(lead.fallback_triggered)
        self.assertIn("[Agent 1] OpenRouter rate-limited/unavailable -> falling back to Gemini", logs)

    def test_openrouter_empty_response_triggers_gemini_fallback(self) -> None:
        openrouter = _StubAgent(
            "Agent 1 (OpenRouter)",
            "openrouter/free",
            error=AgentAPIError("OpenRouter API call failed (openrouter/free): OpenRouter returned an empty response."),
        )
        gemini = _StubAgent("Agent 1 (Gemini)", "gemini-2.5-flash", reply="from-gemini-after-empty")
        logs: list[str] = []

        lead = LeadPhysicistAgent(primary_agent=openrouter, fallback_agent=gemini, log_fn=logs.append)
        output = lead.generate("sys", "synthesis")

        self.assertEqual(output, "from-gemini-after-empty")
        self.assertTrue(lead.fallback_triggered)
        self.assertIn("[Agent 1] OpenRouter rate-limited/unavailable -> falling back to Gemini", logs)


class TestPlainEnglishSummarizerLayer(unittest.TestCase):
    def test_summarizer_uses_openrouter_first_and_falls_back_to_groq(self) -> None:
        openrouter_ok = _StubAgent("Agent 1 (OpenRouter)", "openrouter/free", reply="simple-openrouter")
        groq_backup = _StubAgent("Agent 2 (Groq)", "openai/gpt-oss-120b", reply="simple-groq")
        logs: list[str] = []

        summarizer = SummarizerAgent(
            primary_agent=openrouter_ok,
            fallback_agent=groq_backup,
            log_fn=logs.append,
        )
        self.assertEqual(summarizer.generate("sys", "report"), "simple-openrouter")
        self.assertFalse(summarizer.fallback_triggered)
        self.assertEqual(groq_backup.calls, 0)

        openrouter_fail = _StubAgent(
            "Agent 1 (OpenRouter)",
            "openrouter/free",
            error=AgentAPIError("OpenRouter returned an empty response."),
        )
        summarizer_fb = SummarizerAgent(
            primary_agent=openrouter_fail,
            fallback_agent=groq_backup,
            log_fn=logs.append,
        )
        self.assertEqual(summarizer_fb.generate("sys", "report"), "simple-groq")
        self.assertTrue(summarizer_fb.fallback_triggered)
        self.assertEqual(groq_backup.calls, 1)

    def test_write_summary_report_saves_fresh_files_in_summaries_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            summaries_dir = Path(tmp) / "summaries"
            path1 = write_summary_report(
                summary_body="## The Short Answer (TL;DR)\nEasy explanation.",
                created_at_utc="2026-12-04 17:45:00 UTC",
                archive_timestamp="2026-12-04_231500",
                mode="physics",
                provider_used="OpenRouter (openrouter/free)",
                fallback_triggered=False,
                source_report_name="2026-12-04_231500_research.md",
                research_question="Can we travel to the past?",
                summaries_dir=summaries_dir,
                dry_run=True,
            )
            path2 = write_summary_report(
                summary_body="## The Short Answer (TL;DR)\nSecond explanation.",
                created_at_utc="2026-12-04 17:45:00 UTC",
                archive_timestamp="2026-12-04_231500",
                mode="physics",
                provider_used="Groq (openai/gpt-oss-120b)",
                fallback_triggered=True,
                source_report_name="2026-12-04_231500_research_1.md",
                research_question="Can we travel to the past?",
                summaries_dir=summaries_dir,
                dry_run=True,
            )
            self.assertTrue(path1.exists())
            self.assertTrue(path2.exists())
            self.assertNotEqual(path1, path2)
            self.assertIn("2026-12-04_231500_summary.md", path1.name)
            self.assertIn("Easy-to-Understand Research Summary", path1.read_text(encoding="utf-8"))

    def test_orchestrator_falls_back_to_skeptic_for_synthesis_if_lead_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_dir = root / "inputs"
            input_dir.mkdir()
            (input_dir / "note.md").write_text("Wormhole physics note.", encoding="utf-8")

            class _FailOnSynthesisLead(PhysicsAgent):
                name = "Agent 1"
                role = "Lead"
                model = "openrouter/free"

                def generate(self, system_prompt: str, user_prompt: str) -> str:
                    if "TASK — FINAL SYNTHESIS:" in user_prompt:
                        raise AgentAPIError("503 UNAVAILABLE")
                    return "Round 1 proposal."

            skeptic = _StubAgent(
                "Agent 2 (Groq)",
                "openai/gpt-oss-120b",
                reply="## Proposed Mechanisms\nA\n## Critical Objections & Blockers\nB\n## Current Physics Consensus / Open Questions\nC",
            )
            cfg = SandboxConfig(max_rounds=1, rate_limit_delay=0.0, input_path=input_dir, dry_run=True)
            bundle = load_research_context(input_dir)
            orch = DebateOrchestrator(
                config=cfg,
                lead_agent=_FailOnSynthesisLead(),
                skeptic_agent=skeptic,
                sleep_fn=lambda _s: None,
                progress_fn=lambda _m: None,
            )
            result = orch.run(bundle)
            self.assertIn("## Proposed Mechanisms", result.synthesis_markdown)
            self.assertNotIn("Synthesis unavailable", result.synthesis_markdown)


if __name__ == "__main__":
    unittest.main()
