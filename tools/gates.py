#!/usr/bin/env python3
"""Maintainer release gates.

  gates.py coverage --coverage tools/data/coverage.json [--scenarios DIR]
  gates.py cards --scenarios DIR --sources sources.json
  gates.py index --scenarios DIR [--readme README.md]
  gates.py originality --skill DIR --corpus DIR...
  gates.py links --sources sources.json
  gates.py all --corpus DIR... [--online]

coverage: every certification objective maps to a planned card or has an out_of_scope reason.
cards: section order, front matter, citations against the catalog, practice tags in books.md.
index: INDEX.md and the README catalogue match the cards.
originality: no 10-word run shared with the source corpus.
links: every catalog URL resolves (network; updates last_verified in place).
Exit codes: 0 pass, 1 findings, 2 usage.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Optional


def coverage(plan_path: Path, scenarios: Optional[Path] = None) -> List[str]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    planned = {card["id"] for card in plan["cards"]}
    problems = []
    for objective in plan["objectives"]:
        cards, reason = objective.get("cards") or [], objective.get("out_of_scope")
        if not cards and not reason:
            problems.append(f"{objective['id']}: no card and no out_of_scope reason")
        for card in cards:
            if card not in planned:
                problems.append(f"{objective['id']}: names unplanned card {card}")
    if scenarios is not None:
        on_disk = {m.group(1) for p in scenarios.glob("S*.md") if (m := re.match(r"(S\d+)-", p.name))}
        problems += [f"planned card {c} has no file in {scenarios}" for c in sorted(planned - on_disk)]
        problems += [f"card file {c} is not in the plan" for c in sorted(on_disk - planned)]
    return problems


TAGS = set(
    "context prompting workflow permissions hooks skills subagents mcp commands automation harness "
    "evals quality security cost team api debugging architecture".split()
)
INLINE_REF = re.compile(r"\[((?:cc|api|eng|blog|course|claude):[^\]\s]+)\]")
PRACTICE_TAG = re.compile(r"\(B\d{2}\b")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def card_problems(path: Path, catalog: set, min_lines: int, max_lines: int) -> List[str]:
    from _lib import AUDIENCES, CARD_SECTIONS, FrontMatterError, parse_front_matter

    name = path.name
    text = path.read_text(encoding="utf-8")
    try:
        front, body = parse_front_matter(text)
    except FrontMatterError as exc:
        return [f"{name}: front matter: {exc}"]
    problems = []

    def as_list(key: str) -> List[str]:
        value = front.get(key, [])
        return [v for v in (value if isinstance(value, list) else [value]) if v]

    card_id = str(front.get("id", ""))
    if not re.fullmatch(r"S\d{2}", card_id) or not name.startswith(card_id + "-"):
        problems.append(f"{name}: id {card_id!r} must be Snn and match the file name")
    for key in ("title", "summary"):
        if not str(front.get(key, "")).strip():
            problems.append(f"{name}: front matter {key} is empty")
    if front.get("audience") not in AUDIENCES:
        problems.append(f"{name}: audience {front.get('audience')!r} not in {AUDIENCES}")
    bad_tags = [t for t in as_list("tags") if t not in TAGS]
    if bad_tags or not as_list("tags"):
        problems.append(f"{name}: tags missing or unknown: {bad_tags}")
    if not as_list("triggers"):
        problems.append(f"{name}: no triggers")
    if not DATE.match(str(front.get("verified_on", ""))):
        problems.append(f"{name}: verified_on must be YYYY-MM-DD")
    refs = as_list("official_refs")
    if not refs:
        problems.append(f"{name}: no official_refs (the core design needs official support)")
    problems += [f"{name}: official ref {r} is not in the catalog" for r in refs if r not in catalog]
    problems += [f"{name}: inline citation [{r}] is not in official_refs"
                 for r in sorted(set(INLINE_REF.findall(body))) if r not in refs]
    prose = re.sub(r"`[^`\n]*`", "", re.sub(r"```.*?```", "", body, flags=re.S))
    if re.search(r"https?://", prose):
        problems.append(f"{name}: raw URL in the card body; links come from cite.py")

    headings = [h.strip() for h in re.findall(r"^## (.+)$", body, flags=re.M)]
    required = [s for s in CARD_SECTIONS if s != "From practice"]
    missing = [s for s in required if s not in headings]
    if missing:
        problems.append(f"{name}: missing sections {missing}")
    known = [h for h in headings if h in CARD_SECTIONS]
    if known != [s for s in CARD_SECTIONS if s in known] or len(known) != len(set(known)):
        problems.append(f"{name}: sections out of order: {known}")
    unknown = [h for h in headings if h not in CARD_SECTIONS]
    if unknown:
        problems.append(f"{name}: unexpected sections {unknown}")

    practice = re.search(r"^## From practice\n(.*?)(?=^## |\Z)", body, flags=re.M | re.S)
    if practice:
        for line in practice.group(1).splitlines():
            if line.lstrip().startswith(("- ", "* ")) and not PRACTICE_TAG.search(line):
                problems.append(f"{name}: From practice line without a book id: {line.strip()[:60]}")

    lines = text.count("\n") + 1
    if not min_lines <= lines <= max_lines:
        problems.append(f"{name}: {lines} lines, expected {min_lines}-{max_lines}")
    return problems


def cards(scenarios: Path, sources: Path, min_lines: int = 80, max_lines: int = 160) -> List[str]:
    catalog = {s["id"] for s in json.loads(sources.read_text(encoding="utf-8"))["sources"]}
    problems = []
    key_file = scenarios.parent / "references" / "books.md"
    key = set(re.findall(r"^\| (B\d+) \|", key_file.read_text(encoding="utf-8"), re.M)) if key_file.exists() else None
    for path in sorted(scenarios.glob("S*.md")):
        problems += card_problems(path, catalog, min_lines, max_lines)
        if key is not None:
            tags = set(re.findall(r"\((B\d+) ch\.", path.read_text(encoding="utf-8")))
            problems += [f"{path.name}: practice tag {t} is not in {key_file.name}" for t in sorted(tags - key)]
    return problems


def index_problems(scenarios: Path, readme: Optional[Path] = None) -> List[str]:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_index import catalogue, render, splice

    problems = []
    target = scenarios / "INDEX.md"
    current = target.read_text(encoding="utf-8") if target.exists() else ""
    if current != render(scenarios):
        problems.append(f"{target} is out of date; run tools/build_index.py --scenarios {scenarios}")
    if readme is not None:
        text = readme.read_text(encoding="utf-8") if readme.exists() else ""
        try:
            stale = splice(text, catalogue(scenarios, readme)) != text
        except ValueError as err:
            return problems + [f"{readme}: {err}"]
        if stale:
            problems.append(f"{readme} catalogue is out of date; run tools/build_index.py --scenarios {scenarios} "
                            f"--readme {readme}")
    return problems


RUN = 10
# A model name ("Claude Opus 5.5") counts as one word, so fact lists of models are not prose runs.
WORD = re.compile(r"(?:claude\s+)?(?:fable|mythos|opus|sonnet|haiku)\s+\d+(?:\.\d+)?|[a-z0-9]+(?:'[a-z0-9]+)*")
SOURCE_ID = re.compile(r"\b(?:cc|api|eng|blog|course|claude):[^\s\],;)]+")
TITLE_SECTIONS = re.compile(r"^## (References|Further reading)\n.*?(?=^## |\Z)", re.M | re.S)


def _blank(match: "re.Match[str]") -> str:
    """Replace matched text with its newlines only, so line numbers survive."""
    return "\n" * match.group(0).count("\n")


def own_prose(text: str) -> str:
    """Text the skill claims as its own words: no code, quotes, comments, source ids or title lists."""
    for pattern in (r"```.*?```", r"<!--.*?-->", r"`[^`\n]*`", r'"[^"\n]*"', r"“[^”\n]*”"):
        text = re.sub(pattern, _blank, text, flags=re.S)
    return SOURCE_ID.sub(" ", TITLE_SECTIONS.sub(_blank, text))


def shingles(text: str):
    """Yield (line number, 10-word run) for every run of RUN words, across line breaks."""
    words = [(n, w) for n, line in enumerate(text.lower().splitlines(), 1) for w in WORD.findall(line)]
    for i in range(len(words) - RUN + 1):
        yield words[i][0], " ".join(w for _, w in words[i:i + RUN])


def originality(skill: Path, corpus: List[Path]) -> List[str]:
    # ponytail: index the skill's runs (small), stream the corpus (large) against it.
    runs = {}
    for path in sorted(skill.rglob("*.md")):
        for line, run in shingles(own_prose(path.read_text(encoding="utf-8"))):
            runs.setdefault(run, (path.relative_to(skill).as_posix(), line))
    hits = {}
    for root in corpus:
        for path in sorted(p for p in root.rglob("*") if p.suffix in (".md", ".txt", ".html")):
            text = re.sub(r"<!--.*?-->", " ", path.read_text(encoding="utf-8", errors="replace"), flags=re.S)
            for _, run in shingles(text):
                if run in runs:
                    hits.setdefault(runs[run], (path.name, run))
    return [f"{where}:{line}: shares a {RUN}-word run with {source}: \"{run}\""
            for (where, line), (source, run) in sorted(hits.items())]


def check_link(url: str) -> str:
    """Return '' when the URL answers 200, else a short reason."""
    import urllib.error
    import urllib.request

    request = urllib.request.Request(url, headers={"User-Agent": "agent-builder-playbook-linkcheck/1"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return "" if response.status == 200 else f"HTTP {response.status}"
    except urllib.error.HTTPError as exc:
        return f"HTTP {exc.code}"
    except (urllib.error.URLError, OSError) as exc:
        return f"unreachable ({exc})"


def links(sources: Path) -> List[str]:
    import datetime
    from concurrent.futures import ThreadPoolExecutor

    data = json.loads(sources.read_text(encoding="utf-8"))
    rows = data["sources"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        reasons = list(pool.map(lambda row: check_link(row["url"]), rows))
    today = datetime.date.today().isoformat()
    for row, reason in zip(rows, reasons):
        if not reason:
            row["last_verified"] = today
    with open(sources, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    return [f"{row['id']}: {reason}: {row['url']}" for row, reason in zip(rows, reasons) if reason]


def main(argv: List[str]) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugin" / "skills" / "agent-builder-playbook" / "scripts"))
    parser = argparse.ArgumentParser(description="Maintainer release gates.")
    sub = parser.add_subparsers(dest="gate", required=True)
    cov = sub.add_parser("coverage")
    cov.add_argument("--coverage", type=Path, required=True)
    cov.add_argument("--scenarios", type=Path)
    crd = sub.add_parser("cards")
    crd.add_argument("--scenarios", type=Path, required=True)
    crd.add_argument("--sources", type=Path, required=True, help="catalog_all.json or sources.json")
    crd.add_argument("--min-lines", type=int, default=80)
    crd.add_argument("--max-lines", type=int, default=160)
    idx = sub.add_parser("index")
    idx.add_argument("--scenarios", type=Path, required=True)
    idx.add_argument("--readme", type=Path, help="also check the catalogue block in this README")
    org = sub.add_parser("originality")
    org.add_argument("--skill", type=Path, required=True)
    org.add_argument("--corpus", type=Path, nargs="+", required=True)
    lnk = sub.add_parser("links")
    lnk.add_argument("--sources", type=Path, required=True)
    every = sub.add_parser("all", help="cards, coverage, index and originality; links with --online")
    every.add_argument("--corpus", type=Path, nargs="+", required=True)
    every.add_argument("--online", action="store_true")
    args = parser.parse_args(argv)

    if args.gate == "coverage":
        problems = coverage(args.coverage, args.scenarios)
    elif args.gate == "index":
        problems = index_problems(args.scenarios, args.readme)
    elif args.gate == "originality":
        problems = originality(args.skill, args.corpus)
    elif args.gate == "links":
        problems = links(args.sources)
    elif args.gate == "all":
        root = Path(__file__).resolve().parent.parent
        skill = root / "plugin" / "skills" / "agent-builder-playbook"
        scen, srcs = skill / "scenarios", skill / "references" / "sources.json"
        readme = root / "README.md"
        problems = (cards(scen, srcs) + coverage(root / "tools" / "data" / "coverage.json", scen)
                    + index_problems(scen, readme if readme.exists() else None) + originality(skill, args.corpus)
                    + (links(srcs) if args.online else []))
    else:
        problems = cards(args.scenarios, args.sources, args.min_lines, args.max_lines)
    for problem in problems:
        print(problem)
    print(f"{args.gate}: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
