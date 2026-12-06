"""Check that every link Claude wrote in an eval run is in the skill's source catalog.

Run `claude plugin eval ... --keep-temp --json result.json` first: without --keep-temp the
traces are deleted and nothing can be checked. Reads only Claude's text (assistant text blocks
and the final result), never prompts, tool results or thinking. Exit 1 when a run of the skill
arm links outside the catalog or a trace is missing; links in a baseline arm are only counted.
"""
import argparse
import json
import re
import sys
from pathlib import Path

URL = re.compile(r"https?://[^\s<>()\[\]\"'`]+")


def normalize(url: str) -> str:
    url = url.rstrip(".,;:!?").split("#", 1)[0].rstrip("/")
    return url[:-3] if url.endswith(".md") else url


def claude_text(trace: Path) -> str:
    parts = []
    for line in trace.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("type") == "result":
            parts.append(event.get("result") or "")
        elif event.get("type") == "assistant":
            content = event.get("message", {}).get("content")
            if isinstance(content, list):
                parts += [b.get("text", "") for b in content if b.get("type") == "text"]
    return "\n".join(parts)


def outside(text: str, known: set) -> list:
    found = (normalize(u) for u in URL.findall(text))
    return sorted({u for u in found if u not in known})


def check(result: Path, sources: Path) -> tuple:
    known = {normalize(s["url"]) for s in json.loads(sources.read_text(encoding="utf-8"))["sources"]}
    problems, baseline = [], 0
    for case in json.loads(result.read_text(encoding="utf-8"))["cases"]:
        for arm, runs in case.get("arms", {}).items():
            for i, run in enumerate(runs, 1):
                trace = Path(run.get("tracePath") or "")
                where = f"{case['name']} {arm} run {i}"
                if not trace.is_file():
                    problems.append(f"{where}: trace not found ({trace}); rerun with --keep-temp")
                    continue
                links = outside(claude_text(trace), known)
                if arm == "with":
                    problems += [f"{where}: {u}" for u in links]
                else:
                    baseline += len(links)
    return problems, baseline


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check eval answers link only to catalog sources.")
    parser.add_argument("--result", type=Path, required=True, help="the --json file of claude plugin eval")
    parser.add_argument("--sources", type=Path, required=True, help="the skill's references/sources.json")
    args = parser.parse_args(argv)
    problems, baseline = check(args.result, args.sources)
    for line in problems:
        print(line)
    if baseline:
        print(f"baseline: {baseline} link(s) outside the catalog")
    print(f"eval_links: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
