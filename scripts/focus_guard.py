#!/usr/bin/env python3
"""PreToolUse hook (Bash and PowerShell, macOS): keep new windows behind the user's window.

It blocks a command that would take the keyboard focus:
  - `open` without -g
  - a direct start of X.app/Contents/MacOS/X, except with --headless,
    --version or --help
  - osascript that activates an app, types, clicks or shows a dialog
  - a browser test with a window: --headed, --ui, --debug, headless: false
  - cliclick
  - with the setting focus_scan_apps: a start of an app outside /Applications
    whose code puts its own window in front (`open -g` does not stop that)
It also reads throwaway scripts in a temp folder that the command runs.

Exit 2 blocks the command and shows the message to Claude. The guard lets
through anything it can't read. FOCUS_OK=1 before a command lets it through.
"""
import os
import re
import sys

import guardlib as lib

START = (
    r"(?:^|[;&|({`\n]|\$\()\s*"
    r"(?:(?:then|do|else|if|while|until|!|time|exec|nohup|sudo|env|xargs(?:\s+-\S+)*)\s+)*"
    r"(?:[A-Za-z_]\w*=(?:\"[^\"]*\"|'[^']*'|[^\s;&|]*)\s+)*"
)
OPEN = re.compile(START + r"(?P<hit>(?:/usr/bin/)?open)(?P<args>(?:[ \t][^;&|\n]*)?)(?=$|[;&|\n)])")
BINARY = re.compile(
    START + r"(?P<hit>\"[^\"\n]*\.app/Contents/MacOS/[^\"\n]+\"|'[^'\n]*\.app/Contents/MacOS/[^'\n]+'"
    r"|(?:\\.|[^\s;&|\"'()=])*\.app/Contents/MacOS/(?:\\.|[^\s;&|\"'()])+)(?P<args>[^;&|\n]*)"
)
QUIET = re.compile(r"(?:^|\s)(?:--headless\S*|--version|--help|-h)(?=\s|$)")
OSA = re.compile(START + r"(?P<hit>(?:/usr/bin/)?osascript)\b")
OSA_BAD = re.compile(
    r"(?<![/\w])activate\b|\bset\s+frontmost\b|\bkeystroke\b|\bkey\s+code\b|\bclick\b|\bdisplay\s+(?:dialog|alert)\b", re.I
)
HEADED = re.compile(START + r"(?P<hit>(?:(?:npx|npm|pnpm|yarn|bunx?|node)\b[^;&|\n]*|playwright\b[^;&|\n]*))")
HEADED_BAD = re.compile(
    r"--headed\b|:headed\b|\bplaywright\b.*\s--(?:ui|debug)(?=\s|$)|\bplaywright\s+(?:codegen|open|show-report|show-trace)\b"
)
PWDEBUG = re.compile(START + r"PWDEBUG=(?!0)|(?:^|[;&|\n]\s*)PWDEBUG=[^0\s]")
RUNNER = re.compile(START + r"(?P<hit>node|python3?|npx|tsx|bun|deno|uv)\b")
WINDOWED = re.compile(r"\bheadless[\"']?\s*[:=]\s*[Ff]alse\b")
BROWSER = re.compile(r"\.launch|launch_persistent|chromium|playwright|puppeteer|webdriver|selenium", re.I)
POINTER = re.compile(START + r"(?P<hit>cliclick)\b")
SCRIPT = re.compile(
    START + r"(?P<hit>(?:(?:/bin/|/usr/bin/)?(?:ba|z)?sh|python3?|node|source|\.)\s+(?:-\w+\s+)*)?"
    r"(?P<path>\"[^\"\n]+\"|'[^'\n]+'|[^\s;&|\"'()<>]+)"
)
APP = re.compile(r"\"([^\"\n]*?\.app)(?=[/\"])|'([^'\n]*?\.app)(?=[/'])|((?:\\.|[^\s;&|\"'()=<>])*\.app)(?![\w.])")
ALLOW = re.compile(r"(?:^|[\s;&|(])FOCUS_OK=1\s")
TEMP = ("/tmp/", "/private/tmp/", "/var/folders/", "/private/var/folders/")
INSTALLED = ("/Applications/", "/System/")
FRONT_CALLS = (
    (b"orderFrontRegardless", "orderFrontRegardless()"),
    (b"activateIgnoringOtherApps:", "activate(ignoringOtherApps:)"),
)
MAX_SCRIPT = 200_000


def expand(text):
    """Put the value of simple NAME=value assignments in place of $NAME."""
    names = {}
    for m in re.finditer(r"(?:^|[\s;&|(])([A-Za-z_]\w*)=(\"[^\"\n]*\"|'[^'\n]*'|[^\s;&|()]+)", text):
        value = m.group(2).strip("\"'")
        for k, v in names.items():
            value = re.sub(r"\$(?:\{%s\}|%s\b)" % (k, k), lambda _: v, value)
        names[m.group(1)] = value
    for k, v in names.items():
        text = re.sub(r"\$(?:\{%s\}|%s\b)" % (k, k), lambda _: v, text)
    return text


