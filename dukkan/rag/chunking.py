"""Split a Markdown policy file into chunks that each answer one kind of question.

Two strategies:
- "heading" (default): one chunk per numbered heading, for example §2.1.
  Small, focused chunks.
- "section": one chunk per top-level section, for example all of §2 with
  §2.1–§2.3 inside it. Fewer, bigger chunks with more context.
Try the other one in Lab 2d and measure whether it helps.

Every chunk keeps its heading path in the text ("Returns policy > 2. Time
limits > 2.1 Unworn items"), so a small chunk still says what it is about.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
SECTION_NUM_RE = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+")


@dataclass
class Chunk:
    text: str  # what gets embedded and shown to the model
    doc: str  # file name, e.g. "returns.en.md"
    topic: str  # returns, shipping or warranty
    language: str  # "en" or "ar"
    section: str  # e.g. "§2.1" ("" for text before the first numbered heading)
    title: str  # heading text, e.g. "2.1 Unworn and unused items"
    metadata: dict = field(default_factory=dict)

    @property
    def citation(self) -> str:
        """How the agent should cite this chunk, e.g. "returns.en.md §2.1"."""
        return f"{self.doc} {self.section}".strip()

    def payload(self) -> dict:
        return {
            "text": self.text,
            "doc": self.doc,
            "topic": self.topic,
            "language": self.language,
            "section": self.section,
            "title": self.title,
            "citation": self.citation,
            **self.metadata,
        }


def parse_doc_name(path: Path) -> tuple[str, str]:
    """'returns.en.md' -> ('returns', 'en')."""
    parts = path.name.split(".")
    if len(parts) < 3:
        raise ValueError(f"Expected <topic>.<language>.md, got {path.name}")
    return parts[0], parts[1]


def _sections(lines: list[str]):
    """Yield (heading_path, level, title, body_lines) for every heading."""
    path: list[tuple[int, str]] = []
    current_title, current_level, body = None, 0, []
    for line in lines:
        m = HEADING_RE.match(line)
        if m:
            if current_title is not None:
                yield [t for _, t in path], current_level, current_title, body
            level, title = len(m.group(1)), m.group(2)
            path = [(lv, t) for lv, t in path if lv < level] + [(level, title)]
            current_title, current_level, body = title, level, []
        else:
            body.append(line)
    if current_title is not None:
        yield [t for _, t in path], current_level, current_title, body


def _body_text(body: list[str]) -> str:
    return re.sub(r"\n{3,}", "\n\n", "\n".join(body)).strip()


def chunk_file(path: Path, strategy: str = "heading") -> list[Chunk]:
    if strategy not in ("heading", "section"):
        raise ValueError("strategy must be 'heading' or 'section'")
    topic, language = parse_doc_name(path)
    lines = path.read_text(encoding="utf-8").splitlines()
    chunks: list[Chunk] = []

    def add(heading_path, title, text):
        num = SECTION_NUM_RE.match(title)
        chunks.append(
            Chunk(
                text=f"{' > '.join(heading_path)}\n\n{text}",
                doc=path.name,
                topic=topic,
                language=language,
                section=f"§{num.group(1)}" if num else "",
                title=title,
                metadata={"strategy": strategy},
            )
        )

    if strategy == "heading":
        for heading_path, level, title, body in _sections(lines):
            text = _body_text(body)
            # Skip empty parent headings and the document title with its
            # "this is a fictional policy" note: neither answers a question.
            if text and SECTION_NUM_RE.match(title):
                add(heading_path, title, text)
        return chunks

    # strategy == "section": merge every sub-heading into its top-level section
    group = None  # [heading_path, title, lines]
    for heading_path, level, title, body in _sections(lines):
        if level <= 2:
            if group and _body_text(group[2]):
                add(group[0], group[1], _body_text(group[2]))
            group = [heading_path, title, list(body)] if SECTION_NUM_RE.match(title) else None
        elif group is not None:
            group[2] += ["", f"{title}", *body]
    if group and _body_text(group[2]):
        add(group[0], group[1], _body_text(group[2]))
    return chunks


def chunk_folder(folder: Path, strategy: str = "heading") -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(folder.glob("*.md")):
        chunks.extend(chunk_file(path, strategy))
    return chunks
