#!/usr/bin/env python3
"""Generate starter files from the skill's templates.

Usage:
  scaffold.py --list
  scaffold.py KIND --out DIR [--set key=value ...] [--force]

Every variable is checked against its pattern before anything is written, every target must
stay inside --out, and nothing is written if any target already exists (unless --force).
Settings are written as `.claude/settings.<kind>.snippet.json` for you to merge by hand; an
existing settings.json is never edited. Output is byte-identical for identical input.
Exit codes: 0 written, 1 refused because files exist, 2 usage or invalid value.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from _lib import skill_root, use_utf8_stdout

PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+)\s*(?:\|\s*(json|jsonlist)\s*)?\}\}")


class ScaffoldError(Exception):
    def __init__(self, message: str, code: int = 2) -> None:
        super().__init__(message)
        self.code = code


def templates_dir() -> Path:
    return skill_root() / "assets" / "templates"


def load_kind(kind: str) -> Tuple[Path, dict]:
    folder = templates_dir() / kind
    manifest = folder / "template.json"
    if not re.fullmatch(r"[a-z0-9-]+", kind) or not manifest.is_file():
        raise ScaffoldError(f"unknown kind {kind!r}; run scaffold.py --list")
    return folder, json.loads(manifest.read_text(encoding="utf-8"))


def resolve_values(spec: dict, assignments: List[str]) -> Dict[str, str]:
    values = {name: str(var.get("default", "")) for name, var in spec.get("variables", {}).items()}
    for item in assignments:
        name, sep, value = item.partition("=")
        name = name.strip()
        if not sep or name not in values:
            known = ", ".join(sorted(values)) or "none"
            raise ScaffoldError(f"unknown variable {name!r} (this kind takes: {known})")
        values[name] = value.strip()
    for name, var in spec.get("variables", {}).items():
        pattern = var.get("pattern")
        if pattern and not re.fullmatch(pattern, values[name]):
            raise ScaffoldError(f"invalid value for {name}: {values[name]!r} ({var.get('help', pattern)})")
    return values


def render(text: str, values: Dict[str, str]) -> str:
    def substitute(match: "re.Match[str]") -> str:
        name, filt = match.group(1), match.group(2)
        if name not in values:
            raise ScaffoldError(f"template uses undefined variable {name!r}")
        value = values[name]
        if filt == "json":
            return json.dumps(value, ensure_ascii=False)
        if filt == "jsonlist":
            return json.dumps([part.strip() for part in value.split(",") if part.strip()], ensure_ascii=False)
        return value

    return PLACEHOLDER.sub(substitute, text)


def plan_files(folder: Path, spec: dict, values: Dict[str, str], out: Path) -> List[Tuple[Path, str]]:
    root = out.resolve()
    planned = []
    for entry in spec["files"]:
        target = (out / render(entry["dst"], values)).resolve()
        if root != target and root not in target.parents:
            raise ScaffoldError(f"refusing to write outside --out: {target}")
        content = render((folder / entry["src"]).read_text(encoding="utf-8"), values)
        planned.append((target, content))
    return planned


def list_kinds() -> int:
    for folder in sorted(p for p in templates_dir().iterdir() if (p / "template.json").is_file()):
        spec = json.loads((folder / "template.json").read_text(encoding="utf-8"))
        print(f"{folder.name:20s} {spec.get('description', '')}")
    return 0


def main(argv: List[str]) -> int:
    use_utf8_stdout()
    parser = argparse.ArgumentParser(description="Generate starter files from templates.")
    parser.add_argument("kind", nargs="?")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--set", dest="assignments", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    parser.add_argument("--list", action="store_true", help="list the kinds")
    args = parser.parse_args(argv)

    if args.list:
        return list_kinds()
    if not args.kind or args.out is None:
        parser.print_usage(sys.stderr)
        print("scaffold.py: error: give a KIND and --out DIR (or --list)", file=sys.stderr)
        return 2
    try:
        if args.out.exists() and not args.out.is_dir():
            raise ScaffoldError(f"--out {args.out} is a file; give a folder")
        folder, spec = load_kind(args.kind)
        values = resolve_values(spec, args.assignments)
        planned = plan_files(folder, spec, values, args.out)
        existing = [str(path) for path, _ in planned if path.exists()]
        if existing and not args.force:
            raise ScaffoldError("these files already exist, nothing was written (use --force to overwrite):\n  "
                                + "\n  ".join(existing), code=1)
    except ScaffoldError as exc:
        print(f"scaffold.py: {exc}", file=sys.stderr)
        return exc.code

    base = args.out.resolve()
    for path, content in planned:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
        except OSError as exc:
            print(f"scaffold.py: cannot write {path}: {exc.strerror or exc}; files listed above were written",
                  file=sys.stderr)
            return 2
        print(f"wrote {path.relative_to(base).as_posix()}")
    if spec.get("next_steps"):
        print("\nNext steps:\n" + render(spec["next_steps"], values))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
