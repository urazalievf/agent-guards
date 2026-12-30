#!/usr/bin/env python3
"""PreToolUse hook (Bash and PowerShell): check text before a command publishes it. Each
check is off until the user turns it on.

  - publish_no_dashes: no em dashes or en dashes
  - publish_no_emojis: no emojis
  - publish_no_ai_credit: no AI credit lines or trailers

It checks `git commit`, `git tag` and `gh pr|issue|release
create|edit|comment|review`, and the files that -F, --file, --body-file or
--notes-file name. Exit 2 blocks the command and shows the message to Claude.
"""
import os
import re
import sys

import guardlib as lib

TRIGGER = re.compile(
    r"(?:^|[;&|(`\n]|\$\()\s*(?:[A-Za-z_]\w*=\S*\s+)*"
    r"(?P<hit>git(?:\s+-C\s+(?:\"[^\"\n]+\"|'[^'\n]+'|\S+))?\s+(?:commit|tag)\b"
    r"|gh\s+(?:pr|issue|release)\s+(?:create|edit|comment|review)\b)"
)
DASH = re.compile("[\u2012\u2013\u2014\u2015\u2e3a\u2e3b]")
EMOJI = re.compile(
    "[\U0001f000-\U0001faff\u2600-\u27bf\u2b00-\u2bff\u231a\u231b\u23e9-\u23f3\u23f8-\u23fa\ufe0f]"
)
CREDIT = [
    re.compile(r"co-authored-by:[^\n]*(?:claude|anthropic)", re.I),
    re.compile(r"^[^\w\n]*generated (?:with|by|using) \[?claude", re.I | re.M),
    re.compile(r"claude\.(?:com|ai)/(?:claude-)?code", re.I),
    re.compile(r"^claude-session:", re.I | re.M),
]
FILE_FLAG = re.compile(r"(?:^|\s)(?:-F|--file|--body-file|--notes-file)(?:=|\s+)(\"[^\"]+\"|'[^']+'|\S+)")
MAX_FILE = 1_000_000


def plural(n, word, ending="s"):
    return "%d %s%s" % (n, word, "" if n == 1 else ending)


def near(text, m):
    return " ".join(text[max(0, m.start() - 30) : m.end() + 30].split())


def published_text(cmd, cwd):
    texts, folder = [cmd], lib.repo_folder(cmd, cwd)
    for name in FILE_FLAG.findall(cmd):
        try:
            with open(lib.path_in(folder, name), encoding="utf-8", errors="replace") as f:
                texts.append(f.read(MAX_FILE))
        except OSError:
            pass
    return "\n".join(texts)


def main():
    dashes, emojis, credit = (lib.flag("publish_no_" + k) for k in ("dashes", "emojis", "ai_credit"))
    if not (dashes or emojis or credit):
        return 0
    data = lib.read_input()
    cmd = lib.command_of(data)
    bare = lib.drop_heredocs(cmd)
    mask = lib.quoted(bare)
    if not any(not mask[m.start("hit")] for m in TRIGGER.finditer(bare)):
        return 0

    text = published_text(cmd, data.get("cwd") or os.getcwd())
    problems = []
    found = list(DASH.finditer(text)) if dashes else []
    if found:
        problems.append(
            "%s. Use a comma, a colon, parentheses, a period or a hyphen. First one: \"%s\""
            % (plural(len(found), "long dash", "es"), near(text, found[0]))
        )
    found = EMOJI.findall(text) if emojis else []
    if found:
        problems.append("%s (%s). Remove them." % (plural(len(found), "emoji"), "".join(sorted(set(found)))[:10]))
    found = next(filter(None, (rx.search(text) for rx in CREDIT)), None) if credit else None
    if found:
        problems.append("An AI credit: \"%s\". Remove it." % near(text, found))
    if not problems:
        return 0
    print(
        "publish-guard: this command publishes text that breaks the user's rules:\n- %s\n"
        "Fix the text, then run the command again." % "\n- ".join(problems),
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    lib.run(main)
