# Changes

The version is `MAJOR.MINOR.PATCH`, with a fourth number for a bug fix.

## 0.2.0 (2026-12-29)

- New: `install.py` sets up the plugin with its settings, the status line and the working rules with one command. It also updates and removes them, and it can use a folder or a fork.
- New: a file with working rules for Claude, `extras/rules.md`.
- New: the guards also check the commands of the PowerShell tool on Windows.
- New: the status line finds the life of your prompt cache (60 or 5 minutes) in the session.
- Fix: text with letters outside ASCII is read as UTF-8 on each computer.
- New documents: the guide, the setup, the reference, how it works, and a page to correct problems.

## 0.1.0 (2026-12-27)

- The first version: the focus guard, the pull request guard, the publish guard and the reply style check.
