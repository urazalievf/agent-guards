# Agent Guards

Your rules for Claude Code, checked before each command runs. The guards keep windows behind your work, stop a push that
will conflict, and keep long dashes, emojis and AI credit lines out of what you publish. One command sets up all of it
on each of your computers.

![A road checkpoint. The command "open -a Safari" stops at the striped barrier because it takes your keyboard. The guard says "Add -g", and "open -g -a Safari" goes through because it opens behind your work.](docs/images/hero.png)

[Set it up](#set-it-up) · [What it does](#what-it-does) · [Use it at work](docs/setup.md#on-a-work-computer) ·
[Safety and privacy](#safety-and-privacy) · [FAQ](#faq) · [The guide](docs/README.md)

## Why Agent Guards

I work on my Mac while agent sessions run. One day, test apps came to the front 23 times in 66 minutes, and each one
took my keyboard. My `CLAUDE.md` had a rule against it.

- **A rule is a request. A guard is a check.** Claude can forget a rule in a long session. A guard is code that runs before each command.
- **Claude corrects the command itself.** The guard tells Claude what is wrong and what to run instead. You do not have to answer.
- **It moves with you.** The guards, the status line and the working rules come from one command, on each computer.

## What it does

![Four lanes. Each lane shows a command that Claude wants to run, the answer of the guard, and the better command that Claude runs then.](docs/images/guards.png)

| Part | What you get |
| --- | --- |
| Focus guard (macOS) | It stops commands that bring a window to the front: `open` without `-g`, a direct start of an app, a browser test with a window, an AppleScript that types or clicks |
| Pull request guard | It stops a push while the branch is behind its base, or while another open pull request changes the same files |
| Publish guard | It stops commits, tags, pull requests, issues and releases with long dashes, emojis or AI credit lines |
| Reply style | It checks each reply for long sentences, filler and vague words, and gives Claude the list with your next message |
| Status line | The context size, the cost of one step and the time left on the prompt cache |
| Working rules | A short file that tells Claude how you work, so that it does the right thing before a guard has to stop it |

You can leave out each part.

## Set it up

You need [Claude Code](https://code.claude.com/docs/en/setup), Git and Python 3.9 or newer.

**Mac or Linux:** open a terminal and run this.

```sh
python3 -c "$(curl -fsSL https://raw.githubusercontent.com/urazalievf/agent-guards/main/install.py)"
```

**Windows:** open PowerShell and run these 2 lines.

```powershell
irm https://raw.githubusercontent.com/urazalievf/agent-guards/main/install.py -OutFile "$env:TEMP\agent-guards-install.py"
python3 "$env:TEMP\agent-guards-install.py"
```

The script shows what it will change, and then it asks. Type `y`, then restart Claude Code.

![A terminal. The script lists 3 parts: the plugin with its guards, the status line and the file with working rules. After the answer "y", it reports that each part is on and that a test of the publish guard passed.](docs/images/setup.png)

- **To see it work,** ask Claude to make a commit with a long dash in the message. The guard stops it, and Claude writes the message again. On a Mac you can also ask it to run `open -a Calculator`.
- **To update,** run the same command again. It keeps the settings that you changed.
- **To leave parts out,** add for example `--without pr,rules` at the end.
- **To remove all of it,** add `--undo` at the end.

### Only the plugin

This installs the guards with no status line and no rules file. Only the focus guard is on at the start.

```sh
claude plugin install agent-guards --marketplace urazalievf/agent-guards
```

[docs/setup.md](docs/setup.md) has the steps for a work computer, a team and a computer with no access to GitHub.

## How it works

![The path of a command. Claude Code wants to run a command, and the guards read it first. If it follows the rules, your computer runs it. If it breaks a rule, the reason goes back and Claude runs a better command.](docs/images/how-it-works.png)

Claude Code has hooks: programs that it runs at fixed moments. Before each shell command, it gives the text of the
command to the guards. A guard that finds a problem stops the command and gives Claude the reason.
[docs/how-it-works.md](docs/how-it-works.md) has the details.

## Change the settings

In a session, run `/plugin configure agent-guards@urazalievf`. You can turn each check on or off, change the longest
sentence, and add your own words to replace. [docs/reference.md](docs/reference.md#settings) lists the 12 settings.

**When you want to see a window,** tell Claude. It then puts `FOCUS_OK=1` before the command, and the focus guard lets it
through.

## Safety and privacy

- **No data goes to me.** The plugin has no server, no account and no statistics.
- **Only the pull request guard uses the network.** It runs `git fetch` and `gh pr list` in your repo, with your own sign-in.
- **The script changes 3 things in `~/.claude`:** the plugin settings, one status line and one rules file. It leaves a status line that you already have, and a rules file that you changed.
- **It has no dependencies.** The guards and the script use only the standard library of Python. You can read each file before you run it.
- **This is not a security tool.** The guards catch habits. They do not stop a program that hides what it does.

## FAQ

**Can I use it on my work computer?**
Yes, if your company permits plugins in Claude Code. A company can block plugins or hooks, and the script then tells you.
[On a work computer](docs/setup.md#on-a-work-computer) shows which parts to leave out in a busy team repo.

**Does it work on Windows and Linux?**
The pull request guard, the publish guard, the reply style check, the status line and the rules do not depend on macOS.
The focus guard works only on a Mac. I use it on a Mac and have not tested it on a Windows or Linux computer.

**Does it slow Claude down?**
The focus guard and the publish guard only read text. The pull request guard asks GitHub before a push. It waits 60 seconds
at most, then it lets the push through.

**What if a guard is wrong?**
Turn that check off in the settings. If a guard can't read a command, or has an error itself, it lets the command through.

**Can I put my own rules in it?**
Yes. Change `~/.claude/rules/agent-guards.md`: updates leave a changed file alone. For the same rules on each computer,
[make a fork](docs/setup.md#your-own-version).

**Why does it ask Claude to leave out the AI credit?**
I publish under my own name. If your company or a project wants the credit line, add `--without publish`, or turn off
`publish_no_ai_credit`.

## Help

[docs/troubleshooting.md](docs/troubleshooting.md) has the usual problems. For a bug or an idea,
[open an issue](https://github.com/urazalievf/agent-guards/issues) or write to
[contacts@feruzurazaliev.com](mailto:contacts@feruzurazaliev.com). To send a change, read
[CONTRIBUTING.md](CONTRIBUTING.md). [CHANGELOG.md](CHANGELOG.md) lists each version.

## License

[MIT](LICENSE)
