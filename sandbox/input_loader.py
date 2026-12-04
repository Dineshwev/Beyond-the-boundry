"""Local text/markdown input loader for curated theoretical physics context."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".txt", ".md"})


class InputLoadError(RuntimeError):
    """Raised when no valid local research context files can be loaded."""


@dataclass(frozen=True)
class ContextDocument:
    """A single local .txt or .md research note loaded into the sandbox."""

    name: str
    path: Path
    content: str
    char_count: int
    truncated: bool = False


@dataclass(frozen=True)
class ResearchContextBundle:
    """Aggregated research context ready to inject into agent prompts."""

    documents: tuple[ContextDocument, ...]
    combined_text: str
    total_chars: int
    was_truncated: bool

    @property
    def source_names(self) -> list[str]:
        return [doc.name for doc in self.documents]


def discover_context_files(input_path: Path) -> list[Path]:
    """Return a deterministic sorted list of local .txt and .md files."""
    resolved = input_path.resolve()
    if not resolved.exists():
        raise InputLoadError(f"Input path does not exist: {input_path}")

    if resolved.is_file():
        if resolved.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise InputLoadError(
                f"Unsupported file type {resolved.suffix!r}. "
                f"Only {sorted(SUPPORTED_EXTENSIONS)} files are supported."
            )
        return [resolved]

    if resolved.is_dir():
        files = sorted(
            p
            for p in resolved.rglob("*")
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
        )
        if not files:
            raise InputLoadError(
                f"No .txt or .md files found inside directory: {input_path}"
            )
        return files

    raise InputLoadError(f"Input path is neither a file nor a directory: {input_path}")


def load_research_context(
    input_path: Path,
    *,
    max_context_chars: int = 60_000,
) -> ResearchContextBundle:
    """Read local .txt/.md files into a structured, bounded context bundle."""
    files = discover_context_files(input_path)
    documents: list[ContextDocument] = []
    sections: list[str] = []
    remaining_chars = max_context_chars
    any_truncated = False

    for file_path in files:
        raw_text = file_path.read_text(encoding="utf-8", errors="replace").strip()
        if not raw_text:
            continue

        if remaining_chars <= 0:
            any_truncated = True
            break

        truncated = False
        text = raw_text
        if len(text) > remaining_chars:
            text = (
                text[:remaining_chars].rstrip()
                + "\n\n[TRUNCATED: Context character limit reached for API quota safety.]"
            )
            truncated = True
            any_truncated = True

        doc = ContextDocument(
            name=file_path.name,
            path=file_path,
            content=text,
            char_count=len(text),
            truncated=truncated,
        )
        documents.append(doc)
        sections.append(f"=== SOURCE: {doc.name} ===\n{doc.content}")
        remaining_chars -= len(raw_text)

    if not documents:
        raise InputLoadError(
            f"All discovered .txt/.md files in {input_path} were empty."
        )

    combined = "\n\n".join(sections)
    return ResearchContextBundle(
        documents=tuple(documents),
        combined_text=combined,
        total_chars=len(combined),
        was_truncated=any_truncated,
    )
