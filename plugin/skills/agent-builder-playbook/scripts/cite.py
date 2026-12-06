#!/usr/bin/env python3
"""Print the official references for a scenario card, or for a topic, from the verified catalog.

Usage: cite.py CARD_ID | --tag TAG [--json] [--dir PATH] [--sources PATH]

Only URLs present in references/sources.json can be printed, so a citation can never be
invented. Exit codes: 0 printed, 1 the card names an id missing from the catalog, 2 usage
(including an unknown card or tag).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

from _lib import Source, load_cards, load_sources, skill_root, use_utf8_stdout


def line(source: Source) -> str:
    return f"- [{source.title}]({source.url}) — {source.publisher} {source.kind}, verified {source.last_verified}"


def as_dict(source: Source) -> dict:
    return {
        "id": source.id,
        "title": source.title,
        "url": source.url,
        "publisher": source.publisher,
        "kind": source.kind,
        "last_verified": source.last_verified,
    }


def main(argv: List[str]) -> int:
    use_utf8_stdout()
    parser = argparse.ArgumentParser(description="Print official references from the verified catalog.")
    parser.add_argument("card", nargs="?", help="card id, for example S03")
    parser.add_argument("--tag", help="print every catalog source with this topic tag")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--dir", type=Path, default=skill_root() / "scenarios")
    parser.add_argument("--sources", type=Path, default=skill_root() / "references" / "sources.json")
    args = parser.parse_args(argv)

    if bool(args.card) == bool(args.tag):
        parser.print_usage(sys.stderr)
        print("cite.py: error: give a card id or --tag, not both", file=sys.stderr)
        return 2
    try:
        sources = load_sources(args.sources)
    except (OSError, ValueError, KeyError) as exc:
        print(f"cite.py: cannot read the catalog {args.sources}: {exc}", file=sys.stderr)
        return 2

    if args.tag:
        chosen = [sources[k] for k in sorted(sources) if args.tag in sources[k].topics]
        if not chosen:
            known = sorted({topic for source in sources.values() for topic in source.topics})
            print(f"cite.py: no source has tag {args.tag!r}; known tags: {', '.join(known)}", file=sys.stderr)
            return 2
    else:
        try:
            cards = {c.id: c for c in load_cards(args.dir)}
        except (OSError, ValueError) as exc:
            print(f"cite.py: cannot read cards in {args.dir}: {exc}", file=sys.stderr)
            return 2
        card = cards.get(args.card.upper())
        if card is None:
            print(f"cite.py: no card {args.card}; run find_scenario.py or read INDEX.md", file=sys.stderr)
            return 2
        missing = [ref for ref in card.official_refs if ref not in sources]
        if missing:
            print(f"cite.py: {card.id} cites ids missing from the catalog: {', '.join(missing)}", file=sys.stderr)
            return 1
        chosen = [sources[ref] for ref in card.official_refs]

    if args.json:
        print(json.dumps([as_dict(s) for s in chosen], ensure_ascii=False, indent=2))
    else:
        for source in chosen:
            print(line(source))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
