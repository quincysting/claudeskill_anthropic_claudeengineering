#!/usr/bin/env python3
"""Maintainer tool: build the full catalog of official sources, and select the cited subset.

  catalog.py build  --docs LLMS.txt... --blogs CATALOG.json --courses COURSES.json --out catalog_all.json
  catalog.py select --catalog catalog_all.json --cards DIR --references DIR --out sources.json

Source ids: cc:<path> (code.claude.com/docs/en), api:<path> (platform.claude.com/docs/en),
eng:<slug> (anthropic.com posts), blog:<slug> (claude.com articles), course:<slug> (Anthropic Academy).
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugin" / "skills" / "agent-builder-playbook" / "scripts"))

from _lib import FrontMatterError, parse_front_matter, use_utf8_stdout  # noqa: E402

LINK_LINE = re.compile(r"^\s*-\s*\[(?P<title>[^\]]+)\]\((?P<url>https?://[^)\s]+)\)\s*(?:(?::|-)\s*(?P<desc>.*))?$")

TOPICS: Dict[str, tuple] = {
    "context": ("context", "memory", "compaction", "claude-directory", "sessions", "large-codebases"),
    "prompting": ("prompt-engineering", "prompting", "prompt-library", "system-prompt"),
    "workflow": ("best-practices", "common-workflows", "worktrees", "checkpointing", "goal"),
    "permissions": ("permission", "sandbox", "auto-mode", "managed-settings"),
    "hooks": ("hook",),
    "skills": ("skill",),
    "subagents": ("sub-agent", "subagent", "agent-teams", "multiagent", "workflows", "agents"),
    "mcp": ("mcp", "tool-use", "connector", "tools"),
    "commands": ("plugin", "commands", "settings", "output-styles", "statusline", "marketplace", "cli-reference"),
    "automation": ("headless", "agent-sdk", "github-actions", "gitlab", "routines", "scheduled", "channels"),
    "harness": ("agent-loop", "managed-agents", "long-running", "hosting"),
    "evals": ("eval", "develop-tests", "test-and-evaluate"),
    "quality": ("code-review", "review", "verification"),
    "security": ("security", "guardrail", "jailbreak", "hallucination", "secure-deployment", "data-usage"),
    "cost": ("cost", "caching", "token", "model", "effort", "batch", "latency", "pricing"),
    "team": ("admin", "analytics", "champion", "communications", "org"),
    "api": ("platform.claude.com", "structured-outputs", "citations", "files", "stop-reasons", "thinking", "search-results"),
    "debugging": ("troubleshoot", "debug", "errors"),
}


def canonical_url(url: str) -> str:
    url = url.split("#", 1)[0].rstrip("/")
    return url[:-3] if url.endswith(".md") else url


def source_id(url: str) -> str:
    """Stable citation id for an official URL; raises ValueError for hosts outside the catalog."""
    parsed = urlparse(canonical_url(url))
    host, path = parsed.netloc.lower(), parsed.path.strip("/")
    if host == "code.claude.com" and path.startswith("docs/en/"):
        return "cc:" + path[len("docs/en/"):]
    if host == "platform.claude.com" and path.startswith("docs/en/"):
        return "api:" + path[len("docs/en/"):]
    if host in ("www.anthropic.com", "anthropic.com") and path.split("/")[0] in ("engineering", "research"):
        return "eng:" + path.split("/")[-1]
    if host in ("claude.com", "www.claude.com") and path.split("/")[0] in ("blog", "resources"):
        return "blog:" + path.split("/")[-1]
    if host == "anthropic.skilljar.com" and path:
        return "course:" + path.split("/")[0]
    raise ValueError(f"not an official source URL: {url}")


def topics_for(text: str) -> List[str]:
    text = text.lower()
    return sorted(tag for tag, words in TOPICS.items() if any(word in text for word in words))


def parse_llms_txt(text: str) -> List[dict]:
    rows = []
    for line in text.splitlines():
        match = LINK_LINE.match(line)
        if not match:
            continue
        url = canonical_url(match.group("url"))
        try:
            sid = source_id(url)
        except ValueError:
            continue
        title, desc = match.group("title").strip(), (match.group("desc") or "").strip()
        if sid.startswith("api:") and desc:
            title = f"{title} ({desc})"
        rows.append({"id": sid, "title": title, "url": url, "publisher": "Anthropic", "kind": "docs",
                     "topics": topics_for(url + " " + title), "last_verified": ""})
    return rows


def ensure_unique(rows: Iterable[dict]) -> None:
    seen: Dict[str, str] = {}
    for row in rows:
        if row["id"] in seen:
            raise ValueError(f"duplicate id {row['id']}: {seen[row['id']]} and {row['url']}")
        seen[row["id"]] = row["url"]


def build(docs: List[Path], blogs: Path, courses: Path) -> List[dict]:
    rows: Dict[str, dict] = {}
    for path in docs:
        for row in parse_llms_txt(path.read_text(encoding="utf-8")):
            rows.setdefault(row["id"], row)  # an index may list a page twice; the first entry wins
    for entry in json.loads(blogs.read_text(encoding="utf-8")):
        sid = source_id(entry["url"])
        kind = "engineering" if sid.startswith("eng:") else "article"
        rows.setdefault(sid, {"id": sid, "title": entry["title"], "url": canonical_url(entry["url"]),
                              "publisher": "Anthropic", "kind": kind, "topics": sorted(entry.get("tags", [])),
                              "last_verified": ""})
    course_data = json.loads(courses.read_text(encoding="utf-8"))
    for course in course_data["courses"]:
        url = course_data["base_url"] + course["slug"]
        rows.setdefault(source_id(url), {"id": source_id(url), "title": course["title"], "url": url,
                                         "publisher": "Anthropic Academy", "kind": "course",
                                         "topics": sorted(course["topics"]), "last_verified": ""})
    ordered = [rows[k] for k in sorted(rows)]
    ensure_unique(ordered)
    return ordered


def cited_ids(folders: List[Path]) -> List[str]:
    ids = set()
    for folder in folders:
        for path in sorted(folder.glob("*.md")):
            try:
                data, _ = parse_front_matter(path.read_text(encoding="utf-8"))
            except FrontMatterError:
                continue
            refs = data.get("official_refs", [])
            ids.update(refs if isinstance(refs, list) else [refs])
    return sorted(i for i in ids if i)


def main(argv: List[str]) -> int:
    use_utf8_stdout()
    parser = argparse.ArgumentParser(description="Build the official source catalog or select its cited subset.")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--docs", type=Path, nargs="+", required=True)
    b.add_argument("--blogs", type=Path, required=True)
    b.add_argument("--courses", type=Path, required=True)
    b.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("select")
    s.add_argument("--catalog", type=Path, required=True)
    s.add_argument("--cards", type=Path, required=True)
    s.add_argument("--references", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    today = datetime.date.today().isoformat()
    if args.command == "build":
        rows = build(args.docs, args.blogs, args.courses)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({"version": 1, "generated": today, "sources": rows}, indent=1,
                                       ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{len(rows)} sources -> {args.out}")
        return 0

    catalog = {row["id"]: row for row in json.loads(args.catalog.read_text(encoding="utf-8"))["sources"]}
    wanted = cited_ids([args.cards, args.references])
    missing = [i for i in wanted if i not in catalog]
    if missing:
        print(f"catalog.py: ids cited but not in the catalog: {', '.join(missing)}", file=sys.stderr)
        return 1
    previous = {}
    if args.out.exists():
        previous = {r["id"]: r for r in json.loads(args.out.read_text(encoding="utf-8"))["sources"]}
    chosen = []
    for sid in wanted:
        row = dict(catalog[sid])
        row["last_verified"] = previous.get(sid, {}).get("last_verified") or row.get("last_verified", "")
        chosen.append(row)
    args.out.write_text(json.dumps({"version": 1, "generated": today, "sources": chosen}, indent=1,
                                   ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(chosen)} cited sources -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
