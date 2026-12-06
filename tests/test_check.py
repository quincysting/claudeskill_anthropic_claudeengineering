import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import FIXTURES, SCRIPTS

SCRIPT = SCRIPTS / "check.py"
CLEAN = FIXTURES / "check" / "clean"
SCHEMA = FIXTURES / "check" / "schema.json"

SKILL_OK = (
    "---\nname: processing-invoices\ndescription: Extracts line items from invoices. "
    "Use when the user mentions invoices.\n---\n# Body\n"
)


def run(*paths: Path, extra: tuple = ()) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, paths), "--schema", str(SCHEMA), "--json", *extra],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def rules(result: subprocess.CompletedProcess) -> set:
    return {f["rule"] for f in json.loads(result.stdout)["findings"]}


class CheckTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "project"
        shutil.copytree(CLEAN, self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, relative: str, text: str, encoding: str = "utf-8") -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode(encoding))
        return path

    def skill(self, front: str, body: str = "# Body\n") -> Path:
        return self.write("my-skill/SKILL.md", f"---\n{front}\n---\n{body}")


class CleanTest(CheckTestCase):
    def test_clean_fixture_exits_0(self):
        result = run(self.root)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_json_output_shape(self):
        self.skill("name: Bad_Name\ndescription: Does things. Use when asked.")
        data = json.loads(run(self.root).stdout)
        self.assertEqual(sorted(data), ["errors", "findings", "warnings"])
        self.assertEqual(
            sorted(data["findings"][0]),
            ["fix", "line", "message", "path", "rule", "severity", "source_id"],
        )

    def test_missing_path_exits_2(self):
        self.assertEqual(run(self.root / "nope").returncode, 2)


class SkillRulesTest(CheckTestCase):
    def test_skill001_name_pattern(self):
        self.skill("name: Invoice_Helper\ndescription: Does X. Use when asked.")
        self.assertIn("SKILL001", rules(run(self.root)))

    def test_skill002_reserved_word(self):
        self.skill("name: claude-invoices\ndescription: Does X. Use when asked.")
        result = run(self.root)
        self.assertIn("SKILL002", rules(result))
        self.assertEqual(result.returncode, 1)

    def test_skill003_description_too_long(self):
        self.skill("name: invoices\ndescription: " + "word " * 300 + "Use when asked.")
        self.assertIn("SKILL003", rules(run(self.root)))

    def test_portable_limit_wins_over_listing_limit(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        schema["skill_limits"] = {"name_max": None, "description_max": 1536}
        schema["skill_portable_limits"] = {"name_max": 64, "description_max": 1024}
        custom = self.root / "schema.json"
        custom.write_text(json.dumps(schema), encoding="utf-8")
        self.skill("name: invoices\ndescription: " + "x" * 1100 + " Use when asked.")
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.root / "my-skill"), "--schema", str(custom),
                                 "--json"], capture_output=True, text=True, encoding="utf-8")
        self.assertIn("SKILL003", rules(result))

    def test_skill004_no_when_to_use(self):
        self.skill("name: invoices\ndescription: Extracts line items from invoices.")
        self.assertIn("SKILL004", rules(run(self.root)))

    def test_skill005_body_too_long(self):
        self.skill("name: invoices\ndescription: Does X. Use when asked.", "line\n" * 520)
        self.assertIn("SKILL005", rules(run(self.root)))

    def test_skill006_missing_linked_file(self):
        self.skill("name: invoices\ndescription: Does X. Use when asked.", "See [guide](missing.md).\n")
        self.assertIn("SKILL006", rules(run(self.root)))

    def test_skill006_ignores_urls_and_anchors(self):
        self.skill("name: invoices\ndescription: Does X. Use when asked.",
                   "See [docs](https://example.com/x.md) and [below](#below).\n")
        self.assertNotIn("SKILL006", rules(run(self.root)))

    def test_skill006_rooted_link_is_an_error_and_never_touched(self):
        # A UNC or rooted target must not reach the filesystem: on Windows a UNC stat opens an SMB connection.
        import contextlib, io, pathlib
        from unittest import mock
        import check
        skill = self.skill("name: invoices\ndescription: Does X. Use when asked.",
                           r"[a](//evil.invalid/share/a.md) [b](\\evil.invalid\share\b.md) [c](/etc/x.md) [d](C:/x.md)"
                           + "\n")
        touched = []
        real_exists = pathlib.Path.exists

        def spy(path_self, *args, **kwargs):
            touched.append(str(path_self))
            return real_exists(path_self, *args, **kwargs) if "evil" not in str(path_self) else False

        out = io.StringIO()
        with mock.patch.object(pathlib.Path, "exists", spy), contextlib.redirect_stdout(out):
            check.main([str(skill), "--schema", str(SCHEMA), "--json"])
        self.assertFalse([t for t in touched if "evil" in t or t.endswith("x.md")], touched)
        findings = [f for f in json.loads(out.getvalue())["findings"] if f["rule"] == "SKILL006"]
        self.assertEqual(len(findings), 4, findings)
        self.assertTrue(all("relative" in f["message"] for f in findings), findings)

    def test_skill_front_matter_with_folded_and_nested_values(self):
        self.skill("name: invoices\ndescription: >-\n  Extracts tables from invoices.\n"
                   "  Use when asked about invoices.\nmetadata:\n  version: 1.0")
        result = run(self.root)
        self.assertNotIn("SKILL001", rules(result), result.stdout)
        self.assertNotIn("SKILL003", rules(result), result.stdout)
        self.assertNotIn("SKILL004", rules(result), result.stdout)

    def test_skill007_first_person(self):
        self.skill("name: invoices\ndescription: I can process invoices. Use when asked.")
        self.assertIn("SKILL007", rules(run(self.root)))

    def test_skill008_xml_tag(self):
        self.skill("name: invoices\ndescription: Handles <invoice> data. Use when asked.")
        self.assertIn("SKILL008", rules(run(self.root)))

    def test_bom_crlf_skill_md_parses(self):
        self.write("my-skill/SKILL.md", "﻿" + SKILL_OK.replace("\n", "\r\n"))
        result = run(self.root)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_skill_without_front_matter(self):
        self.write("my-skill/SKILL.md", "# No front matter\n")
        self.assertIn("SKILL001", rules(run(self.root)))


