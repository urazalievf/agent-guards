"""Run each guard as Claude Code does: JSON on stdin, settings in the environment.

    python3 -m unittest discover tests

The tests never run the commands that they check, so no window opens.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAC = unittest.skipUnless(sys.platform == "darwin", "the focus guard works only on macOS")


def run(script, data, path=None, args=(), **options):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_PLUGIN_OPTION_")}
    env.update({"CLAUDE_PLUGIN_OPTION_" + k.upper(): str(v) for k, v in options.items()})
    if path:
        env["PATH"] = path + os.pathsep + env["PATH"]
    text = data if isinstance(data, str) else json.dumps(data)
    return subprocess.run(
        [sys.executable, "-B", os.path.join(ROOT, script), *args],
        input=text, env=env, capture_output=True, text=True, timeout=60,
    )


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = os.path.realpath(folder.name)

    def write(self, name, text, mode=0o644):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        os.chmod(path, mode)
        return path

    def guard(self, script, cmd, cwd=None, path=None, **options):
        data = {"tool_input": {"command": cmd}, "cwd": cwd or self.dir}
        return run("scripts/%s.py" % script, data, path, **options)

    def blocks(self, done, text=""):
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn(text, done.stderr)

    def allows(self, done):
        self.assertEqual((done.returncode, done.stderr), (0, ""))


@MAC
class FocusGuard(Case):
    def test_blocks(self):
        for cmd in (
            "open https://example.com",
            "open -a Safari",
            "cd /x && open report.html",
            "ls *.html | xargs open",
            "build/My.app/Contents/MacOS/My --test",
            "\"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome\" http://localhost",
            "osascript -e 'tell application \"Finder\" to activate'",
            "osascript <<'EOF'\ntell application \"System Events\" to keystroke \"a\"\nEOF",
            "npx playwright test --headed",
            "npx playwright test --ui",
            "PWDEBUG=1 npx playwright test",
            "node -e 'puppeteer.launch({ headless: false })'",
            "cliclick c:10,10",
            "APP=x.html; open $APP",
        ):
            with self.subTest(cmd):
                self.blocks(self.guard("focus_guard", cmd), "focus-guard:")

    def test_allows(self):
        for cmd in (
            "open -g https://example.com",
            "open -gn build/My.app --args --test",
            "\"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome\" --headless=new --dump-dom x",
            "osascript -e 'output volume of (get volume settings)'",
            "npx playwright test",
            "echo 'open the door'",
            "grep -r open src",
            "git commit -m 'open the settings; open -a Safari'",
            "cat > notes.md <<'EOF'\nopen https://example.com\nEOF",
            "FOCUS_OK=1 open https://example.com",
        ):
            with self.subTest(cmd):
                self.allows(self.guard("focus_guard", cmd))

    def test_reads_scripts_in_a_temp_folder(self):
        self.write("a.sh", "#!/bin/bash\nopen https://example.com\n")
        self.write("b.py", "from playwright.sync_api import x\np.chromium.launch(headless=False)\n")
        self.blocks(self.guard("focus_guard", "bash a.sh"), "a.sh")
        self.blocks(self.guard("focus_guard", "cd / && python3 %s/b.py" % self.dir), "b.py")

    def test_scan_apps_is_a_setting(self):
        self.write("build/My.app/Contents/MacOS/My", "xx orderFrontRegardless xx")
        self.write("build/Ok.app/Contents/MacOS/Ok", "xx")
        cmd = "open -g -n build/%s.app"
        self.allows(self.guard("focus_guard", cmd % "My"))
        self.blocks(self.guard("focus_guard", cmd % "My", focus_scan_apps="true"), "orderFrontRegardless")
        self.allows(self.guard("focus_guard", cmd % "Ok", focus_scan_apps="true"))

    def test_off(self):
        self.allows(self.guard("focus_guard", "open -a Safari", focus_guard="false"))

    def test_bad_input_never_blocks(self):
        for data in ("", "not json", "[]", "{}", '{"tool_input": null}', '{"tool_input": {"command": 5}}'):
            with self.subTest(data):
                self.allows(run("scripts/focus_guard.py", data))


class PrGuard(Case):
    ON = {"pr_behind_base": "true", "pr_file_overlap": "true"}

    def git(self, folder, *args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
            cwd=folder, check=True, capture_output=True,
        )

    def commit(self, folder, name):
        with open(os.path.join(folder, name), "a") as f:
            f.write("x\n")
        self.git(folder, "add", name)
        self.git(folder, "commit", "-m", name)

    def repo(self, base="main"):
        """A checkout on branch `work` with a change to mine.txt."""
        origin, seed, work = (os.path.join(self.dir, n) for n in ("origin.git", "seed", "my work"))
        self.git(self.dir, "init", "-q", "--bare", "-b", base, origin)
        self.git(self.dir, "init", "-q", "-b", base, seed)
        self.commit(seed, "first.txt")
        self.git(seed, "remote", "add", "origin", origin)
        self.git(seed, "push", "-q", "origin", base)
        self.git(self.dir, "clone", "-q", origin, work)
        self.git(work, "checkout", "-q", "-b", "work")
        self.commit(work, "mine.txt")
        self.fake_gh([])
        self.seed, self.base = seed, base
        return work

    def fake_gh(self, prs):
        self.write("bin/prs.json", json.dumps(prs))
        self.write("bin/gh", "#!/bin/sh\ncat '%s/bin/prs.json'\n" % self.dir, 0o755)

    def move_base(self):
        self.commit(self.seed, "second.txt")
        self.git(self.seed, "push", "-q", "origin", self.base)

    def push(self, cmd, cwd, **options):
        return self.guard("pr_guard", cmd, cwd, os.path.join(self.dir, "bin"), **options)

    def test_behind(self):
        for base in ("main", "trunk"):
            with self.subTest(base):
                self.setUp()
                work = self.repo(base)
                self.allows(self.push("git push", work, **self.ON))
                self.move_base()
                self.blocks(self.push("git push -u origin work", work, **self.ON), "behind origin/" + base)
                self.blocks(self.push("gh pr create --fill", work, **self.ON), "behind")
                self.blocks(self.push("cd \"%s\" && git push" % work, "/", **self.ON), "behind")
                self.blocks(self.push("git -C \"%s\" push" % work, "/", **self.ON), "behind")
                self.allows(self.push("git push", work))
                self.allows(self.push("git push", work, pr_file_overlap="true"))

    def test_allows_other_commands(self):
        work = self.repo()
        self.move_base()
        for cmd in ("git status", "git push origin --delete old", "git push --tags", "echo 'then git push'",
                    "git commit -m 'x\ngit push\n'"):
            with self.subTest(cmd):
                self.allows(self.push(cmd, work, **self.ON))
        self.allows(self.push("git push", self.dir, **self.ON))
        self.git(work, "checkout", "-q", "main")
        self.allows(self.push("git push", work, **self.ON))

    def test_overlap(self):
        work = self.repo()
        pr = {"url": "https://github.com/o/r/pull/7", "headRefName": "other", "files": [{"path": "mine.txt"}]}
        self.fake_gh([pr])
        self.blocks(self.push("git push", work, **self.ON), "https://github.com/o/r/pull/7 mine.txt")
        self.allows(self.push("git push", work, pr_behind_base="true"))
        self.fake_gh([dict(pr, headRefName="work"), dict(pr, files=[{"path": "else.txt"}])])
        self.allows(self.push("git push", work, **self.ON))


class PublishGuard(Case):
    ON = {"publish_no_dashes": "true", "publish_no_emojis": "true", "publish_no_ai_credit": "true"}
    DASH, EMOJI = "Fix a \u2014 b", "Ship it \U0001f680"
    CREDIT = "Fix\n\nCo-Authored-By: Claude <x@example.com>"

    def test_blocks(self):
        for text, reason in ((self.DASH, "long dash"), (self.EMOJI, "emoji"), (self.CREDIT, "AI credit")):
            body = self.write("body.md", text)
            for cmd in (
                "git commit -m \"%s\"" % text,
                "git commit -F - <<'EOF'\n%s\nEOF" % text,
                "gh pr create --title x --body \"$(cat <<'EOF'\n%s\nEOF\n)\"" % text,
                "gh pr create --title x --body-file body.md",
                "cd / && gh issue comment 1 --body-file '%s'" % body,
            ):
                with self.subTest(cmd):
                    self.blocks(self.guard("publish_guard", cmd, **self.ON), reason)

    def test_each_check_is_a_setting(self):
        texts = {"publish_no_dashes": self.DASH, "publish_no_emojis": self.EMOJI, "publish_no_ai_credit": self.CREDIT}
        for key in texts:
            for other, text in texts.items():
                done = self.guard("publish_guard", "git commit -m \"%s\"" % text, **{key: "true"})
                self.assertEqual(done.returncode, 2 if key == other else 0, (key, other))
            self.allows(self.guard("publish_guard", "git commit -m \"%s\"" % texts[key]))

    def test_reads_utf8_on_a_computer_with_another_text_format(self):
        data = json.dumps({"tool_input": {"command": 'git commit -m "%s"' % self.DASH}}, ensure_ascii=False)
        env = dict(os.environ, PYTHONIOENCODING="cp1252", CLAUDE_PLUGIN_OPTION_PUBLISH_NO_DASHES="true")
        script = os.path.join(ROOT, "scripts", "publish_guard.py")
        done = subprocess.run([sys.executable, "-B", script], input=data.encode("utf-8"), env=env, capture_output=True)
        self.assertEqual(done.returncode, 2, done.stderr)

    def test_allows(self):
        for cmd in ("git commit -m 'Fix a - b'", "echo '%s'" % self.DASH, "echo 'git commit' '%s'" % self.DASH,
                    "gh pr create --body-file missing.md"):
            with self.subTest(cmd):
                self.allows(self.guard("publish_guard", cmd, **self.ON))


class ReplyStyle(Case):
    def reply(self, text, **options):
        rows = [
            {"type": "user", "message": {"content": "An older prompt \u2014 x"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Older; reply."}]}},
            {"type": "user", "message": {"content": "hi"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": "x"}]}},
            {"type": "assistant", "isSidechain": True, "message": {"content": [{"type": "text", "text": "a; b"}]}},
            {"type": "user", "message": {"content": "next"}},
        ]
        path = self.write("t.jsonl", "\n".join(map(json.dumps, rows)))
        options.setdefault("reply_style", "true")
        done = run("scripts/reply_style.py", {"transcript_path": path, "prompt": "next"}, **options)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.stdout else ""

    def test_clean_reply_adds_nothing(self):
        self.assertEqual(self.reply("The test passed. It took 4 seconds.\n\n```\na; b \u2014 c\n```\n\nUse `a; b`."), "")

    def test_finds_problems(self):
        for text, reason in (
            ("One \u2014 two.", "Long dashes: 1"),
            ("Done \U0001f680", "Emojis: 1"),
            ("One; two.", "Semicolons: 1"),
            ("We utilize it.", "\"utilize\" (write \"use\")"),
            ("Hope this helps.", "Filler"),
            ("It will be ready soon.", "Vague"),
            ("word " * 26 + ".", "Longest (26 words)"),
            ("One. " * 7, "Longest (7)"),
        ):
            with self.subTest(text):
                self.assertIn(reason, self.reply(text))

    def test_settings(self):
        self.assertEqual(self.reply("One; two.", reply_style="false"), "")
        self.assertEqual(self.reply("One; two.", reply_skip="semicolons"), "")
        self.assertEqual(self.reply("See #12 at 14:30."), "")
        both = self.reply("See #12 at 14:30.", reply_skip="none")
        self.assertIn("14:30", both)
        self.assertIn("#12", both)
        self.assertIn("write \"strong\"", self.reply("A robust plan.", reply_words="robust=strong, x"))
        self.assertIn("over 5 words", self.reply("This one has six words here.", reply_max_words="5"))


class Manifest(unittest.TestCase):
    def test_guards_also_check_the_windows_shell(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            groups = json.load(f)["hooks"]["PreToolUse"]
        self.assertEqual([set(g["matcher"].split("|")) for g in groups], [{"Bash", "PowerShell"}])


class StatusLine(Case):
    def line(self, minutes, size, *args, cache=None):
        stamp = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")
        usage = {"cache_read_input_tokens": size}
        rows = [{"type": "assistant", "timestamp": stamp, "message": {"usage": usage}}]
        if cache:
            made = {"cache_creation_input_tokens": 9, "cache_creation": {cache: 9}}
            rows.insert(0, {"type": "assistant", "timestamp": stamp, "message": {"usage": made}})
        path = self.write("t.jsonl", "\n".join(map(json.dumps, rows)))
        return run("extras/statusline.py", {"transcript_path": path}, args=args).stdout.strip()

    def test_line(self):
        self.assertRegex(self.line(8, 84000), r"^ctx 84k \| step ~8k \| cache 5[12]m left$")
        self.assertIn("cache expired", self.line(8, 84000, "--cache-minutes", "5"))
        self.assertIn("/clear", self.line(8, 84000, "--clear-at", "80000"))
        self.assertEqual(run("extras/statusline.py", "{}").stdout.strip(), "new chat")

    def test_finds_how_long_the_cache_lives(self):
        hour, short = "ephemeral_1h_input_tokens", "ephemeral_5m_input_tokens"
        self.assertRegex(self.line(8, 84000, cache=hour), r"cache 5[12]m left$")
        self.assertIn("cache expired", self.line(8, 84000, cache=short))
        self.assertRegex(self.line(2, 84000, cache=short), r"cache [23]m left$")
        self.assertRegex(self.line(8, 84000, "--cache-minutes", "60", cache=short), r"cache 5[12]m left$")


if __name__ == "__main__":
    unittest.main()
