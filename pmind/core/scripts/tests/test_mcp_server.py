"""Tests for core/scripts/mcp_server.py: runs the real server over stdio. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER = HERE.parent / "mcp_server.py"
REPO = HERE.parents[2]


class McpServerTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for d in ("knowledge/users", "knowledge/product/features", "decisions", "source/interviews", "self", "docs"):
            (self.root / d).mkdir(parents=True)
        (self.root / "decisions/2026-01-05-export.md").write_text(
            "# Decision record: export first\n\n## Backing evidence\n- Birch asked for export pricing\n", encoding="utf-8")
        (self.root / "source/interviews/2026-01-02-birch.md").write_text(
            "Birch: honestly the export takes forever and we redo it every week.\n", encoding="utf-8")
        (self.root / "self/review.md").write_text("private export notes\n", encoding="utf-8")
        (self.root / "knowledge/users/insights.md").write_text("# Insights\n\n## Patterns in play\n", encoding="utf-8")
        shutil.copy(REPO / "docs" / "mcp.md", self.root / "docs" / "mcp.md")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def session(self, *msgs):
        lines = "".join(json.dumps(m) + "\n" for m in msgs)
        r = subprocess.run([sys.executable, "-I", str(SERVER), "--brain", str(self.root)], input=lines.encode(),
                           capture_output=True, timeout=60)
        return [json.loads(x) for x in r.stdout.decode("utf-8").splitlines() if x.strip()]

    def call(self, name, **args):
        out = self.session({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                            "params": {"name": name, "arguments": args}})
        res = out[0]["result"]
        return res["content"][0]["text"], res["isError"]

    def test_handshake_and_tool_list(self):
        out = self.session(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(len(out), 2)  # the notification gets no reply
        self.assertEqual(out[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(out[0]["result"]["serverInfo"]["name"], "pm-brain")
        names = {t["name"] for t in out[1]["result"]["tools"]}
        self.assertEqual(names, {"about", "search", "read", "check_answer", "check_quotes", "fix_shipped"})

    def test_about_returns_the_doc(self):
        text, err = self.call("about")
        self.assertFalse(err)
        self.assertIn("# The brain as an MCP server", text)

    def test_search_finds_and_never_reads_self(self):
        text, _ = self.call("search", query="export")
        self.assertIn("decisions/2026-01-05-export.md:1", text)
        self.assertIn("(Backing evidence)", text)
        self.assertNotIn("self/", text)
        text, _ = self.call("search", query="nothing matches this")
        self.assertIn("Not in the sources", text)

    def test_read_a_section_and_refuse_private_paths(self):
        text, err = self.call("read", path="decisions/2026-01-05-export.md", section="Backing evidence")
        self.assertFalse(err)
        self.assertTrue(text.startswith("## Backing evidence"))
        for bad in ("self/review.md", "../outside.md", "docs/mcp.md"):
            text, err = self.call("read", path=bad)
            self.assertTrue(err, bad)

    def test_check_answer(self):
        text, _ = self.call("check_answer", answer="- Export first  [d](decisions/2026-01-05-export.md)\n- Everyone wants it\n")
        self.assertIn("Export first", text)
        self.assertIn("Dropped by the answer check", text)
        text, _ = self.call("check_answer", answer="- Everyone wants it\n")
        self.assertTrue(text.startswith("Not in the sources."))

    def test_check_quotes(self):
        text, _ = self.call("check_quotes", source="source/interviews/2026-01-02-birch.md",
                            text='He said "the export takes forever and we redo it" and "we would pay double for it today".')
        self.assertIn("1 of 2 quote(s) are not in", text)
        self.assertIn("we would pay double", text)
        _, err = self.call("check_quotes", source="decisions/2026-01-05-export.md", text='"x"')
        self.assertTrue(err)

    def test_fix_shipped_and_unknown_tool(self):
        self.assertEqual(self.call("fix_shipped")[0], "fix shipped: none")
        out = self.session({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "nope"}})
        self.assertEqual(out[0]["error"]["code"], -32602)


if __name__ == "__main__":
    unittest.main(verbosity=1)