class MemoryRulesTest(CheckTestCase):
    def test_mem001_long_memory_file_is_warning(self):
        self.write("CLAUDE.md", "- rule\n" * 260)
        result = run(self.root)
        self.assertIn("MEM001", rules(result))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(run(self.root, extra=("--strict",)).returncode, 1)

    def test_mem002_missing_import(self):
        self.write("CLAUDE.md", "# Notes\n\nSee @docs/not-there.md for terms.\n")
        self.assertIn("MEM002", rules(run(self.root)))

    def test_mem002_ignores_emails_and_code(self):
        self.write("CLAUDE.md", "Mail ops@example.com.\n\n```\n@decorator\n```\n")
        self.assertNotIn("MEM002", rules(run(self.root)))


class SettingsRulesTest(CheckTestCase):
    def test_broken_json_reports_set001_and_continues(self):
        self.write(".claude/settings.json", '{"permissions": {')
        self.skill("name: Bad_Name\ndescription: Does X. Use when asked.")
        found = rules(run(self.root))
        self.assertIn("SET001", found)
        self.assertIn("SKILL001", found)

    def test_unknown_hook_event_is_warning_not_error(self):
        self.write(".claude/settings.json", json.dumps({"hooks": {"FutureEvent": [
            {"hooks": [{"type": "command", "command": "echo hi"}]}]}}))
        result = run(self.root)
        self.assertIn("SET002", rules(result))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(run(self.root, extra=("--strict",)).returncode, 1)

    def test_set003_handler_without_command(self):
        self.write(".claude/settings.json", json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command"}]}]}}))
        self.assertIn("SET003", rules(run(self.root)))

    def test_set004_unknown_top_level_key_is_warning(self):
        self.write(".claude/settings.json", json.dumps({"brandNewKey": True}))
        result = run(self.root)
        self.assertIn("SET004", rules(result))
        self.assertEqual(result.returncode, 0)

    def test_set005_secret_literal(self):
        self.write(".claude/settings.json", json.dumps({"env": {"ANTHROPIC_API_KEY": "sk-ant-api03-abcdef"}}))
        self.assertIn("SET005", rules(run(self.root)))

    def test_settings_snippet_is_checked(self):
        self.write(".claude/settings.protect-paths.snippet.json", json.dumps({"hooks": {"PreToolUse": [
            {"hooks": [{"type": "command"}]}]}}))
        self.assertIn("SET003", rules(run(self.root)))

    def test_set006_permission_rule_syntax(self):
        self.write(".claude/settings.json", json.dumps({"permissions": {"allow": ["Bash(npm run test"]}}))
        self.assertIn("SET006", rules(run(self.root)))

    def test_set008_path_rule_on_tool_that_never_matches(self):
        # cc:permissions: Write/NotebookEdit/MultiEdit/Glob/Grep rules with a path other than * don't match.
        self.write(".claude/settings.json", json.dumps({"permissions": {
            "deny": ["Write(./secrets/**)", "Grep(docs/**)", "Edit(./src/generated/**)", "Write(*)", "Glob"]}}))
        result = run(self.root)
        found = [line for line in result.stdout.splitlines() if "SET008" in line]
        self.assertEqual(len(found), 2, result.stdout)
        self.assertIn("Edit(./secrets/**)", result.stdout)
        self.assertIn("Read(docs/**)", result.stdout)

    def test_set006_permission_list_must_be_a_list(self):
        self.write(".claude/settings.json", json.dumps({"permissions": {"allow": 5, "deny": "Bash(rm -rf /)"}}))
        result = run(self.root)
        self.assertNotIn("Traceback", result.stderr)
        found = [f for f in json.loads(result.stdout)["findings"] if f["rule"] == "SET006"]
        self.assertEqual(len(found), 2, found)

    def test_set007_mcp_rule_with_parentheses_is_skipped(self):
        # cc:permissions: Claude Code skips any mcp__ rule with parentheses when it loads a settings file.
        self.write(".claude/settings.json", json.dumps({"permissions": {
            "deny": ["mcp__github__create_issue(repo:prod)"], "allow": ["mcp__github__get_*"]}}))
        result = run(self.root)
        self.assertIn("SET007", rules(result))
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("get_*", result.stdout)


class McpRulesTest(CheckTestCase):
    def test_mcp001_invalid_json(self):
        self.write(".mcp.json", "{not json")
        self.assertIn("MCP001", rules(run(self.root)))

    def test_mcp002_literal_secret(self):
        self.write(".mcp.json", json.dumps({"mcpServers": {"billing": {
            "command": "billing-mcp", "env": {"BILLING_TOKEN": "tok_live_123456"}}}}))
        self.assertIn("MCP002", rules(run(self.root)))


class SubagentAndGlossaryTest(CheckTestCase):
    def test_agt001_missing_description(self):
        self.write(".claude/agents/reviewer.md", "---\nname: reviewer\n---\nReview.\n")
        self.assertIn("AGT001", rules(run(self.root)))

    def test_subagent_with_block_list_tools(self):
        self.write(".claude/agents/reviewer.md",
                   "---\nname: reviewer\ndescription: Reviews diffs. Use after edits.\ntools:\n  - Read\n  - Grep\n---\nReview.\n")
        self.assertNotIn("AGT001", rules(run(self.root)))

    def test_glo001_duplicate_term(self):
        self.write("docs/glossary.md", "| Term | Meaning | Code identifier | Banned synonyms |\n|---|---|---|---|\n"
                   "| Account | A | `A` | |\n| account | B | `B` | |\n")
        self.assertIn("GLO001", rules(run(self.root)))

    def test_glo002_banned_synonym_in_code(self):
        self.write("src/billing.py", "def charge(customer):\n    return customer\n")
        result = run(self.root, extra=("--code", str(self.root / "src")))
        self.assertIn("GLO002", rules(result))
        self.assertNotIn("GLO002", rules(run(self.root)))

    def test_glo002_finds_camel_and_snake_case_identifiers(self):
        self.write("src/billing.py", "customerId = 1\nx = get_customer()\nclientele = 2\n")
        result = run(self.root, extra=("--code", str(self.root / "src")))
        found = sorted(f["line"] for f in json.loads(result.stdout)["findings"] if f["rule"] == "GLO002")
        self.assertEqual(found, [1, 2])


class RobustnessTest(CheckTestCase):
    def test_missing_code_folder_is_a_usage_error(self):
        result = run(self.root, extra=("--code", str(self.root / "no-such-src")))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_null_hook_command_is_an_error(self):
        self.write(".claude/settings.json", json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Edit", "hooks": [{"type": "command", "command": None}]}]}}))
        self.assertIn("SET003", rules(run(self.root)))

    def test_walk_handles_nesting_deeper_than_the_recursion_limit(self):
        import check
        data = "leaf"
        for _ in range(5000):
            data = [data]
        self.assertEqual(list(check.walk({"env": data})), [("env", "leaf")])

    def test_folder_loop_is_walked_once(self):
        self.write("a/CLAUDE.md", "@missing.md\n")
        link = self.root / "a" / "back"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(self.root), str(link))
        else:
            os.symlink(self.root, link, target_is_directory=True)
        try:
            result = run(self.root)
        finally:
            os.rmdir(link) if os.name == "nt" else os.unlink(link)
        self.assertNotIn("Traceback", result.stderr)
        found = [f for f in json.loads(result.stdout)["findings"] if f["rule"] == "MEM002"]
        self.assertEqual(len(found), 1, found)


class EncodingTest(CheckTestCase):
    def test_non_utf8_file_reported_not_crashing(self):
        self.write("CLAUDE.md", "caf\xe9 notes\n", encoding="latin-1")
        result = run(self.root)
        self.assertIn("CHK002", rules(result))
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()


class DefaultSourcesTest(unittest.TestCase):
    """check.py points each finding at a source id; catalog.py select keeps only ids the cards
    and references cite, so a regeneration could drop one. Pin them to the shipped catalog."""

    def test_every_default_source_is_in_the_shipped_catalog(self):
        import check
        sources = json.loads((SCRIPTS.parent / "references" / "sources.json").read_text(encoding="utf-8"))
        known = {s["id"] for s in sources["sources"]}
        missing = sorted(v for v in check.DEFAULT_SOURCES.values() if v and v not in known)
        self.assertEqual(missing, [], "check.py cites ids that sources.json no longer has")
