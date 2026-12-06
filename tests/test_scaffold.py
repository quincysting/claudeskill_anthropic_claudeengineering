import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import FIXTURES, SCRIPTS

SCAFFOLD = SCRIPTS / "scaffold.py"
CHECK = SCRIPTS / "check.py"
SCHEMA = FIXTURES / "check" / "schema.json"
KINDS = ["claude-md", "design-doc", "eval-case", "glossary", "hook-block-paths", "hook-format-on-edit",
         "mcp-config", "permissions", "skill", "subagent"]


def scaffold(*args: str, cwd: Path = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCAFFOLD), *args], capture_output=True, text=True,
                          encoding="utf-8", cwd=cwd)


class ScaffoldTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name) / "project"

    def tearDown(self):
        self._tmp.cleanup()

    def test_list_kinds(self):
        result = scaffold("--list")
        self.assertEqual(result.returncode, 0, result.stderr)
        listed = [line.split()[0] for line in result.stdout.splitlines() if line.strip()]
        self.assertEqual(listed, KINDS)

    def test_renders_variables(self):
        result = scaffold("skill", "--out", str(self.out), "--set", "name=processing-invoices",
                          "--set", "what=Extracts line items from invoices",
                          "--set", "when=the user mentions invoices or receipts")
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.out / "processing-invoices" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: processing-invoices", text)
        self.assertIn('"Extracts line items from invoices. Use when the user mentions invoices or receipts."', text)
        self.assertNotIn("{{", text)

    def test_at_sign_rejected_where_claude_md_would_read_an_import(self):
        for kind, value in (("claude-md", "project=@acme/web"), ("glossary", "domain=@billing")):
            result = scaffold(kind, "--out", str(self.out), "--set", value)
            self.assertEqual(result.returncode, 2, kind + result.stderr)

    def test_subagent_tools_must_be_tool_names(self):
        for bad in ("*", "- Read", "", "Read, Bash(rm -rf # x)"):
            result = scaffold("subagent", "--out", str(self.out), "--set", f"tools={bad}")
            self.assertEqual(result.returncode, 2, repr(bad) + result.stderr)
        good = "Read, Grep, Bash(git diff *), mcp__github__get_issue, Agent(worker, researcher)"
        result = scaffold("subagent", "--out", str(self.out), "--set", f"tools={good}")
        self.assertEqual(result.returncode, 0, result.stderr)
        agent = (self.out / ".claude" / "agents" / "reviewer.md").read_text(encoding="utf-8")
        self.assertIn(f"tools: {good}\n", agent)

    def test_permissions_next_steps_match_the_docs(self):
        # cc:permissions: Read/Edit deny rules also apply to file commands such as cat in analyzable Bash.
        result = scaffold("permissions", "--out", str(self.out))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("do not stop a shell command", result.stdout)
        self.assertIn("grep -r", result.stdout)

    def test_rejects_invalid_variable(self):
        for bad in ("Claude-Helper", "claude-helper", "../escape", "a b"):
            with self.subTest(name=bad):
                result = scaffold("skill", "--out", str(self.out), "--set", f"name={bad}")
                self.assertEqual(result.returncode, 2)
                self.assertFalse(self.out.exists())

    def test_rejects_unknown_kind_and_variable(self):
        self.assertEqual(scaffold("nonsense", "--out", str(self.out)).returncode, 2)
        self.assertEqual(scaffold("skill", "--out", str(self.out), "--set", "color=blue").returncode, 2)

    def test_refuses_if_any_target_exists(self):
        (self.out / ".claude" / "hooks").mkdir(parents=True)
        existing = self.out / ".claude" / "hooks" / "protect_paths.py"
        existing.write_text("keep me", encoding="utf-8")
        result = scaffold("hook-block-paths", "--out", str(self.out))
        self.assertEqual(result.returncode, 1)
        self.assertIn("protect_paths.py", result.stderr)
        self.assertEqual(existing.read_text(encoding="utf-8"), "keep me")
        self.assertFalse((self.out / ".claude" / "settings.protect-paths.snippet.json").exists())

    def test_force_overwrites(self):
        (self.out / ".claude" / "hooks").mkdir(parents=True)
        existing = self.out / ".claude" / "hooks" / "protect_paths.py"
        existing.write_text("old", encoding="utf-8")
        self.assertEqual(scaffold("hook-block-paths", "--out", str(self.out), "--force").returncode, 0)
        self.assertIn("PROTECTED", existing.read_text(encoding="utf-8"))

    def test_rendered_output_passes_check(self):
        for kind, extra in (("skill", ["--set", "name=invoice-tools"]), ("subagent", []),
                            ("hook-block-paths", []), ("hook-format-on-edit", []), ("permissions", []),
                            ("glossary", []), ("mcp-config", []), ("claude-md", [])):
            self.assertEqual(scaffold(kind, "--out", str(self.out), *extra).returncode, 0, kind)
        result = subprocess.run([sys.executable, str(CHECK), str(self.out), "--schema", str(SCHEMA), "--json"],
                                capture_output=True, text=True, encoding="utf-8")
        findings = json.loads(result.stdout)["findings"]
        errors = [f for f in findings if f["severity"] == "error"]
        self.assertEqual(errors, [], json.dumps(findings, indent=1))
        checked = {Path(f["path"]).name for f in findings}
        self.assertNotIn("Traceback", result.stderr)
        self.assertIsInstance(checked, set)

    def test_block_paths_snippet_fails_closed(self):
        # cc:hooks: unless onFailure is "block", a PreToolUse hook that cannot start lets the edit through.
        self.assertEqual(scaffold("hook-block-paths", "--out", str(self.out)).returncode, 0)
        snippet = json.loads((self.out / ".claude" / "settings.protect-paths.snippet.json").read_text(encoding="utf-8"))
        self.assertEqual(snippet["hooks"]["PreToolUse"][0]["hooks"][0].get("onFailure"), "block")

    def test_block_paths_rejects_brace_globs_and_accepts_dot_slash(self):
        bad = scaffold("hook-block-paths", "--out", str(self.out), "--set", "paths=src/{gen,build}/**")
        self.assertEqual(bad.returncode, 2, bad.stderr)
        self.assertFalse(self.out.exists())
        self.assertEqual(scaffold("hook-block-paths", "--out", str(self.out), "--set", "paths=./generated/**").returncode, 0)
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Write",
                   "tool_input": {"file_path": str(self.out / "generated" / "a.py"), "content": "x"}}
        result = subprocess.run([sys.executable, str(self.out / ".claude" / "hooks" / "protect_paths.py")],
                                input=json.dumps(payload), capture_output=True, text=True,
                                env=dict(os.environ, CLAUDE_PROJECT_DIR=str(self.out)))
        self.assertEqual(result.returncode, 2, result.stderr)

    def test_out_that_is_a_file_is_a_usage_error(self):
        self.out.write_text("not a folder", encoding="utf-8")
        result = scaffold("claude-md", "--out", str(self.out))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_write_failure_is_reported_not_raised(self):
        (self.out / "CLAUDE.md").mkdir(parents=True)
        result = scaffold("claude-md", "--out", str(self.out), "--force")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    @unittest.skipUnless(os.name == "nt", "backslash paths are a Windows concern")
    def test_format_hook_keeps_windows_backslashes(self):
        import importlib.util
        self.assertEqual(scaffold("hook-format-on-edit", "--out", str(self.out),
                                  "--set", r"formatter=C:\Tools\ruff\ruff.exe format").returncode, 0)
        spec = importlib.util.spec_from_file_location("fmt_hook", self.out / ".claude" / "hooks" / "format_on_edit.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.formatter_argv("a.py")[0], r"C:\Tools\ruff\ruff.exe")

    def test_hook_script_blocks_protected_path(self):
        self.assertEqual(scaffold("hook-block-paths", "--out", str(self.out),
                                  "--set", "paths=generated/**, *.lock").returncode, 0)
        hook = self.out / ".claude" / "hooks" / "protect_paths.py"
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.out))

        def run_hook(file_path: str) -> subprocess.CompletedProcess:
            payload = {"hook_event_name": "PreToolUse", "tool_name": "Write",
                       "tool_input": {"file_path": file_path, "content": "x"}}
            return subprocess.run([sys.executable, str(hook)], input=json.dumps(payload), capture_output=True,
                                  text=True, env=env)

        blocked = run_hook(str(self.out / "generated" / "api" / "client.py"))
        self.assertEqual(blocked.returncode, 2, blocked.stderr)
        self.assertIn("generated/api/client.py", blocked.stderr)
        self.assertEqual(run_hook(str(self.out / "package.lock")).returncode, 2)
        self.assertEqual(run_hook(str(self.out / "src" / "app.py")).returncode, 0)
        windows_style = str(self.out / "generated" / "x.py").replace("/", "\\")
        self.assertEqual(run_hook(windows_style).returncode, 2)
        garbage = subprocess.run([sys.executable, str(hook)], input="not json", capture_output=True, text=True, env=env)
        self.assertEqual(garbage.returncode, 2)
        # Parser differential: ".." segments and redundant separators must not bypass the guard.
        dotted = os.path.join(str(self.out), "src", "..", "generated", "x.py")
        self.assertEqual(run_hook(dotted).returncode, 2, "path with .. segment escaped the guard")
        doubled = str(self.out) + os.sep + os.sep + "generated" + os.sep + "x.py"
        self.assertEqual(run_hook(doubled).returncode, 2, "path with doubled separator escaped the guard")
        relative = os.path.join("generated", "x.py")
        self.assertEqual(run_hook(relative).returncode, 2, "relative path escaped the guard")

    @unittest.skipUnless(os.name == "nt", "Windows .cmd shims only exist on Windows")
    def test_format_hook_runs_windows_cmd_shim_and_refuses_cmd_metacharacters(self):
        bin_dir = Path(self._tmp.name) / "bin"
        bin_dir.mkdir()
        (bin_dir / "fakefmt.cmd").write_text('@echo off\r\necho %~1> "%~dp0ran.txt"\r\n', encoding="ascii")
        self.assertEqual(scaffold("hook-format-on-edit", "--out", str(self.out), "--set", "formatter=fakefmt",
                                  "--set", "extensions=.py").returncode, 0)
        hook = self.out / ".claude" / "hooks" / "format_on_edit.py"
        env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))

        def run_hook(file_path: str) -> subprocess.CompletedProcess:
            payload = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": file_path}}
            return subprocess.run([sys.executable, str(hook)], input=json.dumps(payload), capture_output=True,
                                  text=True, env=env)

        ok = run_hook(str(self.out / "app.py"))
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertTrue((bin_dir / "ran.txt").exists(), "the .cmd formatter did not run")
        (bin_dir / "ran.txt").unlink()
        risky = run_hook(str(self.out / "a&whoami.py"))
        self.assertEqual(risky.returncode, 2)
        self.assertFalse((bin_dir / "ran.txt").exists(), "formatter ran on a path with cmd metacharacters")

    def test_settings_snippet_uses_exec_form(self):
        scaffold("hook-block-paths", "--out", str(self.out))
        snippet = json.loads((self.out / ".claude" / "settings.protect-paths.snippet.json").read_text(encoding="utf-8"))
        handler = snippet["hooks"]["PreToolUse"][0]["hooks"][0]
        self.assertEqual(handler["type"], "command")
        self.assertEqual(handler["command"], "python3")
        self.assertEqual(handler["args"], ["${CLAUDE_PROJECT_DIR}/.claude/hooks/protect_paths.py"])

    def test_json_escaping_of_free_text(self):
        result = scaffold("subagent", "--out", str(self.out), "--set", "name=reviewer",
                          "--set", 'description=Reviews diffs: checks "edge cases". Use after edits.')
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.out / ".claude" / "agents" / "reviewer.md").read_text(encoding="utf-8")
        self.assertIn('description: "Reviews diffs: checks \\"edge cases\\". Use after edits."', text)

    def test_deterministic_bytes(self):
        other = Path(self._tmp.name) / "other"
        for target in (self.out, other):
            for kind in KINDS:
                self.assertEqual(scaffold(kind, "--out", str(target)).returncode, 0, kind)
        first = {p.relative_to(self.out): p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        second = {p.relative_to(other): p.read_bytes() for p in other.rglob("*") if p.is_file()}
        self.assertEqual(first, second)
        self.assertTrue(all(b"\r\n" not in data for data in first.values()))

    def test_paths_listed_and_relative_to_out(self):
        result = scaffold("eval-case", "--out", str(self.out), "--set", "name=ontology-design")
        self.assertEqual(result.returncode, 0, result.stderr)
        for rel in ("evals/ontology-design/prompt.md", "evals/ontology-design/graders/criteria.md",
                    "evals/ontology-design/graders/skill-fired.md"):
            self.assertTrue((self.out / rel).is_file(), rel)
            self.assertIn(rel, result.stdout.replace("\\", "/"))


if __name__ == "__main__":
    unittest.main()
