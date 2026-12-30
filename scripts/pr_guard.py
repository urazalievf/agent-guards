#!/usr/bin/env python3
"""PreToolUse hook (Bash and PowerShell): stop a push that would leave a pull request with a
merge conflict. Both checks are off until the user turns them on.

  - pr_behind_base: the branch is behind the base branch
  - pr_file_overlap: another open pull request changes one of the same files

It checks `git push` and `gh pr create`. Exit 2 blocks the command and shows
the message to Claude. The guard lets through anything it can't check: no
repo, no origin, no network, no `gh`, or a push of the base branch itself.
"""
import json
import os
import re
import subprocess
import sys

import guardlib as lib

PUSH = re.compile(
    r"(?:^|[;&|(\n])\s*(?:[A-Za-z_]\w*=\S*\s+)*"
    r"(?P<hit>git(?:\s+-C\s+(?:\"[^\"\n]+\"|'[^'\n]+'|\S+))?\s+push|gh\s+pr\s+create)(?=\s|$|[;&|)])(?P<args>[^;&|\n]*)"
)
NO_BRANCH = re.compile(r"(?:^|\s)(?:--delete|-d|--tags|--dry-run|-n|:\S+)(?=\s|$)")
BASE = re.compile(r"(?:^|\s)(?:--base|-B)(?:=|\s+)[\"']?([^\s\"']+)")


def call(folder, *args, timeout=20):
    """The output of a command, or None if it failed."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        done = subprocess.run(
            args, cwd=folder, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def base_branch(folder, args):
    asked = BASE.search(args)
    if asked:
        return asked.group(1)
    head = call(folder, "git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if head:
        return head.split("/", 1)[1]
    for name in ("main", "master"):
        if call(folder, "git", "rev-parse", "--verify", "--quiet", "refs/remotes/origin/" + name):
            return name
    return None


def overlap(folder, branch, base):
    changed = call(folder, "git", "-c", "core.quotePath=false", "diff", "--name-only", "origin/%s...HEAD" % base)
    listed = changed and call(
        folder, "gh", "pr", "list", "--state", "open", "--limit", "50", "--json", "url,headRefName,files"
    )
    if not listed:
        return []
    mine = set(changed.split("\n"))
    return [
        "  %s %s" % (pr["url"], f["path"])
        for pr in json.loads(listed)
        if pr["headRefName"] != branch
        for f in pr.get("files") or []
        if f["path"] in mine
    ]


def main():
    behind, files = lib.flag("pr_behind_base"), lib.flag("pr_file_overlap")
    if not behind and not files:
        return 0
    data = lib.read_input()
    cmd = lib.drop_heredocs(lib.command_of(data))
    mask = lib.quoted(cmd)
    pushes = [
        m for m in PUSH.finditer(cmd)
        if not mask[m.start("hit")] and not (m.group("hit").startswith("git") and NO_BRANCH.search(m.group("args")))
    ]
    if not pushes:
        return 0

    folder = lib.repo_folder(cmd, data.get("cwd") or os.getcwd())
    branch = call(folder, "git", "branch", "--show-current")
    base = branch and base_branch(folder, " ".join(m.group("args") for m in pushes if m.group("hit").startswith("gh")))
    if not base or branch == base or call(folder, "git", "fetch", "-q", "origin", base) is None:
        return 0

    if behind and call(folder, "git", "merge-base", "--is-ancestor", "origin/" + base, "HEAD") is None:
        print(
            "pr-guard: %s is behind origin/%s. Rebase on origin/%s as a separate command, run the checks again, "
            "then push once." % (branch, base, base),
            file=sys.stderr,
        )
        return 2
    shared = overlap(folder, branch, base) if files else []
    if shared:
        print(
            "pr-guard: another open pull request changes the same files, so one of them can conflict when the "
            "other merges:\n%s\nPut this change on that pull request's branch, or wait until it merges, rebase, "
            "then push." % "\n".join(shared[:20]),
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    lib.run(main)
