#!/usr/bin/env python3
"""Tests for .claude/hooks/deslop_auto.py. Python 3 stdlib only.

Run: py -3 .claude/hooks/tests/test_deslop_auto.py   (python3 on Mac and Linux)
"""
import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS))
import deslop_auto as D  # noqa: E402

PROSE = " ".join(["word"] * 40)


def user(text):
    return {"type": "user", "message": {"role": "user", "content": text}}


def tool_result():
    return {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}


def call(name, **inp):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}}


class PromptTest(unittest.TestCase):
    def test_send_asks(self):
        for p in ("Write a Slack post for the #product channel announcing the launch.",
                  "Draft an email to Maya at Brightline asking if they want to be a design partner.",
                  "Write the WHY section of my PRD in task/prd.md from my notes.",
                  "update the status doc", "Write my weekly status for Sam, my manager.",
                  "prepare a deck for the QBR"):
            self.assertTrue(D.is_send_ask(p), p)

    def test_not_send_asks(self):
        for p in ("Should Alert digest be on by default for existing tenants?",
                  "fix the bug in foo.py", "write a script that counts rows", "update the config",
                  "deslop task/post.md", "humanize this", "what's open?"):
            self.assertFalse(D.is_send_ask(p), p)

    def run_hook(self, event, payload, mode="always"):
        out = []
        with mock.patch.object(D, "mode", return_value=mode), \
             mock.patch.object(sys, "stdin", **{"read.return_value": json.dumps(payload)}), \
             mock.patch("builtins.print", side_effect=lambda s: out.append(s)):
            self.assertEqual(D.main(["x", event]), 0)
        return out

    def test_prompt_lines(self):
        send = self.run_hook("prompt", {"prompt": "Draft an email to Noa"})
        self.assertIn("run /deslop", json.loads(send[0])["hookSpecificOutput"]["additionalContext"])
        reply = self.run_hook("prompt", {"prompt": "is the launch on track?"})
        self.assertIn("Reply in the owner's voice", reply[0])
        self.assertEqual(self.run_hook("prompt", {"prompt": "fix the bug in foo.py"}), [])
        self.assertEqual(self.run_hook("prompt", {"prompt": "/deslop drafts/a.md"}), [])
        self.assertEqual(self.run_hook("prompt", {"prompt": "Draft an email to Noa"}, mode="on ask"), [])
        self.assertEqual(self.run_hook("prompt", {"prompt": "<task-notification>Write the post</task-notification>"}), [])
        self.assertNotIn("run /deslop", "".join(self.run_hook("prompt", {"prompt": "Draft a message to the coordinator agent"})))

    def test_stop_hook_active_always_passes(self):
        self.assertEqual(self.run_hook("stop", {"stop_hook_active": True, "transcript_path": "nope"}), [])


class StopTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "drafts").mkdir()
        (self.root / "core").mkdir()
        self.draft = self.root / "drafts" / "post.md"
        self.draft.write_text(PROSE, encoding="utf-8")
        self.engine = self.root / "core" / "rule.md"
        self.engine.write_text(PROSE, encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def reason(self, entries):
        return D.stop_reason(entries, self.root)

    def test_outbound_write_without_pass_blocks(self):
        r = self.reason([user("hello"), call("Write", file_path=str(self.draft), content=PROSE), tool_result()])
        self.assertIn(str(self.draft), r)

    def test_pass_after_write_clears(self):
        e = [user("hello"), call("Write", file_path=str(self.draft)), tool_result(),
             call("Bash", command="py -3 core/scripts/deslop_facts.py verify a b")]
        self.assertIsNone(self.reason(e))

    def test_pass_before_write_does_not_count(self):
        e = [user("hello"), call("Bash", command="py -3 core/scripts/deslop.py --write x"),
             call("Write", file_path=str(self.draft))]
        self.assertIsNotNone(self.reason(e))

    def test_engine_code_short_and_named_are_skipped(self):
        code = self.root / "drafts" / "x.py"
        code.write_text(PROSE, encoding="utf-8")
        short = self.root / "drafts" / "short.md"
        short.write_text("two words", encoding="utf-8")
        for f in (self.engine, code, short):
            self.assertIsNone(self.reason([user("hi"), call("Write", file_path=str(f))]), f)
        self.assertIsNone(self.reason([user("deslop drafts/post.md"), call("Write", file_path=str(self.draft))]))

    def test_send_ask_in_chat_only_blocks(self):
        self.assertIn("drafted text to send", self.reason([user("Draft an email to Noa about the beta")]))
        self.assertIsNone(self.reason([user("Draft an email to Noa"), call("Skill", skill="deslop")]))

    def test_slash_command_wrapper_is_no_send_ask(self):
        wrapped = ("<command-message>notes</command-message>\n<command-name>/notes</command-name>\n"
                   "<command-args>taking notes. dont change the draft yet</command-args>")
        self.assertEqual(D.typed(wrapped), "/notes taking notes. dont change the draft yet")
        self.assertEqual(D.typed("plain words"), "plain words")
        self.assertIsNone(self.reason([user(wrapped), call("Bash", command="cat >> notes/x.md")]))
        # a file the command writes still needs the pass
        self.assertIsNotNone(self.reason([user(wrapped), call("Write", file_path=str(self.draft))]))

    def test_messages_to_agents_are_not_outbound(self):
        # Live bug 2026-12-19: a lead turn whose only drafted text was SendMessage notes to subagents was held.
        notes = [user("Send the update message to the deslop stream"),
                 call("SendMessage", to="stream-d", message=PROSE)]
        self.assertIsNone(self.reason(notes))
        brief = [user("Write a status message for Ronen"), call("Agent", prompt=PROSE)]
        self.assertIsNone(self.reason(brief))
        self.assertFalse(D.is_send_ask("send a message to the subagent with the new brief"))
        # A file that leaves the chat is still held, agents or not.
        e = [user("hello"), call("SendMessage", message="x"), call("Write", file_path=str(self.draft))]
        self.assertIsNotNone(self.reason(e))

    def test_injected_notices_are_not_prompts(self):
        note = user("<task-notification>Background command completed. Update the status message.</task-notification>")
        e = [user("thanks, what time is it?"), note]
        self.assertIsNone(self.reason(e))
        self.assertIsNone(D._prompt_text(user("<system-reminder>write the post</system-reminder>")))

    def test_only_the_last_turn_counts(self):
        e = [user("Draft an email to Noa"), call("Write", file_path=str(self.draft)), user("thanks, what time is it?")]
        self.assertIsNone(self.reason(e))

    def test_scope(self):
        self.assertTrue(D.in_scope(self.root / "drafts" / "a.md", self.root))
        self.assertTrue(D.in_scope(self.root / "task" / "a.md", self.root))
        self.assertTrue(D.in_scope(self.root / "knowledge" / "product" / "specs" / "a.md", self.root))
        self.assertFalse(D.in_scope(self.root / "knowledge" / "org" / "a.md", self.root))
        self.assertFalse(D.in_scope(self.root / "personal" / "PERSONAL.md", self.root))
        self.assertFalse(D.in_scope(Path(tempfile.gettempdir()) / ".claude" / "projects" / "m" / "MEMORY.md", self.root))
        self.assertFalse(D.in_scope(self.root / "drafts" / "a.json", self.root))
        other = Path(tempfile.mkdtemp())
        try:
            (other / "core").mkdir()
            (other / "AGENTS.md").write_text("# x", encoding="utf-8")
            self.assertFalse(D.in_scope(other / "core" / "rules" / "a.md", self.root))
            self.assertTrue(D.in_scope(other / "drafts" / "a.md", self.root))
        finally:
            shutil.rmtree(other, ignore_errors=True)


class ReplyTest(unittest.TestCase):
    """A plain question answered past 60 words is blocked once (e2e run: 85 words against the 60 asked)."""
    def say(self, text):
        return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}

    def setUp(self):
        self._mode = D.reply_mode
        D.reply_mode = lambda: "block"

    def tearDown(self):
        D.reply_mode = self._mode

    def test_long_answer_to_a_question_blocks(self):
        e = [user("Should the digest go out at 09:00 for everyone?"), self.say(" ".join(["w"] * 85))]
        self.assertIn("85 words", D.stop_reason(e) or "")

    def test_log_mode_never_holds_a_reply(self):
        D.reply_mode = lambda: "log"
        e = [user("Should the digest go out at 09:00 for everyone?"), self.say(" ".join(["w"] * 85))]
        self.assertIsNone(D.stop_reason(e))

    def test_short_answer_long_ask_and_no_question_pass(self):
        self.assertIsNone(D.stop_reason([user("Should it be on by default?"), self.say("Opt-in. " * 20)]))
        self.assertIsNone(D.stop_reason([user("Can you explain how the digest works?"), self.say("w " * 200)]))
        self.assertIsNone(D.stop_reason([user("look at the digest notes"), self.say("w " * 200)]))

    def test_only_text_after_the_last_tool_call_counts(self):
        e = [user("Is it on by default?"), self.say("w " * 100), call("Bash", command="ls"), tool_result(),
             self.say("Yes, for new tenants.")]
        self.assertIsNone(D.stop_reason(e))


class WrapperTest(unittest.TestCase):
    def test_wrapper_passes_through_and_exits_0(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash")
        r = subprocess.run([bash, str(HOOKS / "deslop_auto.sh"), "stop"], input='{"stop_hook_active": true}',
                           capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))


class ModeTest(unittest.TestCase):
    """The PERSONAL.md row beats a stale brain.config.json (2026-12-18: row always, file on ask, hook silent)."""
    def test_row_beats_stale_config(self):
        d = Path(tempfile.mkdtemp())
        (d / "personal").mkdir()
        (d / "personal" / "PERSONAL.md").write_text("- De-slop: always, every text\n", "utf-8")
        (d / "brain.config.json").write_text(json.dumps({"writing": {"deslop": "on ask"}}), "utf-8")
        with mock.patch.object(D, "ROOT", d), mock.patch.dict("os.environ", {}, clear=False):
            for k in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG"):
                __import__("os").environ.pop(k, None)
            self.assertEqual(D.mode(), "always")
            (d / "personal" / "PERSONAL.md").unlink()
            self.assertEqual(D.mode(), "on ask")


if __name__ == "__main__":
    unittest.main()
