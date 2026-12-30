# Correct a problem

## The script stops

| It says | Do this |
| --- | --- |
| `Claude Code is not on this computer` | [Install Claude Code](https://code.claude.com/docs/en/setup). If it is there, open a new terminal, because the old one does not know the command `claude`. |
| `This Claude Code is too old` | Run `claude update`, then run the script again. |
| `Claude Code needs git to get the plugin` | Install [Git](https://git-scm.com), then open a new terminal. |
| `The guards run with the command python3, and it does not work here` | Install [Python](https://www.python.org/downloads/). On Windows use the install manager, because the older installer has no `python3`. |
| `settings.json is not valid JSON` | Open the file at the line in the message and correct it. A comma at the end of a list is the usual cause. |
| `Claude Code could not do ...` with `not in the allowed marketplace list` or `blocked by enterprise policy` | Your company controls the plugins. Ask the administrator to permit `urazalievf/agent-guards`. |
| `The plugin from ... is older than this script` | You use `--from` with an old copy or an old fork. Update it, then run the script again. |
| `This needs your answer, and there is no terminal` | Run it in a terminal, or add `--yes`. |

On a Mac, `curl` can fail with a certificate error when your company checks the network traffic. Then use
[the way with the ZIP file](setup.md#with-no-access-to-github).

## A guard does not stop a command

1. Restart Claude Code. An open session does not know a new plugin.
2. Run `claude plugin list`. The line `agent-guards@urazalievf` must say that the plugin is on.
3. In a session, run `/plugin configure agent-guards@urazalievf` and look at the check. With the plugin alone, only the focus guard is on.
4. In a session, run `/hooks`. The list must show the 3 guards at `PreToolUse`.
5. If `disableAllHooks` or `allowManagedHooksOnly` is on in a settings file, Claude Code does not run the guards. Your company can set this.

## A guard stops too much

- **You want to see the window:** tell Claude. It puts `FOCUS_OK=1` before the command.
- **Each push stops because the branch is behind:** turn off `pr_behind_base`. It is made for a repo with 1 or 2 people.
- **The text needs a long dash or an emoji:** turn off `publish_no_dashes` or `publish_no_emojis`.
- **The project wants the AI credit line:** turn off `publish_no_ai_credit`.
- **The reply style check is too strict:** put the names of the checks in `reply_skip`, for example `vague, paragraphs`.

If a guard stops a command that is correct, please [open an issue](https://github.com/urazalievf/agent-guards/issues) with
the text of the command. Remove private names, paths and keys first.

## The status line does not show

- The script leaves a status line that you already have. To use this one, remove the `statusLine` block from `~/.claude/settings.json`, then run the script again.
- In a new session it shows nothing until the first reply.

## Each check runs 2 times

You have the same check as a hook in `~/.claude/settings.json`. Remove that hook, or turn the check off in the plugin.

## Remove all of it

Run the script with `--undo`. If the script does not work, do these steps:

1. Run `claude plugin uninstall agent-guards@urazalievf`.
2. Run `claude plugin marketplace remove urazalievf`.
3. Remove the `statusLine` block from `~/.claude/settings.json` if it names `agent-guards-statusline.py`.
4. Delete `~/.claude/agent-guards-statusline.py` and `~/.claude/rules/agent-guards.md`.
