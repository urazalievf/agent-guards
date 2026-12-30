# How it works

![The path of a command. Claude Code wants to run a command, and the guards read it first. If it follows the rules, your computer runs it. If it breaks a rule, the reason goes back and Claude runs a better command.](images/how-it-works.png)

## Before a command

Claude Code runs [hooks](https://code.claude.com/docs/en/hooks) at fixed moments. This plugin uses 2 of them.

1. Claude wants to run a shell command.
2. Claude Code starts the 3 guards and gives them the text of the command. The command does not run yet.
3. Each guard reads the text. If a guard finds a problem, it ends with exit code 2 and writes the reason.
4. Claude Code does not run the command. It gives the reason to Claude.
5. Claude runs a better command, and the guards read that one too.

This is the answer of the focus guard to `open -a Safari`:

```
focus-guard: `open -a Safari` brings the app to the front. Add -g: `open -g ...`.
The user works on this Mac: a window must open in the background. Only if the user asked in this
session to see the window in front, put FOCUS_OK=1 before the command.
```

## After a reply

The reply style check runs when you send a message. It reads the last reply in the session file on your computer. If it
finds a problem, it adds a short list for Claude to your message. Your message always goes through.

## Why there are rules and guards

The [working rules](reference.md#the-working-rules) tell Claude what you want before it writes a command. Most of the time
that is enough. The guards stop the other cases. Without the rules, Claude learns each rule only when a guard stops it, and
that costs one more step.

## What the guards can't see

- **A program that hides what it does.** The guards read the text of a command. They read scripts in a temporary folder, but not each program that a command starts.
- **2 steps in 1 command.** The pull request guard runs before the full command. If one command rebases and then pushes, the guard sees the old state and stops it. Use 2 commands.
- **Other languages.** The word lists of the reply style check are in English.
- **A new form of the session file.** The reply style check and the status line read a file of Claude Code whose form can change. The check then stays silent.

A guard lets a command through if it can't read it, or if the guard has an error. A broken guard must not stop your work.

## The files

| Path | What it is |
| --- | --- |
| `.claude-plugin/` | The name, the version and the settings of the plugin |
| `hooks/hooks.json` | Which guard runs at which moment |
| `scripts/` | The 4 guards and the code that they share |
| `extras/` | The status line and the working rules |
| `install.py` | The script that sets up all parts |
| `tests/` | The tests. They give each command to a guard as text and never run it, so no window opens. |
