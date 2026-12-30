"""Helpers that the guards share: settings, hook input and shell text.

Claude Code gives each plugin setting to a hook as an environment variable,
CLAUDE_PLUGIN_OPTION_<KEY>. A missing or bad value gives the default.
"""
import json
import os
import re
import sys

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n\s*\2(?=\n|$)", re.S)
CD = re.compile(r"\s*cd\s+(\"[^\"\n]+\"|'[^'\n]+'|[^\s;&|]+)\s*(?:&&|;|\n)")
GIT_C = re.compile(r"\bgit\s+-C\s+(\"[^\"\n]+\"|'[^'\n]+'|[^\s;&|]+)")


def option(key, default=""):
    value = os.environ.get("CLAUDE_PLUGIN_OPTION_" + key.upper())
    return default if value is None or not value.strip() else value.strip()


def flag(key, default=False):
    value = option(key).lower()
    if value in ("true", "1", "yes", "on"):
        return True
    if value in ("false", "0", "no", "off"):
        return False
    return default


def number(key, default):
    try:
        value = int(float(option(key, default)))
    except (ValueError, OverflowError):
        return default
    return value if value > 0 else default


def read_input():
    """The JSON from Claude Code. It is UTF-8, also on a computer with another text format."""
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def command_of(data):
    return (data.get("tool_input") or {}).get("command") or ""


def drop_heredocs(text):
    return HEREDOC.sub(lambda m: m.group(3) + "\n", text)


def quoted(text):
    """For each character, whether it sits inside quotes or a comment."""
    mask, quote, i = [False] * (len(text) + 1), "", 0
    while i < len(text):
        c = text[i]
        if quote:
            mask[i] = True
            if c == "\\" and quote == '"':
                i += 1
                if i < len(text):
                    mask[i] = True
            elif c == quote:
                quote = ""
        elif c == "\\":
            i += 1
        elif c in "\"'":
            quote = c
        elif c == "#" and (i == 0 or text[i - 1] in " \t\n;"):
            while i < len(text) and text[i] != "\n":
                mask[i] = True
                i += 1
            continue
        i += 1
    return mask


def path_in(folder, name):
    return os.path.join(folder, os.path.expanduser(name.strip("'\"")))


def after_cd(cmd, cwd):
    """The folder after a leading `cd <dir> &&`, or cwd."""
    m = CD.match(cmd)
    return path_in(cwd, m.group(1)) if m else cwd


def repo_folder(cmd, cwd):
    """The folder a git command works in: a leading cd, then git -C."""
    folder = after_cd(cmd, cwd)
    m = GIT_C.search(cmd)
    return path_in(folder, m.group(1)) if m else folder


def run(main):
    """Run a guard. An error inside a guard must never stop the user's work."""
    try:
        code = main()
    except Exception:
        code = 0
    sys.exit(code)
