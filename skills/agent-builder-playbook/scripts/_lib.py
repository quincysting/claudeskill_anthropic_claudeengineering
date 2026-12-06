"""Shared file formats for the skill's scripts: front matter, scenario cards, the source catalog.

Standard library only; Python 3.9+.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple, Union

CARD_SECTIONS = (
    "You are here when",
    "Decide first",
    "Recommended design",
    "Build it",
    "Verify",
    "Pitfalls",
    "From practice",
    "References",
    "Further reading",
)
AUDIENCES = ("claude-code", "agent-builder", "both")

Value = Union[str, List[str]]
_KEY_LINE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*)$")


class FrontMatterError(ValueError):
    """The text has no front matter, or a line in it cannot be parsed."""


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _parse_value(raw: str) -> Value:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        return [_strip_quotes(part) for part in inner.split(",")] if inner else []
    return _strip_quotes(raw)


def parse_front_matter(text: str) -> Tuple[Dict[str, Value], str]:
    """Split `---` front matter from the body. Values are scalars or inline `[a, b]` lists."""
    text = text.lstrip("﻿").replace("\r\n", "\n")
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise FrontMatterError("no front matter: the first line must be ---")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise FrontMatterError("front matter is not closed with ---") from None
    data: Dict[str, Value] = {}
    inner = lines[1:end]
    i = 0
    while i < len(inner):
        line = inner[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        match = _KEY_LINE.match(line)
        if not match:
            raise FrontMatterError(f"line {i + 2}: expected 'key: value', got {line!r}")
        block: List[str] = []
        i += 1
        while i < len(inner) and (not inner[i].strip() or inner[i][:1] in (" ", "\t") or inner[i].startswith("- ")):
            block.append(inner[i])
            i += 1
        data[match.group(1)] = _block_value(match.group(2).strip(), block)
    return data, "\n".join(lines[end + 1 :])


def _block_value(raw: str, block: List[str]) -> Value:
    """A value plus the indented lines under it: a folded or literal scalar, a block list, a
    nested map (kept as text) or a plain scalar continued on the next lines."""
    items = [line.strip() for line in block if line.strip()]
    if raw in (">", ">-", ">+", "|", "|-", "|+"):
        return (" " if raw.startswith(">") else "\n").join(items)
    if not items:
        return _parse_value(raw)
    if not raw and all(item == "-" or item.startswith("- ") for item in items):
        return [_strip_quotes(item[1:].strip()) for item in items]
    if not raw:
        return "\n".join(items)
    return _parse_value(" ".join([raw] + items))


@dataclass(frozen=True)
class Card:
    id: str
    title: str
    audience: str
    tags: Tuple[str, ...]
    triggers: Tuple[str, ...]
    summary: str
    official_refs: Tuple[str, ...]
    further_reading: Tuple[str, ...]
    verified_on: str
    path: Path


def _as_tuple(value: Value) -> Tuple[str, ...]:
    if isinstance(value, list):
        return tuple(v for v in value if v)
    return (value,) if value else ()


def _as_str(value: Value) -> str:
    return ", ".join(value) if isinstance(value, list) else value


def read_card(path: Path) -> Card:
    data, _ = parse_front_matter(path.read_text(encoding="utf-8"))
    return Card(
        id=_as_str(data.get("id", "")),
        title=_as_str(data.get("title", "")),
        audience=_as_str(data.get("audience", "")),
        tags=_as_tuple(data.get("tags", [])),
        triggers=_as_tuple(data.get("triggers", [])),
        summary=_as_str(data.get("summary", "")),
        official_refs=_as_tuple(data.get("official_refs", [])),
        further_reading=_as_tuple(data.get("further_reading", [])),
        verified_on=_as_str(data.get("verified_on", "")),
        path=path,
    )


def load_cards(directory: Path) -> List[Card]:
    """Every `S*.md` card in `directory`, sorted by id. Duplicate ids are an error."""
    cards: List[Card] = []
    seen: Dict[str, Path] = {}
    for path in sorted(Path(directory).glob("S*.md")):
        card = read_card(path)
        if card.id in seen:
            raise ValueError(f"duplicate card id {card.id}: {seen[card.id].name} and {path.name}")
        seen[card.id] = path
        cards.append(card)
    return sorted(cards, key=lambda c: c.id)


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    url: str
    publisher: str
    kind: str
    last_verified: str
    topics: Tuple[str, ...]


def load_sources(path: Path) -> Dict[str, Source]:
    """Read the citation catalog `{"version": 1, "generated": ..., "sources": [...]}`."""
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    sources: Dict[str, Source] = {}
    for entry in data["sources"]:
        sources[entry["id"]] = Source(
            id=entry["id"],
            title=entry["title"],
            url=entry["url"],
            publisher=entry.get("publisher", "Anthropic"),
            kind=entry.get("kind", ""),
            last_verified=entry.get("last_verified", ""),
            topics=tuple(entry.get("topics", [])),
        )
    return sources


def skill_root() -> Path:
    """The skill folder: the parent of `scripts/`."""
    return Path(__file__).resolve().parent.parent


def use_utf8_stdout() -> None:
    """Print UTF-8 whatever the console code page is (Windows consoles default to legacy pages)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