def hits(pattern, text, mask, group="hit"):
    for m in pattern.finditer(text):
        if m.group(group) and not mask[m.start(group)]:
            yield m


def background(args):
    flags = re.split(r"\s--args\b", args)[0]
    return re.search(r"(?:^|\s)(?:-[A-Za-z]*g[A-Za-z]*|--background|-h|--help)(?=\s|$)", flags)


def check(raw, cwd, starts, depth=0):
    """Why this command takes the focus, or None. Adds app starts to `starts`."""
    full = expand(raw)
    text = lib.drop_heredocs(full)
    mask = lib.quoted(text)
    folder = lib.after_cd(text, cwd)
    for m in hits(OPEN, text, mask):
        fed = "xargs" in text[m.start() : m.start("hit")]
        if (fed or m.group("args").strip()) and not background(m.group("args")):
            return "`open%s` brings the app to the front. Add -g: `open -g ...`." % m.group("args")[:80]
        starts.extend((next(g for g in a.groups() if g), folder) for a in APP.finditer(m.group("args")))
    for m in hits(BINARY, text, mask):
        if not QUIET.search(m.group("args")):
            return (
                "a direct start of `%s` takes the front. Use `open -g -n --stdout <log> <path>.app --args ...`, "
                "and `pgrep -n -f <path>.app` for the process id. Run Chrome with --headless." % m.group("hit")[-90:]
            )
    for m in hits(OSA, text, mask):
        bad = OSA_BAD.search(full, full.find("osascript"))
        if bad:
            return "osascript with `%s` takes the front or the keyboard. Do this step without it." % bad.group(0)
    for m in hits(HEADED, text, mask):
        bad = HEADED_BAD.search(m.group("hit"))
        if bad:
            return "`%s` opens a browser window. Run the browser headless." % bad.group(0).strip()[-60:]
    if PWDEBUG.search(text):
        return "PWDEBUG opens a browser window. Run the browser headless."
    if next(hits(RUNNER, text, mask), None) and WINDOWED.search(full) and BROWSER.search(full):
        return "`headless: false` opens a browser window. Run the browser headless."
    if next(hits(POINTER, text, mask), None):
        return "`cliclick` moves the pointer. Do this step without it."
    if depth > 2:
        return None
    for m in hits(SCRIPT, text, mask, "path"):
        found = check_script(lib.path_in(folder, m.group("path")), starts, depth)
        if found:
            return found
    return None


def check_script(path, starts, depth):
    path = os.path.realpath(path)
    if not path.startswith(TEMP) or not os.path.isfile(path) or os.path.getsize(path) > MAX_SCRIPT:
        return None
    with open(path, "rb") as f:
        data = f.read()
    if b"\0" in data:
        return None
    body = data.decode("utf-8", "replace")
    if re.search(r"\.(?:sh|zsh|bash|command)$", path) or re.match(r"#!\S*(?:/env )?\S*sh\b", body):
        found = check(body, os.path.dirname(path), starts, depth + 1)
    else:
        bad = BROWSER.search(body) and WINDOWED.search(body)
        found = bad and "`%s` opens a browser window. Run the browser headless." % bad.group(0)
    return "in %s: %s" % (path, found) if found else None


def scan_apps(starts):
    """Why a started app comes to the front although `open -g` started it."""
    for name, folder in starts:
        path = lib.path_in(folder, name.replace("\\ ", " "))
        binaries = os.path.join(path, "Contents/MacOS")
        if path.startswith(INSTALLED) or not os.path.isdir(binaries):
            continue
        code = b""
        for item in os.listdir(binaries):
            with open(os.path.join(binaries, item), "rb") as f:
                code += f.read()
        for symbol, call in FRONT_CALLS:
            if symbol in code:
                return (
                    "%s calls %s, and `open -g` does not stop that. Do not start this build until it has a "
                    "mode that keeps its window in the background." % (path[-90:], call)
                )
    return None


def main():
    if sys.platform != "darwin" or not lib.flag("focus_guard", True):
        return 0
    data = lib.read_input()
    cmd = lib.command_of(data)
    if not cmd or ALLOW.search(cmd):
        return 0
    starts = []
    found = check(cmd, data.get("cwd") or os.getcwd(), starts)
    if not found and lib.flag("focus_scan_apps"):
        found = scan_apps(starts)
    if not found:
        return 0
    print(
        "focus-guard: " + found + "\nThe user works on this Mac: a window must open in the background. "
        "Only if the user asked in this session to see the window in front, put FOCUS_OK=1 before the command.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    lib.run(main)
