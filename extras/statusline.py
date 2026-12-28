#!/usr/bin/env python3
"""Status line for Claude Code: context size, the cost of one step, and the
time left on the prompt cache.

    ctx 84k | step ~8k | cache 52m left

It reads the last reply in the session transcript. "step" is about 10% of the
context, because a cache read costs about 10% of normal input tokens.

    --cache-minutes N   how long your prompt cache lives (default 60)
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
    """The context size and the time of the last reply."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - TAIL))
            lines = f.read().splitlines()
    except (OSError, TypeError):
        return 0, None
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("type") != "assistant" or entry.get("isSidechain"):
            continue
        usage = (entry.get("message") or {}).get("usage") or {}
        keys = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
        size = sum(usage.get(key) or 0 for key in keys)
        if size:
            return size, entry.get("timestamp")
    return 0, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-minutes", type=int, default=60)
    parser.add_argument("--clear-at", type=int, default=150_000)
    args = parser.parse_args()
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    size, stamp = last_reply(data.get("transcript_path"))
    if not size:
        print("new chat")
        return
    parts = ["ctx " + k(size), "step ~" + k(size * 0.1)]
    if stamp:
        then = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        left = args.cache_minutes - (datetime.now(timezone.utc) - then).total_seconds() / 60
        parts.append("cache %dm left" % left if left > 0 else "cache expired")
    if size >= args.clear_at:
        parts.append("new task? /clear")
    print(" | ".join(parts))


if __name__ == "__main__":
    main()
