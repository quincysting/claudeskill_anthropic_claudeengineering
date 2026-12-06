import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import FIXTURES, SCRIPTS

SCRIPT = SCRIPTS / "cite.py"
CARDS = FIXTURES / "scenarios"
SOURCES = FIXTURES / "sources.json"


def run(*args: str, cards: Path = CARDS) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args, "--dir", str(cards), "--sources", str(SOURCES)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class CiteTest(unittest.TestCase):
    def test_unknown_tag_is_a_usage_error_like_an_unknown_card(self):
        result = run("--tag", "no-such-tag")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("known tags", result.stderr)

    def test_card_refs_printed_in_order(self):
        result = run("S01")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith("- [Automate actions with hooks](https://code.claude.com/docs/en/hooks-guide)"))
        self.assertIn("Building effective agents", lines[1])
        self.assertIn("verified 2026-12-05", lines[0])

    def test_tag_mode_sorted(self):
        result = run("--tag", "hooks")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertIn("hooks-guide", result.stdout)

    def test_unknown_ref_exits_1_naming_it(self):
        card = (CARDS / "S01-sample.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "S01-bad.md").write_text(
                card.replace("official_refs: [cc:hooks-guide,", "official_refs: [cc:does-not-exist,"),
                encoding="utf-8",
            )
            result = run("S01", cards=Path(tmp))
        self.assertEqual(result.returncode, 1)
        self.assertIn("cc:does-not-exist", result.stderr)

    def test_unknown_card_exits_2(self):
        self.assertEqual(run("S99").returncode, 2)

    def test_only_catalog_urls_appear(self):
        catalog = {s["url"] for s in json.loads(SOURCES.read_text(encoding="utf-8"))["sources"]}
        printed = set(re.findall(r"\((https?://[^)]+)\)", run("S01").stdout + run("--tag", "harness").stdout))
        self.assertTrue(printed)
        self.assertTrue(printed <= catalog, printed - catalog)

    def test_json_shape(self):
        result = run("S01", "--json")
        data = json.loads(result.stdout)
        self.assertEqual([d["id"] for d in data], ["cc:hooks-guide", "eng:building-effective-agents"])
        self.assertEqual(sorted(data[0]), ["id", "kind", "last_verified", "publisher", "title", "url"])

    def test_requires_card_or_tag(self):
        self.assertEqual(run().returncode, 2)


if __name__ == "__main__":
    unittest.main()
