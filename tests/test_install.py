"""Run install.py as a user does, with a made-up `claude` command and an empty
config folder. The tests never touch your own Claude Code settings.

    python3 -m unittest discover tests
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALL = os.path.join(ROOT, "install.py")
PLUGIN = "agent-guards@urazalievf"

# It keeps the parts of `claude plugin` that install.py uses, and writes each call to a file.
FAKE = r'''#!%(python)s
import json, os, sys
args = sys.argv[1:]
home = os.environ["CLAUDE_CONFIG_DIR"]
settings = os.path.join(home, "settings.json")
with open(os.path.join(home, "calls"), "a") as f:
    f.write(json.dumps(args) + "\n")
def load():
    return json.load(open(settings)) if os.path.exists(settings) else {}
def save(data):
    json.dump(data, open(settings, "w"), indent=2)
if "--help" in args:
    print("" if os.environ.get("FAKE_OLD") else "--config <key=value>  --marketplace <source>")
elif args[:2] == ["plugin", "install"]:
    if os.environ.get("FAKE_POLICY"):
        print('Marketplace "x" is blocked by enterprise policy', file=sys.stderr)
        sys.exit(1)
    data = load()
    source = args[args.index("--marketplace") + 1]
    folder = {"source": "directory", "path": source} if source.startswith("/") else {"source": "github", "repo": source}
    known = data.setdefault("extraKnownMarketplaces", {}).setdefault("urazalievf", {"source": folder})
    if known["source"] != folder:
        print('Marketplace "urazalievf" is already added from a different source', file=sys.stderr)
        sys.exit(1)
    data.setdefault("enabledPlugins", {})["%(plugin)s"] = True
    options = data.setdefault("pluginConfigs", {}).setdefault("%(plugin)s", {}).setdefault("options", {})
    for key, value in (a.split("=", 1) for flag, a in zip(args, args[1:]) if flag == "--config"):
        options[key] = {"true": True, "false": False}.get(value, value)
    save(data)
elif args[:2] == ["plugin", "list"]:
    on = "%(plugin)s" in load().get("enabledPlugins", {})
    print(json.dumps([{"id": "%(plugin)s", "version": "9.9.9", "installPath": os.environ.get("FAKE_ROOT", "%(root)s")}] if on else []))
elif args[:3] == ["plugin", "marketplace", "remove"]:
    data = load()
    data.get("extraKnownMarketplaces", {}).pop("urazalievf", None)
    save(data)
elif args[:2] == ["plugin", "uninstall"]:
    data = load()
    data.get("enabledPlugins", {}).pop("%(plugin)s", None)
    data.get("pluginConfigs", {}).pop("%(plugin)s", None)
    save(data)
'''


@unittest.skipIf(os.name == "nt", "the made-up claude command is a shell script")
class Install(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = os.path.realpath(folder.name)
        self.home, self.bin = os.path.join(self.dir, "config"), os.path.join(self.dir, "bin")
        os.makedirs(self.home)
        os.makedirs(self.bin)
        self.settings = os.path.join(self.home, "settings.json")
        self.status = os.path.join(self.home, "agent-guards-statusline.py")
        self.rules = os.path.join(self.home, "rules", "agent-guards.md")
        fake = os.path.join(self.bin, "claude")
        with open(fake, "w") as f:
            f.write(FAKE % {"python": sys.executable, "plugin": PLUGIN, "root": ROOT})
        os.chmod(fake, 0o755)

    def run_it(self, *args, code=0, script=(INSTALL,), cwd=None, **env):
        full = dict(os.environ, CLAUDE_CONFIG_DIR=self.home, HOME=self.dir, **env)
        full["PATH"] = env.get("PATH") or self.bin + os.pathsep + full["PATH"]
        done = subprocess.run(
            [sys.executable, "-B", *script, *args], env=full, capture_output=True, text=True,
            stdin=subprocess.DEVNULL, timeout=60, cwd=cwd,
        )
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def write(self, data):
        with open(self.settings, "w") as f:
            f.write(data if isinstance(data, str) else json.dumps(data))

    def read(self, path=None):
        with open(path or self.settings) as f:
            return f.read()

    def data(self):
        return json.loads(self.read())

    def options(self):
        return self.data()["pluginConfigs"][PLUGIN]["options"]

    def calls(self, *start):
        path = os.path.join(self.home, "calls")
        lines = self.read(path).splitlines() if os.path.exists(path) else []
        return [c for c in map(json.loads, lines) if c[: len(start)] == list(start) and "--help" not in c]

    def test_sets_up_all_parts(self):
        self.write({"model": "opus", "env": {"NAME": "J\u00fcrgen"}})
        out = self.run_it("--yes")
        call = self.calls("plugin", "install")[0]
        self.assertEqual(call[2:5], ["agent-guards", "--marketplace", "urazalievf/agent-guards"])
        on = self.options()
        for key in ("pr_behind_base", "pr_file_overlap", "publish_no_dashes", "publish_no_emojis",
                    "publish_no_ai_credit", "reply_style"):
            self.assertIs(on[key], True, key)
        data = self.data()
        self.assertEqual((data["model"], data["env"]), ("opus", {"NAME": "J\u00fcrgen"}))
        self.assertEqual(data["statusLine"]["type"], "command")
        self.assertIn(self.status.replace(os.sep, "/"), data["statusLine"]["command"])
        self.assertEqual(self.read(self.status), self.read(os.path.join(ROOT, "extras", "statusline.py")))
        self.assertIn("## Pull requests", self.read(self.rules))
        self.assertIn("Restart Claude Code", out)
        self.assertIn("--undo", out)

    def test_the_status_line_command_works(self):
        self.run_it("--yes")
        done = subprocess.run(self.data()["statusLine"]["command"], shell=True, input="{}", capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "new chat"))

    def test_keeps_what_you_already_set(self):
        mine = {"type": "command", "command": "my-line"}
        self.write({"statusLine": mine, "pluginConfigs": {PLUGIN: {"options": {"publish_no_dashes": False}}}})
        out = self.run_it("--yes")
        self.assertEqual(self.data()["statusLine"], mine)
        self.assertFalse(os.path.exists(self.status))
        self.assertIs(self.options()["publish_no_dashes"], False)
        self.assertIs(self.options()["publish_no_emojis"], True)
        self.assertIn("You already have a status line", out)

    def test_without(self):
        self.run_it("--yes", "--without", "publish,status-line")
        self.assertIs(self.options()["publish_no_dashes"], False)
        self.assertIs(self.options()["pr_behind_base"], True)
        self.assertNotIn("statusLine", self.data())
        rules = self.read(self.rules)
        self.assertNotIn("## Published text", rules)
        self.assertIn("## Replies", rules)

    def test_without_rules(self):
        self.run_it("--yes", "--without", "rules")
        self.assertFalse(os.path.exists(self.rules))

    def test_an_unknown_part_changes_nothing(self):
        out = self.run_it("--yes", "--without", "statusline", code=2)
        self.assertIn("status-line", out)
        self.assertEqual(self.calls("plugin"), [])

    def test_a_second_run_updates(self):
        self.run_it("--yes")
        before = self.data(), self.read(self.rules)
        self.run_it("--yes")
        self.assertEqual((self.data(), self.read(self.rules)), before)
        self.assertEqual(len(self.calls("plugin", "marketplace", "update")), 1)
        self.assertEqual(len(self.calls("plugin", "update")), 1)

    def test_a_second_run_keeps_rules_that_you_changed(self):
        self.run_it("--yes")
        with open(self.rules, "a") as f:
            f.write("- My own rule.\n")
        out = self.run_it("--yes")
        self.assertIn("- My own rule.", self.read(self.rules))
        self.assertIn("You changed the rules", out)

    def test_undo(self):
        self.write({"model": "opus"})
        self.run_it("--yes")
        self.run_it("--undo", "--yes")
        self.assertEqual(self.data().get("model"), "opus")
        self.assertNotIn("statusLine", self.data())
        self.assertFalse(os.path.exists(self.status))
        self.assertFalse(os.path.exists(self.rules))
        self.assertEqual(len(self.calls("plugin", "uninstall")), 1)
        self.assertEqual(len(self.calls("plugin", "marketplace", "remove")), 1)

    def test_undo_keeps_what_is_yours(self):
        self.run_it("--yes")
        with open(self.rules, "a") as f:
            f.write("- My own rule.\n")
        data = self.data()
        data["statusLine"] = {"type": "command", "command": "my-line"}
        self.write(data)
        self.run_it("--undo", "--yes")
        self.assertEqual(self.data()["statusLine"]["command"], "my-line")
        self.assertIn("- My own rule.", self.read(self.rules))

    def test_undo_with_nothing_installed(self):
        self.run_it("--undo", "--yes")
        self.assertFalse(os.path.exists(self.settings))

    def test_broken_settings_stop_before_any_change(self):
        self.write("{ not json")
        out = self.run_it("--yes", code=1)
        self.assertIn(self.settings, out)
        self.assertEqual(self.read(), "{ not json")
        self.assertEqual(self.calls("plugin"), [])

    def test_asks_before_it_changes_anything(self):
        out = self.run_it(code=1)
        self.assertIn("--yes", out)
        self.assertEqual(self.calls("plugin"), [])

    def test_no_claude(self):
        only = os.path.join(self.dir, "only")
        os.makedirs(only)
        for name in ("git", "python3"):
            os.symlink(sys.executable, os.path.join(only, name))
        out = self.run_it("--yes", code=1, PATH=only)
        self.assertIn("Claude Code", out)

    def test_old_claude(self):
        out = self.run_it("--yes", code=1, FAKE_OLD="1")
        self.assertIn("claude update", out)
        self.assertEqual(self.calls("plugin"), [])

    def test_a_blocked_install_stops(self):
        out = self.run_it("--yes", code=1, FAKE_POLICY="1")
        self.assertIn("blocked by enterprise policy", out)
        self.assertIn("urazalievf/agent-guards", out)
        self.assertFalse(os.path.exists(self.settings))
        self.assertFalse(os.path.exists(self.rules))

    def test_an_old_plugin_says_so(self):
        old = os.path.join(self.dir, "old")
        os.makedirs(old)
        out = self.run_it("--yes", code=1, FAKE_ROOT=old)
        self.assertIn("older than this script", out)
        self.assertNotIn("statusLine", self.data())

    def test_keeps_a_linked_settings_file(self):
        real = os.path.join(self.dir, "dotfiles.json")
        with open(real, "w") as f:
            f.write("{}")
        os.chmod(real, 0o600)
        os.symlink(real, self.settings)
        self.run_it("--yes")
        self.assertTrue(os.path.islink(self.settings))
        self.assertIn("statusLine", json.loads(self.read(real)))
        self.assertEqual(os.stat(real).st_mode & 0o777, 0o600)

    def test_another_source(self):
        self.run_it("--yes", "--from", "my-company/agent-guards")
        self.assertIn("my-company/agent-guards", self.calls("plugin", "install")[0])

    def test_a_folder_becomes_a_full_path(self):
        # Claude Code does not take "." as a source.
        os.makedirs(os.path.join(self.dir, "zip", "plugin"))
        for source, folder in ((".", "zip"), ("plugin", "zip/plugin"), ("./plugin", "zip/plugin"), ("~/zip", "zip")):
            self.run_it("--yes", "--from", source, cwd=os.path.join(self.dir, "zip"))
            self.assertIn(os.path.join(self.dir, *folder.split("/")), self.calls("plugin", "install")[-1], source)

    def test_a_folder_with_the_name_of_a_fork_changes_nothing(self):
        os.makedirs(os.path.join(self.dir, "my-company", "agent-guards"))
        self.run_it("--yes", "--from", "my-company/agent-guards", cwd=self.dir)
        self.assertIn("my-company/agent-guards", self.calls("plugin", "install")[0])

    def test_a_new_source_keeps_your_values(self):
        for name in ("old", "new"):
            os.makedirs(os.path.join(self.dir, name))
        old, new = os.path.join(self.dir, "old"), os.path.join(self.dir, "new")
        self.run_it("--yes", "--from", old)
        data = self.data()
        data["pluginConfigs"][PLUGIN]["options"].update(publish_no_emojis=False, reply_max_words=20, reply_words="robust=strong")
        self.write(data)
        os.rmdir(old)
        out = self.run_it("--yes", "--from", new)
        self.assertIn("It replaces the copy from " + old, out)
        self.assertEqual(self.data()["extraKnownMarketplaces"]["urazalievf"]["source"]["path"], new)
        self.assertIs(self.options()["publish_no_emojis"], False)
        self.assertEqual(str(self.options()["reply_max_words"]), "20")
        self.assertEqual(self.options()["reply_words"], "robust=strong")
        self.assertIs(self.options()["reply_style"], True)

    def test_a_branch_is_a_different_source(self):
        self.write({"extraKnownMarketplaces": {"urazalievf": {
            "source": {"source": "github", "repo": "urazalievf/agent-guards", "ref": "trial"}}}})
        out = self.run_it("--yes")
        self.assertIn("It replaces the copy from urazalievf/agent-guards#trial", out)
        self.assertEqual(len(self.calls("plugin", "marketplace", "remove")), 1)

    def test_the_same_source_removes_nothing(self):
        for source in ("my-company/agent-guards", self.dir):
            self.run_it("--yes", "--from", source)
            before = len(self.calls("plugin", "uninstall"))
            self.assertNotIn("replaces", self.run_it("--yes", "--from", source))
            self.assertEqual(len(self.calls("plugin", "uninstall")), before)

    def test_runs_as_pasted_text(self):
        self.run_it("--yes", script=("-c", self.read(INSTALL)))
        self.assertIn("statusLine", self.data())

    def test_tells_when_the_company_stops_hooks(self):
        spec = importlib.util.spec_from_file_location("install", INSTALL)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        managed = os.path.join(self.dir, "managed-settings.json")
        self.assertIsNone(module.stops_hooks([managed]))
        for text, found in (('{"allowManagedHooksOnly": true}', "allowManagedHooksOnly"),
                            ('{"disableAllHooks": true}', "disableAllHooks"), ("{}", None), ("bad", None)):
            with open(managed, "w") as f:
                f.write(text)
            self.assertEqual(module.stops_hooks([managed]), found)


if __name__ == "__main__":
    unittest.main()
