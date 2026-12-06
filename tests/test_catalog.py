import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import REPO

sys.path.insert(0, str(REPO / "tools"))

import catalog

TOOL = REPO / "tools" / "catalog.py"


class SourceIdTest(unittest.TestCase):
    def test_source_id_schemes(self):
        cases = {
            "https://code.claude.com/docs/en/hooks-guide.md": "cc:hooks-guide",
            "https://code.claude.com/docs/en/agent-sdk/hooks": "cc:agent-sdk/hooks",
            "https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices.md": "api:agents-and-tools/agent-skills/best-practices",
            "https://www.anthropic.com/engineering/building-effective-agents": "eng:building-effective-agents",
            "https://www.anthropic.com/research/advanced-tool-use": "eng:advanced-tool-use",
            "https://claude.com/blog/skills-explained": "blog:skills-explained",
            "https://claude.com/resources/articles/skills-explained/": "blog:skills-explained",
            "https://anthropic.skilljar.com/claude-code-in-action": "course:claude-code-in-action",
        }
        for url, expected in cases.items():
            with self.subTest(url=url):
                self.assertEqual(catalog.source_id(url), expected)

    def test_unknown_host_raises(self):
        with self.assertRaises(ValueError):
            catalog.source_id("https://example.com/page")

    def test_canonical_url_drops_md_suffix(self):
        self.assertEqual(
            catalog.canonical_url("https://code.claude.com/docs/en/hooks-guide.md"),
            "https://code.claude.com/docs/en/hooks-guide",
        )


class ParseLlmsTxtTest(unittest.TestCase):
    def test_parse_llms_txt_line(self):
        text = (
            "# Claude Code Docs\n"
            "- [Automate actions with hooks](https://code.claude.com/docs/en/hooks-guide.md): Run shell commands.\n"
            "- [Overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview.md) - Agent Skills\n"
            "not a link line\n"
        )
        rows = catalog.parse_llms_txt(text)
        self.assertEqual([r["id"] for r in rows], ["cc:hooks-guide", "api:agents-and-tools/agent-skills/overview"])
        self.assertEqual(rows[0]["title"], "Automate actions with hooks")
        self.assertEqual(rows[1]["title"], "Overview (Agent Skills)")
        self.assertEqual(rows[0]["url"], "https://code.claude.com/docs/en/hooks-guide")
        self.assertEqual(rows[0]["kind"], "docs")
        self.assertIn("hooks", rows[0]["topics"])


class BuildAndSelectTest(unittest.TestCase):
    def test_ids_unique(self):
        rows = [
            {"id": "cc:a", "url": "https://code.claude.com/docs/en/a"},
            {"id": "cc:a", "url": "https://code.claude.com/docs/en/a.md#x"},
        ]
        with self.assertRaises(ValueError):
            catalog.ensure_unique(rows)

    def _write_catalog(self, tmp: Path) -> Path:
        path = tmp / "catalog_all.json"
        path.write_text(json.dumps({"version": 1, "generated": "2026-12-05", "sources": [
            {"id": "cc:hooks-guide", "title": "Hooks", "url": "https://code.claude.com/docs/en/hooks-guide",
             "publisher": "Anthropic", "kind": "docs", "topics": ["hooks"], "last_verified": ""},
            {"id": "cc:memory", "title": "Memory", "url": "https://code.claude.com/docs/en/memory",
             "publisher": "Anthropic", "kind": "docs", "topics": ["context"], "last_verified": ""},
        ]}), encoding="utf-8")
        return path

    def _write_card(self, folder: Path, refs: str) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "S01-x.md").write_text(f"---\nid: S01\nofficial_refs: [{refs}]\n---\nbody\n", encoding="utf-8")

    def test_select_keeps_only_cited_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_card(tmp / "scenarios", "cc:hooks-guide")
            (tmp / "references").mkdir()
            out = tmp / "sources.json"
            result = subprocess.run([sys.executable, str(TOOL), "select", "--catalog", str(self._write_catalog(tmp)),
                                     "--cards", str(tmp / "scenarios"), "--references", str(tmp / "references"),
                                     "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual([s["id"] for s in data["sources"]], ["cc:hooks-guide"])
            self.assertEqual(data["version"], 1)

    def test_select_fails_on_unknown_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self._write_card(tmp / "scenarios", "cc:hooks-guide, cc:not-real")
            (tmp / "references").mkdir()
            result = subprocess.run([sys.executable, str(TOOL), "select", "--catalog", str(self._write_catalog(tmp)),
                                     "--cards", str(tmp / "scenarios"), "--references", str(tmp / "references"),
                                     "--out", str(tmp / "sources.json")], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("cc:not-real", result.stderr)
            self.assertFalse((tmp / "sources.json").exists())


if __name__ == "__main__":
    unittest.main()
