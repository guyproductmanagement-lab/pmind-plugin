"""Tests for core/scripts/artifact_gate.py.
Run: py -3 core/scripts/tests/test_artifact_gate.py   (python3 on Mac and Linux)

Each CLI case builds a made-up brain in a temp folder: a brain.config.json and a merged
checks.json next to it, with one meta-scan pattern row and the ai-voice/measured code row. HOME,
USERPROFILE and the fire log point into that folder. PM_BRAIN_TEST_TMP, when set, is the folder
the temp folders go under, and they are kept; otherwise they are removed after each test.
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, unittest, zipfile

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
GATE = ENGINE / "core" / "scripts" / "artifact_gate.py"
sys.path.insert(0, str(ENGINE / "core" / "scripts"))
import artifact_gate as G  # noqa: E402

KEEP = os.environ.get("PM_BRAIN_TEST_TMP")
R = "core/rules/writing.md § Writing"
ROWS = [
    {"id": "meta-scan", "group": "change", "tiers": {"ship": "block", "send": "block"}, "match": "pattern",
     "patterns": ["what changed"], "flags": "i", "scope": "text", "message": "meta: {match}", "rule": R,
     "source": "test"},
    {"id": "ai-voice", "group": "measured", "tiers": {"ship": "warn"}, "match": "code",
     "in": "core/scripts/artifact_gate.py", "message": "measured voice", "rule": R, "source": "test"},
]
SAME = "We ship the page today. We test the page first. We send it after the test.\n"
EVEN = ("The team built the new import page this week. The page reads every file the owner drops. "
        "Each file goes into the queue for the nightly run. The run writes one row per file read. "
        "The owner checks the rows on the next morning.\n")
HEADERS = "- **Status:** done\n- **Owner:** the team\n"


class MeasureTest(unittest.TestCase):
    def kinds(self, text, markup=None, cfg=None):
        return [h["kind"] for h in G.measure(text, markup, cfg)]

    def test_same_start_run(self):
        self.assertEqual(self.kinds(SAME), ["SAME_START"])

    def test_two_same_starts_pass(self):
        self.assertEqual(self.kinds("We ship it. We test it. Then it goes out.\n"), [])

    def test_even_lengths(self):
        self.assertEqual(self.kinds(EVEN), ["EVEN_LENGTH"])

    def test_varied_lengths_pass(self):
        text = ("It shipped. The page reads every file the owner drops into the folder on any day. "
                "Rows land. The nightly run writes one row per file it reads from the queue. Done.\n")
        self.assertEqual(self.kinds(text), [])

    def test_inline_headers_need_two(self):
        self.assertEqual(self.kinds(HEADERS), ["INLINE_HEADER", "INLINE_HEADER"])
        self.assertEqual(self.kinds("- **Status:** done\n- plain bullet\n"), [])

    def test_bullets_fences_and_headings_are_not_prose(self):
        text = "# We\n\n- We one. We two. We three.\n\n```\nWe a. We b. We c.\n```\n"
        self.assertEqual(self.kinds(text), [])

    def test_abbreviation_does_not_end_a_sentence(self):
        self.assertEqual(len(G.sentences("Ask Dr. Smith. It reads files. Then J. Doe signs.")), 3)

    def test_settings_override_thresholds(self):
        self.assertEqual(self.kinds(SAME, cfg={"sameStartRun": 4}), [])
        self.assertEqual(self.kinds(HEADERS, cfg={"inlineHeaderMin": 3}), [])

    def test_html_measured_from_markup(self):
        markup = "<html><body><p>" + SAME.strip() + "</p><ul><li><b>Status:</b> done</li>" \
                 "<li><strong>Owner</strong>: team</li></ul></body></html>"
        self.assertEqual(sorted(self.kinds(G.strip_html(markup), markup)),
                         ["INLINE_HEADER", "INLINE_HEADER", "SAME_START"])


class ExtractTest(unittest.TestCase):
    def test_html_keeps_script_data_drops_comments_and_style(self):
        page = ("<style>.x{content:'what changed'}</style><p>Hi &amp; bye</p>"
                "<script>// what changed\nvar d = {\"t\": \"row one\"};</script><!-- note -->")
        text = G.strip_html(page)
        self.assertIn("Hi & bye", text)
        self.assertIn("row one", text)
        self.assertNotIn("what changed", text)
        self.assertNotIn("note", text)

    def test_js_comments_blanked_lines_kept(self):
        js = "var a = 'x // y';\n/* one\ntwo */\nvar b = 1; // tail\n"
        out = G.strip_js_comments(js)
        self.assertEqual(out.count("\n"), js.count("\n"))
        self.assertIn("'x // y'", out)
        self.assertNotIn("tail", out)
        self.assertNotIn("two", out)

    def test_unterminated_js_is_scanned_whole(self):
        js = "var a = 'open\n// what changed"
        self.assertEqual(G.strip_js_comments(js), js)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(dir=KEEP) if KEEP else tempfile.mkdtemp())
        self.fires = self.tmp / "fires"
        (self.tmp / "brain.config.json").write_text(json.dumps(
            {"brainRoot": ".", "fires": {"dir": str(self.fires)}, "checks": {}}), encoding="utf-8")
        (self.tmp / "checks.json").write_text(json.dumps({"checks": ROWS}), encoding="utf-8")
        self.env = dict(os.environ, HOME=str(self.tmp), USERPROFILE=str(self.tmp), PYTHONIOENCODING="utf-8")
        for v in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG"):
            self.env.pop(v, None)

    def tearDown(self):
        if not KEEP:
            shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, name, text):
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return p

    def gate(self, *args, stdin=None):
        r = subprocess.run([sys.executable, "-I", str(GATE), *args, "--config", str(self.tmp / "brain.config.json")],
                           capture_output=True, text=True, encoding="utf-8", env=self.env, input=stdin)
        return r.returncode, r.stdout + r.stderr

    def fire_lines(self):
        return [json.loads(l) for f in self.fires.glob("*.jsonl") for l in f.read_text("utf-8").splitlines()]

    def test_clean_file_passes(self):
        code, out = self.gate(str(self.put("a.md", "It shipped on Monday.\n")))
        self.assertEqual(code, 0, out)
        self.assertIn("clean", out)

    def test_meta_hit_blocks_and_fires(self):
        code, out = self.gate(str(self.put("a.md", "What changed since the last version.\n")))
        self.assertEqual(code, 1, out)
        fires = self.fire_lines()
        self.assertEqual([(f["mod"], f["check"], f["answer"], f["rule"]) for f in fires],
                         [("artifact-gate", "meta-scan", "block", R)])

    def test_measured_warns_with_its_row(self):
        code, out = self.gate(str(self.put("a.md", SAME)), "--json")
        self.assertEqual(code, 0, out)
        hits = json.loads(out)["results"][0]["hits"]
        self.assertEqual([(h["id"], h["group"], h["answer"]) for h in hits], [("ai-voice", "measured", "warn")])
        self.assertTrue(hits[0]["match"].startswith("SAME_START"))

    def test_config_rule_wins_over_row_rule(self):
        cfg = json.loads((self.tmp / "brain.config.json").read_text("utf-8"))
        cfg["checks"] = {"ai-voice": {"rule": "core/rules/voice.md § Voice", "sameStartRun": 4}}
        (self.tmp / "brain.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        code, out = self.gate(str(self.put("a.md", SAME + "\n" + HEADERS)), "--json")
        hits = json.loads(out)["results"][0]["hits"]
        self.assertEqual({h["rule"] for h in hits}, {"core/rules/voice.md § Voice"})
        self.assertTrue(all(h["match"].startswith("INLINE_HEADER") for h in hits), hits)

    def test_no_measured_row_at_place_is_named(self):
        code, out = self.gate(str(self.put("a.md", SAME)), "--place", "send")
        self.assertEqual(code, 0, out)
        self.assertIn("measured check not run", out)

    def test_measure_stdin_runs_only_measured(self):
        code, out = self.gate("--measure-stdin", "--json", stdin="What changed. " + SAME)
        hits = json.loads(out)["results"][0]["hits"]
        self.assertEqual(code, 0, out)
        self.assertEqual([h["id"] for h in hits], ["ai-voice"])

    def test_unreadable_file_is_not_cleared(self):
        code, out = self.gate(str(self.tmp / "missing.md"))
        self.assertEqual(code, 2, out)
        self.assertIn("not cleared", out)

    def test_docx_text_is_scanned(self):
        p = self.tmp / "a.docx"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("word/document.xml", "<w:t>What changed</w:t><w:t>this week</w:t>")
        code, out = self.gate(str(p))
        self.assertEqual(code, 1, out)

    def test_js_data_scanned_not_measured(self):
        code, out = self.gate(str(self.put("data.js", 'var rows = ["what changed"]; // fine\n')))
        self.assertEqual(code, 1, out)
        self.assertIn("not measured", out)

    def test_usage(self):
        self.assertEqual(self.gate()[0], 2)

    def test_empty_library_is_not_cleared(self):
        (self.tmp / "checks.json").write_text(json.dumps({"checks": []}), encoding="utf-8")
        code, out = self.gate(str(self.put("a.md", "TODO: (draft v2) Hope this helps!\n")))
        self.assertEqual(code, 1, out)
        self.assertIn("check library is empty", out)

    def test_fires_default_inside_the_brain(self):
        cfg = json.loads((self.tmp / "brain.config.json").read_text("utf-8"))
        del cfg["fires"]
        (self.tmp / "brain.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        code, out = self.gate(str(self.put("a.md", "What changed since the last version.\n")))
        self.assertEqual(code, 1, out)
        self.assertEqual(len(list((self.tmp / ".pm-brain" / "mod-fires").glob("*.jsonl"))), 1)
        self.assertFalse((self.tmp / ".claude").exists())


if __name__ == "__main__":
    unittest.main()
