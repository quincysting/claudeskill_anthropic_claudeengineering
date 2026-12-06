import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import REPO

GATES = REPO / "tools" / "gates.py"


def coverage_file(tmp: Path, objectives: list, cards: list = None) -> Path:
    cards = cards if cards is not None else [{"id": "S01", "slug": "a", "title": "A", "audience": "both"}]
    path = tmp / "coverage.json"
    path.write_text(json.dumps({"version": 1, "cards": cards, "objectives": objectives}), encoding="utf-8")
    return path


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GATES), *args], capture_output=True, text=True, encoding="utf-8")


class CoverageGateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_full_coverage_passes(self):
        path = coverage_file(self.tmp, [
            {"id": "X 1.1", "text": "t", "cards": ["S01"], "out_of_scope": None},
            {"id": "X 1.2", "text": "t", "cards": [], "out_of_scope": "business users"},
        ])
        result = run("coverage", "--coverage", str(path))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_gap_reported(self):
        path = coverage_file(self.tmp, [{"id": "X 1.1", "text": "t", "cards": [], "out_of_scope": None}])
        result = run("coverage", "--coverage", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("X 1.1", result.stdout)

    def test_out_of_scope_accepted(self):
        path = coverage_file(self.tmp, [{"id": "X 1.1", "text": "t", "cards": [], "out_of_scope": "not technical"}])
        self.assertEqual(run("coverage", "--coverage", str(path)).returncode, 0)

    def test_unknown_card_reported(self):
        path = coverage_file(self.tmp, [{"id": "X 1.1", "text": "t", "cards": ["S99"], "out_of_scope": None}])
        result = run("coverage", "--coverage", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("S99", result.stdout)

    def test_scenario_files_must_match_plan(self):
        path = coverage_file(self.tmp, [{"id": "X 1.1", "text": "t", "cards": ["S01"], "out_of_scope": None}],
                             cards=[{"id": "S01", "slug": "a", "title": "A", "audience": "both"},
                                    {"id": "S02", "slug": "b", "title": "B", "audience": "both"}])
        scenarios = self.tmp / "scenarios"
        scenarios.mkdir()
        (scenarios / "S01-a.md").write_text("---\nid: S01\n---\n", encoding="utf-8")
        (scenarios / "S07-extra.md").write_text("---\nid: S07\n---\n", encoding="utf-8")
        result = run("coverage", "--coverage", str(path), "--scenarios", str(scenarios))
        self.assertEqual(result.returncode, 1)
        self.assertIn("S02", result.stdout)
        self.assertIn("S07", result.stdout)


GOOD_CARD = """---
id: S01
title: Do a thing
audience: claude-code
tags: [hooks, context]
triggers: [do thing, thing]
summary: Does the thing.
official_refs: [cc:hooks-guide]
further_reading: [B13 ch.12]
verified_on: 2026-12-05
---
# Do a thing

## You are here when
- A symptom.

## Decide first
1. A question? Default: yes.

## Recommended design
Use a hook [cc:hooks-guide].

**When not to use this.** Never mind.

## Build it
Steps.

## Verify
Run check.py.

## Pitfalls
- **Trap**: a → b → c.

## From practice
- Keep it short (B13 ch.12).

## References
- cc:hooks-guide — hooks.

Links: run python scripts/cite.py S01

## Further reading
- A book.
"""


class CardsGateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.cards = self.tmp / "scenarios"
        self.cards.mkdir()
        self.sources = self.tmp / "catalog.json"
        self.sources.write_text(json.dumps({"version": 1, "generated": "x", "sources": [
            {"id": "cc:hooks-guide", "title": "Hooks", "url": "https://code.claude.com/docs/en/hooks-guide",
             "publisher": "Anthropic", "kind": "docs", "topics": [], "last_verified": ""}]}), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, text: str, name: str = "S01-do-thing.md") -> None:
        (self.cards / name).write_text(text, encoding="utf-8")

    def gate(self) -> subprocess.CompletedProcess:
        return run("cards", "--scenarios", str(self.cards), "--sources", str(self.sources), "--min-lines", "10")

    def test_good_card_passes(self):
        self.write(GOOD_CARD)
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cards_gate_flags_missing_section(self):
        self.write(GOOD_CARD.replace("## Pitfalls\n", "## Gotchas\n"))
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Pitfalls", result.stdout)

    def test_cards_gate_flags_sections_out_of_order(self):
        text = GOOD_CARD.replace("## Verify\nRun check.py.\n\n", "").replace("## Pitfalls\n", "## Verify\nRun check.py.\n\n## Pitfalls\n")
        text = text.replace("## Build it\nSteps.\n", "## Pitfalls\n- x\n\n## Build it\nSteps.\n", 1)
        self.write(text)
        self.assertEqual(self.gate().returncode, 1)

    def test_cards_gate_flags_untagged_practice_line(self):
        self.write(GOOD_CARD.replace("- Keep it short (B13 ch.12).", "- Keep it short."))
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("From practice", result.stdout)

    def books(self) -> None:
        (self.tmp / "references").mkdir()
        (self.tmp / "references" / "books.md").write_text("| Tag | Book |\n| :- | :- |\n| B13 | Harness |\n", encoding="utf-8")

    def test_cards_gate_accepts_practice_tag_in_book_key(self):
        self.books()
        self.write(GOOD_CARD)
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cards_gate_flags_practice_tag_missing_from_book_key(self):
        self.books()
        self.write(GOOD_CARD.replace("(B13 ch.12)", "(B99 ch.12)"))
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("B99", result.stdout)
        self.assertIn("books.md", result.stdout)

    def test_cards_gate_flags_unknown_ref(self):
        self.write(GOOD_CARD.replace("official_refs: [cc:hooks-guide]", "official_refs: [cc:hooks-guide, cc:nope]"))
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("cc:nope", result.stdout)

    def test_cards_gate_flags_inline_ref_not_declared(self):
        self.write(GOOD_CARD.replace("Use a hook [cc:hooks-guide].", "Use a hook [cc:hooks-guide] [cc:memory]."))
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("cc:memory", result.stdout)

    def test_cards_gate_flags_raw_url(self):
        self.write(GOOD_CARD.replace("Steps.", "See https://example.com for steps."))
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("URL", result.stdout)

    def test_cards_gate_allows_urls_inside_code(self):
        self.write(GOOD_CARD.replace("Steps.", "Run `curl https://example.com/x`.\n\n```json\n{\"url\": \"https://mcp.example.com\"}\n```"))
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_cards_gate_flags_bad_front_matter(self):
        self.write(GOOD_CARD.replace("audience: claude-code", "audience: everyone").replace("tags: [hooks, context]", "tags: [hooks, banana]"))
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("audience", result.stdout)
        self.assertIn("banana", result.stdout)

    def test_cards_gate_flags_length(self):
        self.write(GOOD_CARD + "\n".join(["filler"] * 200))
        result = run("cards", "--scenarios", str(self.cards), "--sources", str(self.sources))
        self.assertEqual(result.returncode, 1)
        self.assertIn("lines", result.stdout)


class IndexTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.cards = Path(self._tmp.name) / "scenarios"
        self.cards.mkdir()
        self.coverage = Path(self._tmp.name) / "coverage.json"
        self.coverage.write_text(json.dumps({"version": 1, "objectives": [], "cards": [
            {"id": "S01", "slug": "do-thing", "title": "Do a thing", "audience": "claude-code"},
            {"id": "S21", "slug": "pick", "title": "Pick a pattern", "audience": "agent-builder"}]}), encoding="utf-8")
        (self.cards / "S01-do-thing.md").write_text(GOOD_CARD, encoding="utf-8")
        (self.cards / "S21-pick.md").write_text(GOOD_CARD.replace("id: S01", "id: S21").replace(
            "title: Do a thing", "title: Pick a pattern").replace("audience: claude-code", "audience: agent-builder"),
            encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_build_index_lists_every_card_grouped(self):
        result = subprocess.run([sys.executable, str(REPO / "tools" / "build_index.py"), "--scenarios", str(self.cards)],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.cards / "INDEX.md").read_text(encoding="utf-8")
        self.assertIn("S01", text)
        self.assertIn("S21", text)
        self.assertLess(text.index("Steer Claude Code"), text.index("S01"))
        self.assertLess(text.index("Build your own agent"), text.index("S21"))

    def test_index_gate_fails_when_stale(self):
        subprocess.run([sys.executable, str(REPO / "tools" / "build_index.py"), "--scenarios", str(self.cards)],
                       capture_output=True)
        self.assertEqual(run("index", "--scenarios", str(self.cards)).returncode, 0)
        (self.cards / "S02-new.md").write_text(GOOD_CARD.replace("id: S01", "id: S02"), encoding="utf-8")
        self.assertEqual(run("index", "--scenarios", str(self.cards)).returncode, 1)

    def readme(self) -> Path:
        path = Path(self._tmp.name) / "README.md"
        path.write_text("# Title\n\nIntro.\n\n<!-- catalogue:start -->\nold\n<!-- catalogue:end -->\n\nAfter.\n",
                        encoding="utf-8")
        return path

    def build(self, *extra: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(REPO / "tools" / "build_index.py"), "--scenarios", str(self.cards),
                               *extra], capture_output=True, text=True, encoding="utf-8")

    def test_readme_catalogue_is_written_between_markers(self):
        readme = self.readme()
        self.assertEqual(self.build("--readme", str(readme)).returncode, 0)
        text = readme.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Title\n\nIntro.\n\n<!-- catalogue:start -->\n"))
        self.assertTrue(text.endswith("<!-- catalogue:end -->\n\nAfter.\n"))
        self.assertNotIn("\nold\n", text)
        self.assertIn("[Do a thing](scenarios/S01-do-thing.md)", text)
        self.assertLess(text.index("Build your own agent"), text.index("S21"))

    def test_index_gate_fails_when_readme_catalogue_is_stale(self):
        readme = self.readme()
        self.build("--readme", str(readme))
        self.assertEqual(run("index", "--scenarios", str(self.cards), "--readme", str(readme)).returncode, 0)
        (self.cards / "S02-new.md").write_text(GOOD_CARD.replace("id: S01", "id: S02"), encoding="utf-8")
        self.build()  # INDEX.md current, README not
        proc = run("index", "--scenarios", str(self.cards), "--readme", str(readme))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("README", proc.stdout)

    def test_readme_without_markers_is_an_error(self):
        readme = Path(self._tmp.name) / "README.md"
        readme.write_text("# No markers\n", encoding="utf-8")
        self.assertEqual(self.build("--readme", str(readme)).returncode, 2)


SOURCE_TEXT = ("Long ago the harbour pilots learned that every narrow channel rewards patience "
               "more than speed, and they wrote it down.")
COPIED = "every narrow channel rewards patience more than speed and they wrote it"


class OriginalityGateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.corpus = self.tmp / "corpus"
        self.corpus.mkdir()
        (self.corpus / "B99-book.md").write_text("<!-- p.4 -->\n" + SOURCE_TEXT + "\n", encoding="utf-8")
        self.skill = self.tmp / "skill"
        (self.skill / "scenarios").mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def gate(self, body: str) -> subprocess.CompletedProcess:
        (self.skill / "scenarios" / "S01-x.md").write_text("# Card\n\nIntro line.\n" + body, encoding="utf-8")
        return run("originality", "--skill", str(self.skill), "--corpus", str(self.corpus))

    def test_originality_flags_copied_run(self):
        result = self.gate("Pilots know " + COPIED.capitalize() + ", always.\n")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("S01-x.md:4", result.stdout)
        self.assertIn("B99-book.md", result.stdout)

    def test_originality_flags_run_across_lines_and_case(self):
        words = COPIED.upper().split()
        result = self.gate(" ".join(words[:5]) + "\n" + " ".join(words[5:]) + "\n")
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_originality_ignores_quotes_and_code(self):
        body = (f'The book says "{COPIED}".\n\nInline `{COPIED}` code.\n\n'
                f"```text\n{COPIED}\n```\n")
        result = self.gate(body)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_originality_ignores_title_sections(self):
        body = f"## References\n- {COPIED}\n\n## Further reading\n- {COPIED}, ch.2.\n"
        result = self.gate(body)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_originality_ignores_source_ids(self):
        slug = "every-narrow-channel-rewards-patience-more-than-speed-and-they-wrote-it"
        (self.skill / "scenarios" / "S01-x.md").write_text(
            f"---\nid: S01\nofficial_refs: [blog:{slug}]\n---\n# Card\n\nSee the post [blog:{slug}].\n",
            encoding="utf-8")
        result = run("originality", "--skill", str(self.skill), "--corpus", str(self.corpus))
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_originality_ignores_model_name_lists(self):
        (self.corpus / "docs.md").write_text(
            "Defaults are medium on Claude Fable 5.2, Opus 5.5, Sonnet 5.5, and Haiku 5.5 models.", encoding="utf-8")
        result = self.gate("It is medium on Claude Fable 5.2, Opus 5.5, Sonnet 5.5, and Haiku 5.5 for now.\n")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_originality_passes_nine_word_overlap(self):
        nine = " ".join(COPIED.split()[:9])
        result = self.gate(f"We noted how {nine} today.\n")
        self.assertEqual(result.returncode, 0, result.stdout)


class LinksGateTest(unittest.TestCase):
    def setUp(self):
        import http.server
        import threading

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200 if self.path == "/ok" else 404)
                self.end_headers()

            def log_message(self, format, *args):  # noqa: A002 - silence request logging
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self._tmp = tempfile.TemporaryDirectory()
        self.sources = Path(self._tmp.name) / "sources.json"
        self.sources.write_text(json.dumps({"version": 1, "generated": "x", "sources": [
            {"id": "cc:ok", "title": "OK", "url": base + "/ok", "last_verified": ""},
            {"id": "cc:gone", "title": "Gone", "url": base + "/missing", "last_verified": ""}]}), encoding="utf-8")

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self._tmp.cleanup()

    def test_links_records_ok_and_fails_on_missing(self):
        result = run("links", "--sources", str(self.sources))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("cc:gone", result.stdout)
        self.assertIn("404", result.stdout)
        rows = {r["id"]: r for r in json.loads(self.sources.read_text(encoding="utf-8"))["sources"]}
        self.assertRegex(rows["cc:ok"]["last_verified"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(rows["cc:gone"]["last_verified"], "")


if __name__ == "__main__":
    unittest.main()
