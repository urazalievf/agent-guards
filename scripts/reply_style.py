#!/usr/bin/env python3
"""UserPromptSubmit hook: check Claude's previous reply against plain-writing
rules. Off until the user turns on reply_style.

It reads the last reply from the session transcript. If it finds a problem, it
gives Claude a short list as context for the next reply. It never blocks a
prompt, and a clean reply adds nothing. It does not check code blocks, inline
code, link targets or URLs.
"""
import json
import os
import re

import guardlib as lib

TAIL_START = 256 * 1024
TAIL_MAX = 16 * 1024 * 1024

DASH = re.compile("[\u2012\u2013\u2014\u2015\u2e3a\u2e3b]")
EMOJI = re.compile(
    "[\U0001f000-\U0001faff\u2600-\u27bf\u2b00-\u2bff\u231a\u231b\u23e9-\u23f3\u23f8-\u23fa\ufe0f]"
)
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$", re.M | re.S)
INLINE_CODE = re.compile(r"`[^`\n]+`")
LINK = re.compile(r"!?\[([^\]\n]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
URL = re.compile(r"https?://[^\s)>\]]+")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
SENT_END = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[\"'(\[]*[A-Z0-9])")
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\u2019._/-]*")
QUOTED = re.compile("\"[^\"\n]{1,120}\"|\u201c[^\u201d\n]{1,120}\u201d")

PLAIN = [
    (r"\butili[sz](?:e|es|ed|ing|ation)\b", "use"),
    (r"\bcommenc(?:e|es|ed|ing)\b", "start"),
    (r"\bfacilitat(?:e|es|ed|ing)\b", "help"),
    (r"\bleverag(?:e|es|ed|ing)\b", "use"),
    (r"\bin order to\b", "to"),
    (r"\bprior to\b", "before"),
]
FILLER = [
    r"\bgreat question\b", r"\bhope this helps\b", r"\blet me know if\b",
    r"\bfeel free to\b", r"\bhappy to help\b", r"\bi'?d be happy to\b",
]
VAGUE = [r"\ba few\b", r"\bsoon\b", r"\bsignificant(?:ly)?\b"]
TIME = re.compile(
    r"\b\d{1,2}:\d{2}(?::\d{2})?\s?(?:UTC|GMT)\b|\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}"
    r"|\b(?:1[3-9]|2[0-3]|00):[0-5]\d\b(?!\s*(?:[AaPp]\.?[Mm]))"
)
BARE_REF = re.compile(r"(?<![\w/&#])#(\d{1,6})\b")


def text_blocks(entry):
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return [content]
    if not isinstance(content, list):
        return []
    return [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]


def is_prompt(entry):
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return False
    return bool(text_blocks(entry))


def collect(entries, current):
    """The text of the last reply, oldest first, and whether its start is known."""
    parts, skipped = [], False
    for entry in reversed(entries):
        if entry.get("isSidechain"):
            continue
        if entry.get("type") == "assistant":
            parts[:0] = text_blocks(entry)
        elif is_prompt(entry):
            same = current.strip() and "\n".join(text_blocks(entry)).strip() == current.strip()
            if not parts and not skipped and same:
                skipped = True
                continue
            return parts, True
    return parts, False


def last_reply(path, current):
    size, chunk = os.path.getsize(path), TAIL_START
    while True:
        start = max(0, size - chunk)
        with open(path, "rb") as f:
            f.seek(start)
            lines = f.read().split(b"\n")
        entries = []
        for line in lines[1:] if start else lines:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict):
                entries.append(entry)
        parts, done = collect(entries, current)
        if done or not start or chunk >= TAIL_MAX:
            return "\n\n".join(p for p in parts if p.strip())
        chunk *= 4


def user_words():
    """The reply_words setting: "word=replacement, word=replacement"."""
    pairs = (item.split("=", 1) for item in lib.option("reply_words").split(",") if "=" in item)
    return [(r"\b%s\b" % re.escape(a.strip().lower()), b.strip()) for a, b in pairs if a.strip() and b.strip()]


def lead(sentence, n=8):
    words = sentence.split()
    return " ".join(words[:n]) + (" ..." if len(words) > n else "")


