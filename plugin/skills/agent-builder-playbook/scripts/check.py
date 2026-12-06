#!/usr/bin/env python3
"""Lint Claude configuration: skills, memory files, settings, MCP config, subagents, glossaries.

Usage: check.py PATH... [--json] [--strict] [--code DIR] [--schema PATH]

A directory is walked for the files below; a file is checked by its name.
  SKILL.md · CLAUDE.md / CLAUDE.local.md / AGENTS.md · settings.json / settings.local.json
  .mcp.json · agents/*.md · *glossary*.md
Every finding names a rule, a fix, and the official page that defines the expectation.
Exit codes: 0 no errors (warnings allowed unless --strict), 1 findings, 2 usage.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

from _lib import FrontMatterError, parse_front_matter, skill_root, use_utf8_stdout

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
MEMORY_NAMES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md"}
SETTINGS_NAMES = {"settings.json", "settings.local.json"}
CODE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".go", ".rb", ".cs", ".kt", ".rs", ".php", ".sql"}
RESERVED = ("claude", "anthropic")
WHEN_TO_USE = re.compile(r"\b(use (it |this )?(when|whenever|for|if|to)|when the user|whenever|trigger)", re.I)
XML_TAG = re.compile(r"<[A-Za-z/][^>]*>")
SECRET = re.compile(r"(sk-ant-[A-Za-z0-9_-]{6,}|AKIA[0-9A-Z]{12,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
SECRET_NAME = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|AUTH|CREDENTIAL)", re.I)
ENV_REF = re.compile(r"^\$\{[^}]+\}$|^\$[A-Za-z_][A-Za-z0-9_]*$")
# Tool or Tool(specifier); MCP tool names may glob after a literal mcp__<server>__ prefix (cc:permissions).
PERMISSION_RULE = re.compile(r"^(?:mcp__[A-Za-z0-9_-]+__[A-Za-z0-9_.*-]*|[A-Za-z_][A-Za-z0-9_.-]*)(\(.*\))?$")
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
IMPORT = re.compile(r"(?:^|\s)@((?:~/|\.{1,2}/|[A-Za-z0-9_-]+/)[^\s`]*|[A-Za-z0-9_.-]+\.[A-Za-z0-9]+)")

DEFAULT_SOURCES = {
    "skill": "api:agents-and-tools/agent-skills/best-practices",
    "memory": "cc:memory",
    "settings": "cc:settings",
    "hooks": "cc:hooks",
    "permissions": "cc:permissions",
    "mcp": "cc:mcp",
    "subagent": "cc:sub-agents",
    "glossary": "",
}


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str
    path: str
    line: int
    message: str
    fix: str
    source_id: str


class Checker:
    def __init__(self, schema: dict, code_dir: Optional[Path]) -> None:
        self.schema = schema
        self.code_dir = code_dir
        self.findings: List[Finding] = []

    def add(self, rule: str, severity: str, path: Path, line: int, message: str, fix: str, area: str) -> None:
        source = self.schema.get("docs", {}).get(area) or DEFAULT_SOURCES.get(area, "")
        self.findings.append(Finding(rule, severity, str(path), line, message, fix, source))

    # ---------------------------------------------------------------- reading
    def read(self, path: Path) -> Optional[str]:
        try:
            return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
        except UnicodeDecodeError:
            self.add("CHK002", "error", path, 1, "file is not valid UTF-8", "re-save the file as UTF-8", "")
        except OSError as exc:
            self.add("CHK003", "error", path, 1, f"cannot read file: {exc.strerror or exc}", "check the path", "")
        return None

    def load_json(self, path: Path, rule: str, area: str) -> Optional[object]:
        text = self.read(path)
        if text is None:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            self.add(rule, "error", path, exc.lineno, f"invalid JSON: {exc.msg}", "fix the JSON syntax", area)
        except (RecursionError, ValueError):
            self.add(rule, "error", path, 1, "invalid JSON: nesting too deep or malformed", "fix the JSON", area)
        return None

    # ------------------------------------------------------------------ skill
    def check_skill(self, path: Path) -> None:
        text = self.read(path)
        if text is None:
            return
        try:
            front, body = parse_front_matter(text)
        except FrontMatterError as exc:
            self.add("SKILL001", "error", path, 1, f"SKILL.md needs front matter with name and description ({exc})",
                     "start the file with --- name: ... description: ... ---", "skill")
            return
        # Portable limits (claude.ai and API uploads) are stricter than Claude Code's listing limit,
        # and a public skill must load everywhere, so they win when the schema records both.
        portable = self.schema.get("skill_portable_limits") or {}
        listing = self.schema.get("skill_limits") or {}
        name_max = int(portable.get("name_max") or listing.get("name_max") or 64)
        desc_max = int(portable.get("description_max") or listing.get("description_max") or 1024)
        name = str(front.get("name", ""))
        description = front.get("description", "")
        description = " ".join(description) if isinstance(description, list) else str(description)

        if not re.fullmatch(rf"[a-z0-9-]{{1,{name_max}}}", name):
            self.add("SKILL001", "error", path, 2, f"name {name!r} must be 1-{name_max} lowercase letters, digits or hyphens",
                     "rename, for example processing-invoices", "skill")
        if any(word in name.lower() for word in RESERVED):
            self.add("SKILL002", "error", path, 2, f"name {name!r} contains a reserved word (claude, anthropic)",
                     "choose a name without claude or anthropic", "skill")
        if not description.strip() or len(description) > desc_max:
            self.add("SKILL003", "error", path, 3, f"description must be 1-{desc_max} characters (has {len(description)})",
                     "say what the skill does and when to use it, briefly", "skill")
        if description.strip() and not WHEN_TO_USE.search(description):
            self.add("SKILL004", "warning", path, 3, "description does not say when to use the skill",
                     "add a clause such as 'Use when the user ...'", "skill")
        if any(XML_TAG.search(value) for value in (name, description)):
            self.add("SKILL008", "error", path, 2, "name or description contains an XML tag",
                     "remove angle-bracket tags from name and description", "skill")
        if re.match(r"\s*(I|I'm|I am|You|You're|You can)\b", description):
            self.add("SKILL007", "warning", path, 3, "description is written in first or second person",
                     "write it in third person, for example 'Extracts ...'", "skill")
        body_lines = body.count("\n") + 1
        if body_lines >= 500:
            self.add("SKILL005", "warning", path, 1, f"body has {body_lines} lines; keep it under 500",
                     "move detail into files linked from SKILL.md", "skill")
        self.check_links(path, text, body)

    def check_links(self, path: Path, text: str, body: str) -> None:
        offset = text.count("\n") - body.count("\n")
        for number, line in enumerate(body.split("\n"), start=offset + 1):
            for target in MD_LINK.findall(line):
                # Checked before the scheme test, so C:/x is not read as a URL. A rooted or UNC
                # target is never passed to the filesystem: on Windows that stat would open SMB.
                if ROOTED.match(target):
                    self.add("SKILL006", "error", path, number, f"link {target!r} must be a path relative to SKILL.md",
                             "link files inside the skill folder with a relative path", "skill")
                    continue
                if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
                    continue
                relative = target.split("#", 1)[0]
                if relative and not (path.parent / relative).exists():
                    self.add("SKILL006", "error", path, number, f"linked file {relative!r} does not exist",
                             "create the file or fix the link", "skill")

    # ----------------------------------------------------------------- memory
    def check_memory(self, path: Path) -> None:
        text = self.read(path)
        if text is None:
            return
        lines = text.split("\n")
        limit = self.schema.get("memory_line_guidance")
        if isinstance(limit, int) and len(lines) > limit:
            self.add("MEM001", "warning", path, 1, f"{len(lines)} lines; guidance is at most {limit}",
                     "move detail into imported files, skills or path-scoped rules", "memory")
        in_code = False
        for number, line in enumerate(lines, start=1):
            if line.lstrip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            for target in IMPORT.findall(re.sub(r"`[^`]*`", "", line)):
                target = target.rstrip(".,;:)")
                resolved = Path(target).expanduser() if target.startswith("~") else path.parent / target
                if not resolved.exists():
                    self.add("MEM002", "warning", path, number, f"import @{target} does not resolve",
                             "fix the path or remove the import", "memory")

    # --------------------------------------------------------------- settings
    def check_settings(self, path: Path) -> None:
        data = self.load_json(path, "SET001", "settings")
        if data is None:
            return
        if not isinstance(data, dict):
            self.add("SET001", "error", path, 1, "settings must be a JSON object", "wrap the settings in { }", "settings")
            return
        known = set(self.schema.get("settings_keys") or [])
        for key in data:
            if known and key not in known and key != "$schema":
                self.add("SET004", "warning", path, 1, f"unknown top-level key {key!r}",
                         "check the spelling against the settings reference", "settings")
        self.check_secrets(path, data, "SET005", "settings")
        self.check_hooks(path, data.get("hooks"))
        self.check_permissions(path, data.get("permissions"))

    def check_hooks(self, path: Path, hooks: object) -> None:
        if hooks is None:
            return
        if not isinstance(hooks, dict):
            self.add("SET003", "error", path, 1, "hooks must be an object keyed by event name",
                     "see the hooks reference for the nesting", "hooks")
            return
        events = set(self.schema.get("hook_events") or [])
        for event, groups in hooks.items():
            if events and event not in events:
                self.add("SET002", "warning", path, 1, f"unknown hook event {event!r}",
                         "check the event name against the hooks reference", "hooks")
            for group in groups if isinstance(groups, list) else [groups]:
                handlers = group.get("hooks") if isinstance(group, dict) else None
                if not isinstance(handlers, list):
                    self.add("SET003", "error", path, 1, f"{event}: each entry needs a 'hooks' list",
                             "nest handlers as {matcher, hooks: [{type, command}]}", "hooks")
                    continue
                for handler in handlers:
                    if not isinstance(handler, dict) or "type" not in handler:
                        self.add("SET003", "error", path, 1, f"{event}: a handler has no 'type'",
                                 "add \"type\": \"command\" (or another documented type)", "hooks")
                    elif handler["type"] == "command" and not str(handler.get("command") or "").strip():
                        self.add("SET003", "error", path, 1, f"{event}: a command handler has no 'command'",
                                 "add the command to run", "hooks")

    def check_permissions(self, path: Path, permissions: object) -> None:
        if not isinstance(permissions, dict):
            return
        for key in ("allow", "ask", "deny"):
            listed = permissions.get(key)
            if listed is None:
                continue
            if not isinstance(listed, list):
                self.add("SET006", "error", path, 1, f"permissions.{key} must be a list of rules",
                         'write it as ["Tool(specifier)", ...]', "permissions")
                continue
            for rule in listed:
                if not isinstance(rule, str) or not PERMISSION_RULE.match(rule) or rule.count("(") != rule.count(")"):
                    self.add("SET006", "error", path, 1, f"permissions.{key}: malformed rule {rule!r}",
                             "use Tool or Tool(specifier), for example Bash(npm run test:*)", "permissions")
                elif rule.startswith("mcp__") and "(" in rule:
                    self.add("SET007", "error", path, 1,
                             f"permissions.{key}: {rule!r} is skipped when Claude Code loads settings",
                             "name the tool without parentheses (mcp__server__tool); to match an MCP "
                             "parameter, pass the deny rule with --disallowedTools", "permissions")
                else:
                    tool, _, spec = rule.partition("(")
                    spec = spec[:-1]
                    if tool in PATH_BLIND_TOOLS and spec not in ("", "*"):
                        use = "Read" if tool in ("Glob", "Grep") else "Edit"
                        self.add("SET008", "warning", path, 1,
                                 f"permissions.{key}: {rule!r} never matches a path; file paths are checked "
                                 "only against Edit and Read rules", f"write {use}({spec}) instead", "permissions")

    def check_secrets(self, path: Path, data: object, rule: str, area: str) -> None:
        for key, value in walk(data):
            if isinstance(value, str) and SECRET.search(value):
                self.add(rule, "error", path, 1, f"{key or 'value'} holds what looks like a secret",
                         "reference an environment variable instead and rotate the secret", area)

    # -------------------------------------------------------------------- mcp
    def check_mcp(self, path: Path) -> None:
        data = self.load_json(path, "MCP001", "mcp")
        if data is None:
            return
        servers = data.get("mcpServers", {}) if isinstance(data, dict) else {}
        for name, server in (servers.items() if isinstance(servers, dict) else []):
            if not isinstance(server, dict):
                continue
            for block in ("env", "headers"):
                values = server.get(block) or {}
                for key, value in (values.items() if isinstance(values, dict) else []):
                    literal = isinstance(value, str) and value and not ENV_REF.match(value.strip())
                    if literal and (SECRET.search(value) or SECRET_NAME.search(str(key))):
                        self.add("MCP002", "error", path, 1, f"{name}.{block}.{key} is a literal secret",
                                 f"use \"${{{key}}}\" and set the variable outside the file", "mcp")

    # --------------------------------------------------------------- subagent
    def check_subagent(self, path: Path) -> None:
        text = self.read(path)
        if text is None:
            return
        required = self.schema.get("subagent_frontmatter_required") or ["name", "description"]
        try:
            front, _ = parse_front_matter(text)
        except FrontMatterError:
            front = {}
        missing = [key for key in required if not str(front.get(key, "")).strip()]
        if missing:
            self.add("AGT001", "error", path, 1, f"subagent is missing {', '.join(missing)}",
                     "add the missing front matter fields", "subagent")

    # --------------------------------------------------------------- glossary
    def check_glossary(self, path: Path) -> None:
        text = self.read(path)
        if text is None:
            return
        rows = glossary_rows(text)
        seen: Dict[str, int] = {}
        for number, term, _banned in rows:
            key = term.lower()
            if key in seen:
                self.add("GLO001", "error", path, number, f"term {term!r} is defined twice (also line {seen[key]})",
                         "keep one meaning per term; split contexts into separate glossaries", "glossary")
            seen.setdefault(key, number)
        if self.code_dir:
            self.check_banned(path, rows)

    def check_banned(self, glossary: Path, rows: list) -> None:
        if self.code_dir is None:
            return
        banned = {word.lower(): term for _, term, words in rows for word in words}
        if not banned:
            return
        pattern = re.compile(r"\b(" + "|".join(re.escape(w) for w in sorted(banned)) + r")\b", re.I)
        for file in iter_files(self.code_dir):
            if file.suffix.lower() not in CODE_SUFFIXES:
                continue
            try:
                lines = file.read_text(encoding="utf-8", errors="replace").split("\n")
            except OSError:
                continue
            for number, line in enumerate(lines, start=1):
                match = pattern.search(identifier_words(line))
                if match:
                    word = match.group(1).lower()
                    self.add("GLO002", "warning", file, number,
                             f"banned synonym {word!r} for glossary term {banned[word]!r}",
                             f"rename to the glossary term (see {glossary.name})", "glossary")


ROOTED = re.compile(r"^([A-Za-z]:|[/\\])")
# cc:permissions: these tools accept a path rule but never match against it.
PATH_BLIND_TOOLS = {"Write", "NotebookEdit", "MultiEdit", "Glob", "Grep"}


CAMEL_BREAK = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def identifier_words(line: str) -> str:
    """customerId and get_customer read as 'customer Id' and 'get customer', so \\b sees the word."""
    return CAMEL_BREAK.sub(" ", line).replace("_", " ")


def walk(data: object) -> Iterable[tuple]:
    """(key, leaf) pairs in document order, without recursion, so deep nesting cannot crash it."""
    stack = [("", data)]
    while stack:
        key, value = stack.pop()
        if isinstance(value, dict):
            stack.extend((str(k), v) for k, v in reversed(list(value.items())))
        elif isinstance(value, list):
            stack.extend((key, v) for v in reversed(value))
        else:
            yield key, value


def glossary_rows(text: str) -> list:
    """(line number, term, [banned synonyms]) for rows of the first table with a Term column."""
    rows, header = [], None
    for number, line in enumerate(text.split("\n"), start=1):
        if not line.strip().startswith("|"):
            if header is not None and rows:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            if cells and cells[0].lower() == "term":
                header = [c.lower() for c in cells]
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        term = cells[0].strip("`* ")
        banned_col = next((i for i, h in enumerate(header) if "banned" in h), None)
        banned = []
        if banned_col is not None and banned_col < len(cells):
            banned = [w.strip("`* ") for w in cells[banned_col].split(",") if w.strip("`* ")]
        if term:
            rows.append((number, term, banned))
    return rows


def iter_files(root: Path) -> Iterable[Path]:
    if root.is_file():
        yield root
        return
    # os.walk lets skipped folders be pruned before they are read; the real-path set stops a
    # junction or link back up the tree from repeating the same files.
    seen = set()
    for folder, dirs, files in os.walk(root):
        real = os.path.realpath(folder)
        if real in seen:
            dirs[:] = []
            continue
        seen.add(real)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            path = Path(folder, name)
            if path.is_file():
                yield path


def route(path: Path) -> Optional[Callable[[Checker, Path], None]]:
    name = path.name
    if name == "SKILL.md":
        return Checker.check_skill
    if name in MEMORY_NAMES:
        return Checker.check_memory
    if name in SETTINGS_NAMES or (name.startswith("settings.") and name.endswith(".snippet.json")):
        return Checker.check_settings
    if name == ".mcp.json":
        return Checker.check_mcp
    if path.suffix == ".md" and path.parent.name == "agents":
        return Checker.check_subagent
    if path.suffix == ".md" and "glossary" in name.lower():
        return Checker.check_glossary
    return None


def main(argv: List[str]) -> int:
    use_utf8_stdout()
    parser = argparse.ArgumentParser(description="Lint Claude configuration files.")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--strict", action="store_true", help="warnings also fail")
    parser.add_argument("--code", type=Path, help="source folder to scan for banned glossary synonyms")
    parser.add_argument("--schema", type=Path, default=skill_root() / "scripts" / "data" / "claude_code_schema.json")
    args = parser.parse_args(argv)

    missing = [str(p) for p in [*args.paths, *([args.code] if args.code else [])] if not p.exists()]
    if missing:
        print(f"check.py: no such path: {', '.join(missing)}", file=sys.stderr)
        return 2
    try:
        schema = json.loads(args.schema.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(f"check.py: cannot read schema {args.schema}: {exc}", file=sys.stderr)
        return 2

    checker = Checker(schema, args.code)
    for root in args.paths:
        targets = [root] if root.is_file() else list(iter_files(root))
        for path in targets:
            handler = route(path)
            if handler is not None:
                handler(checker, path)
            elif root.is_file():
                checker.add("CHK001", "warning", path, 1, "not a file check.py knows", "pass a supported file", "")

    findings = sorted(checker.findings, key=lambda f: (f.path, f.line, f.rule))
    errors = sum(1 for f in findings if f.severity == "error")
    warnings = len(findings) - errors
    if args.json:
        print(json.dumps({"findings": [asdict(f) for f in findings], "errors": errors, "warnings": warnings},
                         ensure_ascii=False, indent=2))
    else:
        for f in findings:
            source = f" [{f.source_id}]" if f.source_id else ""
            print(f"{f.path}:{f.line}: {f.severity} {f.rule} {f.message} (fix: {f.fix}){source}")
        print(f"{errors} error(s), {warnings} warning(s)")
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
