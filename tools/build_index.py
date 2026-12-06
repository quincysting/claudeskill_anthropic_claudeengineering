#!/usr/bin/env python3
"""Maintainer tool: write scenarios/INDEX.md from the cards' front matter.

Usage: build_index.py --scenarios plugin/skills/agent-builder-playbook/scenarios [--readme README.md]
The index, and the README catalogue between its marker comments, are generated, never hand-edited;
`gates.py index` fails when either is out of date.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugin" / "skills" / "agent-builder-playbook" / "scripts"))

from _lib import Card, load_cards  # noqa: E402

GROUPS = (
    ("Steer Claude Code", ("claude-code", "both")),
    ("Build your own agent (Claude API and Agent SDK)", ("agent-builder",)),
)


START, END = "<!-- catalogue:start -->", "<!-- catalogue:end -->"


def line(card: Card, prefix: str = "") -> str:
    both = " *(also for agent builders)*" if card.audience == "both" else ""
    return f"- **{card.id}** [{card.title}]({prefix}{card.path.name}){both}: {card.summary}"


def catalogue(scenarios: Path, readme: Path) -> str:
    """The README's catalogue block, with links relative to the README."""
    prefix = os.path.relpath(scenarios, readme.parent).replace("\\", "/") + "/"
    cards = load_cards(scenarios)
    out: List[str] = [START, f"Generated from the cards by `tools/build_index.py`. {len(cards)} scenarios."]
    for heading, audiences in GROUPS:
        group = [card for card in cards if card.audience in audiences]
        out += ["", f"### {heading} ({len(group)})", ""]
        out += [line(card, prefix) for card in group]
    return "\n".join(out + [END])


def splice(text: str, block: str) -> str:
    """Replace the text between the catalogue markers; ValueError if they are missing."""
    head, sep, rest = text.partition(START)
    _, sep2, tail = rest.partition(END)
    if not (sep and sep2):
        raise ValueError(f"README needs the markers {START} and {END}")
    return head + block + tail


def render(scenarios: Path) -> str:
    cards = load_cards(scenarios)
    out: List[str] = [
        "# Scenario index",
        "",
        "Generated from the cards' front matter by `tools/build_index.py`; do not edit by hand.",
        "Find a card by the situation in plain words with `python scripts/find_scenario.py \"...\"`,",
        "or pick one below. Read at most two cards for one request.",
    ]
    for heading, audiences in GROUPS:
        out += ["", f"## {heading}", ""]
        out += [line(card) for card in cards if card.audience in audiences]
    return "\n".join(out) + "\n"


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description="Write scenarios/INDEX.md from card front matter.")
    parser.add_argument("--scenarios", type=Path, required=True)
    parser.add_argument("--readme", type=Path, help="also refresh the catalogue block in this README")
    args = parser.parse_args(argv)
    target = args.scenarios / "INDEX.md"
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(render(args.scenarios))
    print(f"wrote {target}")
    if args.readme:
        try:
            text = splice(args.readme.read_text(encoding="utf-8"), catalogue(args.scenarios, args.readme))
        except ValueError as err:
            print(err, file=sys.stderr)
            return 2
        with open(args.readme, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        print(f"wrote {args.readme}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