def blocks(prose):
    """Each paragraph and each list item, as (text, is_paragraph)."""
    for block in re.split(r"\n\s*\n", prose):
        para, items = [], []
        for line in filter(str.strip, block.split("\n")):
            if LIST_ITEM.match(line):
                items.append(LIST_ITEM.sub("", line))
            elif items:
                items[-1] += " " + line.strip()
            else:
                para.append(line.strip())
        yield " ".join(para), True
        for item in items:
            yield item, False


def check(reply, skip, max_words, max_sentences):
    urls = set(URL.findall(reply))
    text = INLINE_CODE.sub("CODE", FENCE.sub("\n", reply))
    urls.update(m.group(2) for m in LINK.finditer(text))
    text = URL.sub("URL", LINK.sub(lambda m: m.group(1), text))
    text = re.sub(r"<[^>\n]+>", " ", text)
    prose = "\n".join(
        "" if re.match(r"\s*[|#]", line) or re.fullmatch(r"\s*[-*_ ]{3,}\s*", line) else line
        for line in text.split("\n")
    )
    # Quoted text is often an example. The checks on words and characters skip it.
    own = QUOTED.sub("Q", prose)
    lower = own.lower()
    issues = []

    def add(name, message):
        if name not in skip:
            issues.append(message)

    if DASH.search(own):
        add("dashes", "Long dashes: %d. Use a comma, a colon, parentheses or a period." % len(DASH.findall(own)))
    if EMOJI.search(own):
        add("emojis", "Emojis: %d. Use none." % len(EMOJI.findall(own)))
    if ";" in own:
        add("semicolons", "Semicolons: %d. Write two sentences." % own.count(";"))

    long_sentences, long_paragraphs = [], []
    for unit, is_paragraph in blocks(prose):
        sentences = [s for s in SENT_END.split(re.sub(r"[*_]{1,3}", "", unit).strip()) if WORD.search(s)]
        counted = [(len(WORD.findall(s)), s) for s in sentences]
        long_sentences += [c for c in counted if c[0] > max_words]
        if is_paragraph and len(sentences) > max_sentences:
            long_paragraphs.append((len(sentences), sentences[0]))
    if long_sentences:
        n, s = max(long_sentences)
        add("sentences", "Sentences over %d words: %d. Longest (%d words): \"%s\""
            % (max_words, len(long_sentences), n, lead(s)))
    if long_paragraphs:
        n, s = max(long_paragraphs)
        add("paragraphs", "Paragraphs over %d sentences: %d. Longest (%d): \"%s\""
            % (max_sentences, len(long_paragraphs), n, lead(s)))

    found = [(re.search(rx, lower), plain) for rx, plain in PLAIN + user_words()]
    found = ["\"%s\" (write \"%s\")" % (m.group(0), plain) for m, plain in found if m]
    if found:
        add("words", "Not simple words: %s." % ", ".join(found))
    for name, patterns, label in (("filler", FILLER, "Filler"), ("vague", VAGUE, "Vague words, give the number or date")):
        found = sorted({m.group(0) for rx in patterns for m in re.finditer(rx, lower)})
        if found:
            add(name, "%s: %s." % (label, ", ".join('"%s"' % f for f in found)))
    found = TIME.search(prose)
    if found:
        add("times", "A UTC or 24-hour time: \"%s\". Write the user's local time with AM or PM." % found.group(0))
    refs = sorted({"#" + n for n in BARE_REF.findall(own) if not any(re.search(r"/%s(?:\b|$)" % n, u) for u in urls)})
    if refs:
        add("links", "A reference without its full URL: %s." % ", ".join(refs[:5]))
    return issues


def main():
    if not lib.flag("reply_style"):
        return 0
    data = lib.read_input()
    path = data.get("transcript_path")
    if not path or not os.path.isfile(path):
        return 0
    skip = {s.strip().lower() for s in lib.option("reply_skip", "times, links").split(",")}
    issues = check(
        last_reply(path, data.get("prompt") or ""), skip,
        lib.number("reply_max_words", 25), lib.number("reply_max_sentences", 6),
    )
    if issues:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": "Style check of your previous reply, from the user's agent-guards plugin. Do not "
            "repeat these problems in this reply:\n- %s\nDo not mention this check unless the user asks about it."
            % "\n- ".join(issues),
        }}))
    return 0


if __name__ == "__main__":
    lib.run(main)
