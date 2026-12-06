import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import REPO

TOOL = REPO / "tools" / "eval_links.py"
KNOWN = "https://code.claude.com/docs/en/hooks"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True, encoding="utf-8")


class EvalLinksTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.sources = self.tmp / "sources.json"
        self.sources.write_text(json.dumps({"sources": [{"id": "cc:hooks", "url": KNOWN}]}), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def trace(self, name: str, text: str, final: str) -> str:
        path = self.tmp / f"{name}.jsonl"
        lines = [
            {"type": "user", "message": {"role": "user", "content": "see https://example.com/prompt-link"}},
            {"type": "assistant", "message": {"content": [{"type": "thinking", "thinking": "https://example.com/thought"},
                                                          {"type": "text", "text": text}]}},
            {"type": "result", "subtype": "success", "result": final},
        ]
        path.write_text("\n".join(json.dumps(line) for line in lines), encoding="utf-8")
        return str(path)

    def result(self, arms: dict) -> Path:
        path = self.tmp / "result.json"
        cases = [{"name": "case-a", "arms": {arm: [{"tracePath": p} for p in paths] for arm, paths in arms.items()}}]
        path.write_text(json.dumps({"cases": cases}), encoding="utf-8")
        return path

    def test_flags_a_link_that_is_not_in_the_catalog(self):
        t = self.trace("t1", "Read the docs.", f"See {KNOWN} and https://code.claude.com/docs/en/made-up-page.")
        proc = run("--result", str(self.result({"with": [t]})), "--sources", str(self.sources))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("case-a with run 1: https://code.claude.com/docs/en/made-up-page", proc.stdout)
        self.assertNotIn(KNOWN + "\n", proc.stdout)

    def test_accepts_catalog_links_written_in_common_variants(self):
        final = f"({KNOWN}), {KNOWN}/, {KNOWN}#exit-codes, {KNOWN}.md and <{KNOWN}>."
        t = self.trace("t2", f"Start at {KNOWN}.", final)
        proc = run("--result", str(self.result({"with": [t]})), "--sources", str(self.sources))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("eval_links: 0 problem(s)", proc.stdout)

    def test_reads_only_what_claude_wrote(self):
        t = self.trace("t3", "No links here.", "None here either.")
        proc = run("--result", str(self.result({"with": [t]})), "--sources", str(self.sources))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_baseline_arm_is_counted_but_does_not_fail(self):
        good = self.trace("t4", "ok", KNOWN)
        bad = self.trace("t5", "ok", "https://example.org/blog-post")
        proc = run("--result", str(self.result({"with": [good], "without": [bad]})), "--sources", str(self.sources))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("baseline: 1 link(s) outside the catalog", proc.stdout)

    def test_missing_trace_is_a_problem(self):
        proc = run("--result", str(self.result({"with": [str(self.tmp / "gone.jsonl")]})), "--sources", str(self.sources))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("--keep-temp", proc.stdout)


if __name__ == "__main__":
    unittest.main()
