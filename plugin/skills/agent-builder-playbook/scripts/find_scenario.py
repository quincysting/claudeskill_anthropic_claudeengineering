#!/usr/bin/env python3
"""Find the scenario cards that match a situation described in plain words.

Usage: find_scenario.py QUERY... [--top N] [--json] [--dir PATH]

Ranks cards with BM25 over title, triggers, summary and tags. No model is involved,
so the same query always gives the same answer. Exit codes: 0 found, 1 no match, 2 usage.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

from _lib import Card, load_cards, skill_root, use_utf8_stdout

K1 = 1.5
B = 0.75
FIELD_WEIGHTS = (("title", 3), ("triggers", 3), ("summary", 2), ("tags", 1))
STOPWORDS = frozenset(
    "a an and are as at be but by can do does for from get how i in into is it its me my "
    "of on or our should so that the their them then there these this to use using want "
    "we what when where which who why will with without you your".split()
)


def tokenize(text: str) -> List[str]:
    tokens = []
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in STOPWORDS:
            continue
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        tokens.append(word)
    return tokens


def document(card: Card) -> List[str]:
    fields = {
        "title": card.title,
        "triggers": " ".join(card.triggers),
        "summary": card.summary,
        "tags": " ".join(card.tags),
    }
    tokens: List[str] = []
    for name, weight in FIELD_WEIGHTS:
        tokens.extend(tokenize(fields[name]) * weight)
    return tokens


def rank(query: str, cards: List[Card], top: int = 3) -> List[Tuple[Card, float]]:
    """BM25 scores for `query` over `cards`; positive scores only, ties broken by card id."""
    terms = set(tokenize(query))
    if not terms or not cards:
        return []
    docs = [Counter(document(card)) for card in cards]
    lengths = [sum(doc.values()) for doc in docs]
    average = sum(lengths) / len(lengths) or 1.0
    frequency: Dict[str, int] = {t: sum(1 for doc in docs if t in doc) for t in terms}
    results = []
    for card, doc, length in zip(cards, docs, lengths):
        score = 0.0
        for term in terms:
            tf = doc.get(term, 0)
            if not tf:
                continue
            idf = math.log(1 + (len(docs) - frequency[term] + 0.5) / (frequency[term] + 0.5))
            score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / average))
        if score > 0:
            results.append((card, round(score, 2)))
    results.sort(key=lambda pair: (-pair[1], pair[0].id))
    return results[:top]


def display_path(card: Card, directory: Path) -> str:
    return f"{directory.name}/{card.path.name}"


def main(argv: List[str]) -> int:
    use_utf8_stdout()
    parser = argparse.ArgumentParser(description="Find scenario cards matching a situation.")
    parser.add_argument("query", nargs="+", help="the situation, in your own words")
    parser.add_argument("--top", type=int, default=3)
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--dir", type=Path, default=skill_root() / "scenarios")
    args = parser.parse_args(argv)

    query = " ".join(args.query).strip()
    if not query:
        parser.print_usage(sys.stderr)
        print("find_scenario.py: error: the query is empty", file=sys.stderr)
        return 2
    if args.top < 1:
        print("find_scenario.py: error: --top must be 1 or more", file=sys.stderr)
        return 2
    if not args.dir.is_dir():
        print(f"find_scenario.py: no such folder: {args.dir}", file=sys.stderr)
        return 2
    try:
        cards = load_cards(args.dir)
    except (OSError, ValueError) as exc:
        print(f"find_scenario.py: cannot read cards in {args.dir}: {exc}", file=sys.stderr)
        return 2

    results = rank(query, cards, args.top)
    if not results:
        print(f"No card matched. Read {args.dir.name}/INDEX.md and pick the closest card by title.")
        return 1
    if args.json:
        payload = [
            {"id": c.id, "title": c.title, "score": s, "path": display_path(c, args.dir)} for c, s in results
        ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for card, score in results:
            print(f"{card.id}  {score:.2f}  {card.title}  {display_path(card, args.dir)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
