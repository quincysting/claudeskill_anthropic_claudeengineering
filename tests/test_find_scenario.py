import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import FIXTURES, SCRIPTS

import _lib
import find_scenario

SCRIPT = SCRIPTS / "find_scenario.py"
CARDS = FIXTURES / "scenarios"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args, "--dir", str(CARDS)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class RankTest(unittest.TestCase):
    def test_ontology_query_ranks_vocabulary_card_first(self):
        ranked = find_scenario.rank("apply an ontology to my agent", _lib.load_cards(CARDS))
        self.assertEqual(ranked[0][0].id, "S02")

    def test_ties_break_by_id(self):
        card = (CARDS / "S02-sample.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "S05-copy.md").write_text(card.replace("id: S02", "id: S05"), encoding="utf-8")
            Path(tmp, "S04-copy.md").write_text(card.replace("id: S02", "id: S04"), encoding="utf-8")
            ranked = find_scenario.rank("glossary", _lib.load_cards(Path(tmp)))
        self.assertEqual([c.id for c, _ in ranked], ["S04", "S05"])
        self.assertEqual(ranked[0][1], ranked[1][1])

    def test_only_positive_scores_returned(self):
        ranked = find_scenario.rank("ontology", _lib.load_cards(CARDS))
        self.assertEqual([c.id for c, _ in ranked], ["S02"])


class CliTest(unittest.TestCase):
    def test_no_match_exits_1_with_hint(self):
        result = run("quantum", "baking")
        self.assertEqual(result.returncode, 1)
        self.assertIn("INDEX.md", result.stdout + result.stderr)

    def test_empty_query_exits_2(self):
        result = run("  ")
        self.assertEqual(result.returncode, 2)

    def test_missing_dir_is_a_usage_error(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "hook", "--dir", str(CARDS / "no-such-dir")],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_top_below_one_is_a_usage_error(self):
        for top in ("0", "-1"):
            self.assertEqual(run("hook", "--top", top).returncode, 2, top)

    def test_non_english_query_exits_1_cleanly(self):
        result = run("如何")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)

    def test_text_output_line(self):
        result = run("hook", "block", "edits")
        self.assertEqual(result.returncode, 0)
        first = result.stdout.splitlines()[0]
        self.assertTrue(first.startswith("S01  "), first)
        self.assertIn("scenarios/S01-sample.md", first)

    def test_json_shape(self):
        result = run("ontology", "--json")
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertEqual(sorted(data[0]), ["id", "path", "score", "title"])
        self.assertEqual(data[0]["id"], "S02")
        self.assertEqual(data[0]["score"], round(data[0]["score"], 2))

    def test_deterministic(self):
        self.assertEqual(run("glossary", "hook").stdout, run("glossary", "hook").stdout)


if __name__ == "__main__":
    unittest.main()
