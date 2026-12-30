#!/usr/bin/env python3
"""Set up Agent Guards on this computer: the plugin with its settings, the
status line and the working rules.

    python3 install.py                        show the changes, then ask
    python3 install.py --without pr,rules     leave parts out
    python3 install.py --undo                 remove all of it

Run it again to update. It keeps the settings that you changed. It needs
Python 3.9 or later and no other package.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

SOURCE = "urazalievf/agent-guards"
MARKET = "urazalievf"
PLUGIN = "agent-guards@" + MARKET
PAGE = "https://github.com/urazalievf/agent-guards/blob/main/docs/troubleshooting.md"

GUARDS = {
    "focus": {"focus_guard": "true", "focus_scan_apps": "true"},
    "pr": {"pr_behind_base": "true", "pr_file_overlap": "true"},
    "publish": {"publish_no_dashes": "true", "publish_no_emojis": "true", "publish_no_ai_credit": "true"},
    "reply": {"reply_style": "true", "reply_skip": "none"},
}
PARTS = list(GUARDS) + ["status-line", "rules"]
SECTIONS = {"App windows": "focus", "Pull requests": "pr", "Published text": "publish", "Replies": "reply"}
MANAGED = {
    "darwin": "/Library/Application Support/ClaudeCode",
    "win32": r"C:\Program Files\ClaudeCode",
}.get(sys.platform, "/etc/claude-code")

HOME = os.path.join(os.path.expanduser("~"), ".claude")
CONFIG = os.environ.get("CLAUDE_CONFIG_DIR") or HOME
SETTINGS = os.path.join(CONFIG, "settings.json")
STATUS = os.path.join(CONFIG, "agent-guards-statusline.py")
RULES = os.path.join(CONFIG, "rules", "agent-guards.md")


class Stop(Exception):
    """A problem that the user must fix. The text says how."""


def say(text=""):
    print(text.encode("ascii", "replace").decode())


def run(*command, **options):
    return subprocess.run(
        command, stdin=None if "input" in options else subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", timeout=600, **options
    )


# Files

def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    """Write the whole file or nothing. A linked file stays a link, and the permissions stay."""
    path = os.path.realpath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, new = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".agent-guards-")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.chmod(new, os.stat(path).st_mode & 0o777 if os.path.exists(path) else 0o644)
        os.replace(new, path)
    except BaseException:
        os.unlink(new)
        raise


def load():
    if not os.path.exists(SETTINGS):
        return {}
    try:
        data = json.loads(read(SETTINGS) or "{}")
    except ValueError as error:
        raise Stop("%s is not valid JSON (%s). Correct it, then run this again." % (SETTINGS, error))
    if not isinstance(data, dict):
        raise Stop("%s must hold a JSON object. Correct it, then run this again." % SETTINGS)
    return data


def save(data):
    write(SETTINGS, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


# Claude Code

def find_claude():
    name = "claude.exe" if os.name == "nt" else "claude"
    local = os.path.join(os.path.expanduser("~"), ".local", "bin", name)
    found = shutil.which("claude") or (local if os.path.exists(local) else None)
    if not found:
        raise Stop("Claude Code is not on this computer. Get it from https://code.claude.com/docs/en/setup, "
                   "then run this again.")
    return found


def check(claude):
    text = run(claude, "plugin", "install", "--help").stdout
    if "--marketplace" not in text or "--config" not in text:
        raise Stop("This Claude Code is too old. Run `claude update`, then run this again.")
    if not shutil.which("git"):
        raise Stop("Claude Code needs git to get the plugin. Get it from https://git-scm.com, then run this again.")
    python = shutil.which("python3")
    if not python or run(python, "-c", "print(1)").returncode:
        raise Stop("The guards run with the command `python3`, and it does not work here. Get Python from "
                   "https://www.python.org/downloads/, open a new terminal, then run this again.")


def installed(claude):
    try:
        entries = json.loads(run(claude, "plugin", "list", "--json").stdout)
    except ValueError:
        return None
    return next((e for e in entries if isinstance(e, dict) and e.get("id") == PLUGIN), None)


def full_source(source):
    """The full path of a folder. Claude Code does not take "." as a source."""
    folder = os.path.abspath(os.path.expanduser(source))
    a_repo = re.fullmatch(r"[\w-][\w.-]*/[\w.-]+", source)
    return folder if os.path.isdir(folder) and not a_repo else source


def folder_of(entry, source):
    for key in ("readFromFolder", "installPath"):
        path = (entry or {}).get(key)
        if isinstance(path, str) and os.path.exists(os.path.join(path, "extras", "rules.md")):
            return path
    raise Stop("The plugin from %s is older than this script, or its files are not there. Update that copy, "
               "then run this again. See %s" % (source, PAGE))


def call(claude, source, *command):
    done = run(claude, *command)
    if done.returncode:
        raise Stop(
            "Claude Code could not do `claude %s`:\n\n%s\n\nIf your company blocks plugins, ask the administrator to "
            "permit the marketplace %s.\nMore help: %s" % (" ".join(command[:3]), done.stdout.strip(), source, PAGE)
        )


def options_of(data):
    entry = (data.get("pluginConfigs") or {}).get(PLUGIN) or {}
    return entry.get("options") or {}


def other_source(data, source):
    """Where the plugin comes from now, if that is not `source`."""
    entry = (data.get("extraKnownMarketplaces") or {}).get(MARKET) or {}
    known = entry.get("source") or {}
    now = known.get("path") or known.get("repo") or known.get("url")
    if now and known.get("ref"):
        now += "#" + known["ref"]
    if not now or now == source or os.path.realpath(now) == os.path.realpath(source):
        return None
    return now


def is_on(options, guard):
    return any(options.get(key) is True for key in GUARDS[guard])


def stops_hooks(paths):
    """The setting that stops the hooks of a plugin, if one of these files has it."""
    for path in paths:
        try:
            data = json.loads(read(path))
        except (OSError, ValueError):
            continue
        for key in ("disableAllHooks", "allowManagedHooksOnly"):
            if isinstance(data, dict) and data.get(key) is True:
                return key
    return None


# The parts

def set_plugin(claude, source, without):
    data = load()
    have, now, values = installed(claude), options_of(data), {}
    if other_source(data, source):
        # Claude Code takes a new source only after the old one is gone, and that also deletes the settings.
        values = {key: str(value).lower() if isinstance(value, bool) else str(value) for key, value in now.items()}
        if have:
            call(claude, source, "plugin", "uninstall", PLUGIN)
        call(claude, source, "plugin", "marketplace", "remove", MARKET)
    elif have:
        call(claude, source, "plugin", "marketplace", "update", MARKET)
        call(claude, source, "plugin", "update", PLUGIN)
    for guard, wanted in GUARDS.items():
        for key, value in wanted.items():
            if guard in without:
                if value == "true":
                    values[key] = "false"
            elif key not in now:
                values[key] = value
    config = [text for key, value in values.items() for text in ("--config", key + "=" + value)]
    call(claude, source, "plugin", "install", "agent-guards", "--marketplace", source, *config)
    entry = installed(claude)
    return folder_of(entry, source), entry.get("version", "")


def mine(data):
    """Whether the status line in the settings is the one from this script."""
    line = data.get("statusLine")
    return isinstance(line, dict) and os.path.basename(STATUS) in str(line.get("command"))


def set_status_line(folder):
    data = load()
    if data.get("statusLine") and not mine(data):
        return "You already have a status line, so it stays."
    write(STATUS, read(os.path.join(folder, "extras", "statusline.py")))
    if not mine(data):
        path = '"%s"' % STATUS.replace(os.sep, "/")
        if os.name != "nt" and os.path.realpath(CONFIG) == os.path.realpath(HOME):
            path = "~/.claude/" + os.path.basename(STATUS)
        data["statusLine"] = {"type": "command", "command": "python3 " + path, "refreshInterval": 60}
        save(data)
    return "The status line is on."


def signed(body):
    code = hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]
    return "<!-- From Agent Guards, check %s. If you change this file, updates leave it alone. -->\n%s" % (code, body)


def changed():
    """Whether the user changed the rules file after this script wrote it."""
    return os.path.exists(RULES) and read(RULES) != signed(read(RULES).partition("\n")[2])


def set_rules(folder):
    if changed():
        return "You changed the rules in %s, so they stay." % RULES
    options = options_of(load())
    first, *rest = read(os.path.join(folder, "extras", "rules.md")).split("\n## ")
    keep = [first]
    for section in rest:
        guard = SECTIONS.get(section.partition("\n")[0])
        if guard == "focus" and sys.platform != "darwin":
            continue
        if guard is None or is_on(options, guard):
            keep.append(section)
    write(RULES, signed("\n## ".join(keep).rstrip("\n") + "\n"))
    return "The rules are in %s." % RULES


def try_guard(folder):
    """Run one guard as Claude Code does. It must stop this commit."""
    command = {"tool_input": {"command": 'git commit -m "One \u2014 two"'}, "cwd": folder}
    done = run(
        shutil.which("python3"), "-B", os.path.join(folder, "scripts", "publish_guard.py"), input=json.dumps(command),
        env=dict(os.environ, CLAUDE_PLUGIN_OPTION_PUBLISH_NO_DASHES="true"),
    )
    if done.returncode != 2:
        raise Stop("The plugin is on, but a test of the publish guard failed:\n\n%s\n\nSee %s"
                   % (done.stdout.strip(), PAGE))
    return "Test: the publish guard stopped a sample commit."


def ask(question, yes):
    if yes:
        return
    if not sys.stdin or not sys.stdin.isatty():
        raise Stop("This needs your answer, and there is no terminal. Add --yes to go on without a question.")
    try:
        answer = input(question + " [y/N] ")
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer.strip().lower() not in ("y", "yes"):
        raise Stop("Nothing changed.")


def install(args):
    claude = find_claude()
    data = load()
    check(claude)
    guards = [g for g in GUARDS if g not in args.without]
    steps = ["The plugin agent-guards from %s. Guards: %s." % (args.source, ", ".join(guards) or "none")]
    old = other_source(load(), args.source)
    if old:
        steps[0] += "\n     It replaces the copy from %s and keeps your settings." % old
    if "status-line" not in args.without:
        steps.append("A status line with the context size and the time left on the cache.")
    if "rules" not in args.without:
        steps.append("A file with working rules: %s" % RULES)
    say("Agent Guards sets up these parts for Claude Code in %s:\n" % CONFIG)
    for number, step in enumerate(steps, 1):
        say("  %d. %s" % (number, step))
    say("\nYour other settings stay as they are.\n")
    ask("Go on?", args.yes)

    folder, version = set_plugin(claude, args.source, args.without)
    say("- The plugin is on, version %s." % version)
    if "status-line" not in args.without:
        say("- " + set_status_line(folder))
    if "rules" not in args.without:
        say("- " + set_rules(folder))
    say("- " + try_guard(folder))

    managed = [os.path.join(MANAGED, "managed-settings.json")]
    stop = stops_hooks([SETTINGS] + managed)
    if stop:
        say("\nNote: the setting %s is on, so Claude Code does not run the guards." % stop)
    if is_on(options_of(load()), "pr") and not shutil.which("gh"):
        say("\nNote: to find open pull requests that change the same files, the pr guard needs the command gh: "
            "https://cli.github.com")
    say("\nRestart Claude Code to use it. To remove all of it, run the same command with --undo at the end.")


def undo(args):
    claude = find_claude()
    data = load()
    say("This removes the plugin agent-guards, its status line and its rules file from %s.\n" % CONFIG)
    ask("Go on?", args.yes)
    if installed(claude):
        call(claude, args.source, "plugin", "uninstall", PLUGIN)
        call(claude, args.source, "plugin", "marketplace", "remove", MARKET)
        say("- The plugin is gone.")
    data = load()
    if mine(data):
        del data["statusLine"]
        save(data)
        say("- The status line is gone.")
    if os.path.exists(STATUS):
        os.unlink(STATUS)
    if changed():
        say("- You changed the rules in %s, so they stay." % RULES)
    elif os.path.exists(RULES):
        os.unlink(RULES)
        say("- The rules file is gone.")
    say("\nRestart Claude Code to finish.")


def main():
    parser = argparse.ArgumentParser(prog="install.py", description="Set up Agent Guards for Claude Code.")
    parser.add_argument("--yes", action="store_true", help="do not ask")
    parser.add_argument("--undo", action="store_true", help="remove all that this script made")
    parser.add_argument("--without", default="", metavar="PARTS", help="leave out: a comma list of " + ", ".join(PARTS))
    parser.add_argument("--from", dest="source", default=SOURCE, metavar="SOURCE",
                        help="your fork (owner/repo) or a folder with the plugin")
    args = parser.parse_args()
    args.source = full_source(args.source)
    args.without = {part.strip() for part in args.without.split(",") if part.strip()}
    unknown = args.without - set(PARTS)
    if unknown:
        parser.error("unknown part: %s. Use: %s" % (", ".join(sorted(unknown)), ", ".join(PARTS)))
    try:
        (undo if args.undo else install)(args)
    except Stop as problem:
        say("\n%s" % problem)
        return 1
    except (OSError, subprocess.TimeoutExpired) as error:
        say("\nStopped: %s" % error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
