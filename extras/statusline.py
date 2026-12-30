#!/usr/bin/env python3
"""Status line for Claude Code: context size, the cost of one step, and the
time left on the prompt cache.

    ctx 84k | step ~8k | cache 52m left

It reads the last reply in the session transcript. "step" is about 10% of the
context, because a cache read costs about 10% of normal input tokens.

    --cache-minutes N   how long your prompt cache lives (default: 60 or 5, as
                        the transcript shows)
    --clear-at N        show "new task? /clear" from N tokens (default 150000)
"""
import argparse
import json
import sys
from datetime import datetime, timezone

TAIL = 2_000_000


def k(n):
    return "%dk" % round(n / 1000)


def last_reply(path):
    """The context size and the time of the last reply, and the minutes that its cache lives."""
    size, stamp = 0, None
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - TAIL))
            lines = f.read().splitlines()
    except (OSError, TypeError):
        return 0, None, 60
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("type") != "assistant" or entry.get("isSidechain"):
            continue
        usage = (entry.get("message") or {}).get("usage") or {}
        if not size:
            keys = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
            size, stamp = sum(usage.get(key) or 0 for key in keys), entry.get("timestamp")
        made = usage.get("cache_creation") or {}
        for key, minutes in (("ephemeral_1h_input_tokens", 60), ("ephemeral_5m_input_tokens", 5)):
            if size and made.get(key):
                return size, stamp, minutes
    return size, stamp, 60


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-minutes", type=int)
    parser.add_argument("--clear-at", type=int, default=150_000)
    args = parser.parse_args()
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except ValueError:
        data = {}
    size, stamp, minutes = last_reply(data.get("transcript_path"))
    if not size:
        print("new chat")
        return
    parts = ["ctx " + k(size), "step ~" + k(size * 0.1)]
    if stamp:
        then = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        left = (args.cache_minutes or minutes) - (datetime.now(timezone.utc) - then).total_seconds() / 60
        parts.append("cache %dm left" % left if left > 0 else "cache expired")
    if size >= args.clear_at:
        parts.append("new task? /clear")
    print(" | ".join(parts))


if __name__ == "__main__":
    main()
