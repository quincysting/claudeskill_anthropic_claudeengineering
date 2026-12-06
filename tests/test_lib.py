import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import FIXTURES, SCRIPTS

import _lib


class ParseFrontMatterTest(unittest.TestCase):
    TEXT = "---\nid: S01\ntags: [hooks, context]\n---\nbody"

    def test_parse_scalars_and_lists(self):
        self.assertEqual(
            _lib.parse_front_matter(self.TEXT),
            ({"id": "S01", "tags": ["hooks", "context"]}, "body"),
        )

    def test_parse_tolerates_bom_and_crlf(self):
        text = "﻿" + self.TEXT.replace("\n", "\r\n")
        self.assertEqual(
            _lib.parse_front_matter(text),
            ({"id": "S01", "tags": ["hooks", "context"]}, "body"),
        )

    def test_missing_front_matter_raises(self):
        with self.assertRaises(_lib.FrontMatterError):
            _lib.parse_front_matter("no header")

    def test_unclosed_front_matter_raises(self):
        with self.assertRaises(_lib.FrontMatterError):
            _lib.parse_front_matter("---\nid: S01\nbody without a closing line")


class LoadCardsTest(unittest.TestCase):
    def test_load_cards_sorted_and_typed(self):
        cards = _lib.load_cards(FIXTURES / "scenarios")
        self.assertEqual([c.id for c in cards], ["S01", "S02"])
        self.assertIsInstance(cards[0].tags, tuple)
        self.assertEqual(cards[1].triggers[0], "ontology")

    def test_duplicate_id_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = (FIXTURES / "scenarios" / "S01-sample.md").read_text(encoding="utf-8")
            Path(tmp, "S01-first.md").write_text(source, encoding="utf-8")
            Path(tmp, "S09-second.md").write_text(source, encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                _lib.load_cards(Path(tmp))
            self.assertIn("S01-first.md", str(ctx.exception))
            self.assertIn("S09-second.md", str(ctx.exception))


class LoadSourcesTest(unittest.TestCase):
    def test_load_sources(self):
        sources = _lib.load_sources(FIXTURES / "sources.json")
        self.assertEqual(sorted(sources), ["cc:hooks-guide", "eng:building-effective-agents"])
        self.assertEqual(sources["cc:hooks-guide"].url, "https://code.claude.com/docs/en/hooks-guide")
        self.assertEqual(sources["cc:hooks-guide"].topics, ("hooks",))


class Utf8OutputTest(unittest.TestCase):
    def test_utf8_output_on_legacy_console(self):
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONPATH=str(SCRIPTS))
        result = subprocess.run(
            [sys.executable, "-c", "import _lib; _lib.use_utf8_stdout(); print('é — 中')"],
            env=env,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertIn("中".encode("utf-8"), result.stdout)


if __name__ == "__main__":
    unittest.main()
