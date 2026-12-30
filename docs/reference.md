# Reference

[The guards](#the-guards) · [Settings](#settings) · [The status line](#the-status-line) ·
[The working rules](#the-working-rules) · [The script](#the-script)

## The guards

### Focus guard

It works only on macOS. It stops these commands:

| Command | What Claude runs instead |
| --- | --- |
| `open` without `-g` | `open -g` |
| A direct start of `<name>.app/Contents/MacOS/<name>`, except with `--headless`, `--version` or `--help` | `open -g -n --stdout <log> <path>.app --args ...` |
| `osascript` that activates an app, types, clicks or shows a dialog | The step without it |
| A browser test with a window: `--headed`, `--ui`, `--debug`, `PWDEBUG`, `headless: false`, `playwright codegen` | A headless browser |
| `cliclick` | The step without it |
| With `focus_scan_apps`: an app outside `/Applications` whose code puts its own window in front | A mode of the app that keeps its window in the background |

It also reads a script in a temporary folder that the command runs.

To let one command through, Claude puts `FOCUS_OK=1` before it. The guard tells Claude to do this only when you asked to
see the window.

### Pull request guard

It checks `git push` and `gh pr create`.

| Setting | It stops the push when |
| --- | --- |
| `pr_behind_base` | The branch is behind the base branch on GitHub. Claude rebases in one command, runs the checks again, then pushes. |
| `pr_file_overlap` | Another open pull request changes one of the same files, so one of the two can conflict |

It lets a push through when it can't check it: no repo, no `origin`, no network, no `gh`, or a push of the base branch.
Both checks fit a repo with 1 or 2 people. In a busy repo the base branch moves all day, and they stop too many pushes.

### Publish guard

It checks the text of `git commit`, `git tag` and `gh pr|issue|release create|edit|comment|review`. It also reads the
files that `-F`, `--file`, `--body-file` and `--notes-file` name.

| Setting | It finds |
| --- | --- |
| `publish_no_dashes` | Em dashes and en dashes |
| `publish_no_emojis` | Emojis |
| `publish_no_ai_credit` | Lines and trailers that credit an AI for the work |

### Reply style

It never stops a message. It reads the last reply of Claude, and it gives Claude a list of the problems with your next
message. A clean reply adds nothing. It does not check code, link targets or URLs.

| Check | It finds |
| --- | --- |
| `dashes` | Em dashes and en dashes |
| `emojis` | Emojis |
| `semicolons` | Semicolons in a sentence |
| `sentences` | Sentences with more words than `reply_max_words` |
| `paragraphs` | Paragraphs with more sentences than `reply_max_sentences` |
| `words` | Words with a simpler form, such as "utilize", and the words in `reply_words` |
| `filler` | Phrases such as "hope this helps" |
| `vague` | Words such as "soon", where a number or a date is better |
| `times` | Times in UTC or GMT, and times in the form `2026-12-29T15:22` |
| `links` | A number such as "#123" with no full URL |

## Settings

In a session, run `/plugin configure agent-guards@urazalievf`. "Plugin only" is the value when you install the plugin
without the script.

| Setting | Plugin only | With the script | Effect |
| --- | --- | --- | --- |
| `focus_guard` | on | on | The focus guard |
| `focus_scan_apps` | off | on | Also stops an app outside `/Applications` that puts its own window in front |
| `pr_behind_base` | off | on | Stops a push while the branch is behind |
| `pr_file_overlap` | off | on | Stops a push when another open pull request changes the same files |
| `publish_no_dashes` | off | on | Stops em dashes and en dashes |
| `publish_no_emojis` | off | on | Stops emojis |
| `publish_no_ai_credit` | off | on | Stops AI credit lines |
| `reply_style` | off | on | The reply style check |
| `reply_max_words` | 25 | 25 | The most words in a sentence, from 5 to 100 |
| `reply_max_sentences` | 6 | 6 | The most sentences in a paragraph, from 1 to 30 |
| `reply_skip` | `times, links` | `none` | A comma list of the checks to skip, or `none` |
| `reply_words` | empty | empty | More words to replace, for example `robust=strong, seamless=smooth` |

You can also set a value from the terminal. The other values stay.

```sh
claude plugin install agent-guards --marketplace urazalievf/agent-guards --config reply_max_words=20
```

## The status line

```
ctx 84k | step ~8k | cache 52m left
```

| Part | Meaning |
| --- | --- |
| `ctx 84k` | The size of the context, in tokens |
| `step ~8k` | The cost of one more step, in tokens. It is about 10% of the context, because a read from the cache costs about 10% of a normal token. |
| `cache 52m left` | The time until the prompt cache ends. After that, the next message costs the full context again. |
| `new task? /clear` | The context is large. If you start a new task, clear it. |

A plugin can't set a status line, so the script does it. These options go after the file name in
`~/.claude/settings.json`:

| Option | Effect |
| --- | --- |
| `--cache-minutes N` | How long your prompt cache lives. Without it, the status line finds 60 or 5 minutes in the session. |
| `--clear-at N` | Show `new task? /clear` from this number of tokens. The default is 150000. |

To set it up by hand, copy [extras/statusline.py](../extras/statusline.py) to `~/.claude/agent-guards-statusline.py`, then
add this to `~/.claude/settings.json`:

```json
"statusLine": {
  "type": "command",
  "command": "python3 ~/.claude/agent-guards-statusline.py",
  "refreshInterval": 60
}
```

## The working rules

The file is `~/.claude/rules/agent-guards.md`, and Claude Code reads it in each project.
[extras/rules.md](../extras/rules.md) is the source. It has 5 sections:

| Section | The script leaves it out when |
| --- | --- |
| App windows | The focus guard is off, or the computer is not a Mac |
| Pull requests | The pull request guard is off |
| Published text | The publish guard is off |
| Replies | The reply style check is off |
| Files | Never |

The first line of the file has a check number. If you change the file, the number does not fit, and updates leave your file
alone. To get the newest rules again, delete the file and run the script.

## The script

| Option | Effect |
| --- | --- |
| no option | Show the changes, ask, then set up or update all parts |
| `--without <parts>` | Leave parts out: a comma list of `focus`, `pr`, `publish`, `reply`, `status-line`, `rules` |
| `--from <source>` | Get the plugin from your fork (`owner/repo`) or from a folder |
| `--yes` | Do not ask |
| `--undo` | Remove the plugin, its settings, its status line and its rules file |

The script uses the folder in `CLAUDE_CONFIG_DIR` if you set that variable. If not, it uses `~/.claude`.

| File | What the script does with it |
| --- | --- |
| `settings.json` | Claude Code writes the plugin settings. The script adds the `statusLine` block only if there is none. |
| `agent-guards-statusline.py` | The script writes it |
| `rules/agent-guards.md` | The script writes it, unless you changed it |
