# Agent Guards

Hooks for Claude Code that stop a command before it gets in your way.

I work on my Mac while agent sessions run. One day, test apps came to the front 23 times in 66
minutes, and each one took my keyboard. A rule in `CLAUDE.md` did not stop it, because a rule is
only a request. A hook is a check in code: it blocks the command and tells Claude what to run instead.

| Guard | What it does | Default |
|---|---|---|
| **Focus** (macOS) | Blocks commands that bring a window to the front: `open` without `-g`, a direct start of an app, headed browser tests, `osascript` that types or clicks | On |
| **Pull request** | Blocks a push while the branch is behind its base, or while another open pull request changes the same files | Off |
| **Publish** | Blocks commits, tags, pull requests, issues and releases with em dashes, emojis or AI credit lines | Off |
| **Reply style** | Checks each reply for long sentences, filler and vague words, and lists the problems for the next reply | Off |

## Install

```sh
claude plugin marketplace add urazalievf/agent-guards
claude plugin install agent-guards@urazalievf
```

Then start a new session. You need `python3`. The check for the same files also needs the
[GitHub CLI](https://cli.github.com), signed in.

To test the focus guard, ask Claude to run `open -a Calculator`. The guard blocks it, and Claude
runs `open -g -a Calculator` instead.

## Settings

In a session, run `/plugin configure agent-guards@urazalievf`. You can also set them when you
install, for example `--config pr_behind_base=true`.

| Setting | Default | Effect |
|---|---|---|
| `focus_guard` | on | The focus guard |
| `focus_scan_apps` | off | Also blocks an app outside `/Applications` whose code puts its own window in front. `open -g` does not stop such an app. |
| `pr_behind_base` | off | Blocks a push while the branch is behind the base branch |
| `pr_file_overlap` | off | Blocks a push if another open pull request changes the same files |
| `publish_no_dashes` | off | Blocks em dashes and en dashes |
| `publish_no_emojis` | off | Blocks emojis |
| `publish_no_ai_credit` | off | Blocks AI credit lines and trailers |
| `reply_style` | off | The reply style check |
| `reply_max_words` | 25 | The most words in a sentence |
| `reply_max_sentences` | 6 | The most sentences in a paragraph |
| `reply_skip` | `times, links` | Checks to skip: `dashes`, `emojis`, `semicolons`, `sentences`, `paragraphs`, `words`, `filler`, `vague`, `times`, `links` |
| `reply_words` | empty | More words to replace, for example `robust=strong, seamless=smooth` |

The two pull request checks fit a repo with 1 or 2 people. In a busy team repo the base branch
moves all day, and they block too many pushes.

## When you want the window

Tell Claude that you want to see it. Claude then puts `FOCUS_OK=1` before the command, and the
guard lets it through.

## Limits

- The guards read the text of Bash commands. They catch habits, not a program that tries to hide
  what it does. This is not a security tool.
- A guard lets a command through if it can't read it, or if the guard itself has an error.
- The pull request guard runs before the command. Rebase in one command, then push in the next one.
- The reply style check reads the session transcript. The transcript format can change between
  Claude Code versions, and the check then stays silent.
- The word lists are in English.

## Privacy

The plugin sends no data to me or to any service of mine. The pull request guard runs `git fetch`
and `gh pr list` in your repo, and only if you turn it on. The other guards do not use the network.

## Extra: a status line

[extras/statusline.py](extras/statusline.py) shows the context size, the cost of one step and the
time left on the prompt cache:

```
ctx 84k | step ~8k | cache 52m left
```

A plugin can't set your status line. Copy the file to `~/.claude/`, then add this to
`~/.claude/settings.json`:

```json
"statusLine": {
  "type": "command",
  "command": "python3 ~/.claude/statusline.py --cache-minutes 60",
  "refreshInterval": 60
}
```

If your prompt cache lives 5 minutes, write `--cache-minutes 5`.

## Test

```sh
python3 -m unittest discover tests
```

The tests give each command to a guard as text and never run it, so no window opens.

## Contact

For a bug or a question, write to [contacts@feruzurazaliev.com](mailto:contacts@feruzurazaliev.com).

## License

[MIT](LICENSE)
