# Set it up

The script `install.py` sets up 3 parts for Claude Code: the plugin with its guards, a status line and a file with
working rules. It shows the parts first, and it changes nothing before you type `y`.

## What you need

- [Claude Code](https://code.claude.com/docs/en/setup). If the script says that it is too old, run `claude update`.
- [Git](https://git-scm.com). Claude Code gets the plugin with it.
- Python 3.9 or newer. The command `python3` must work in your terminal.
- Optional: the [GitHub CLI](https://cli.github.com), signed in. The pull request guard uses it to find open pull requests that change the same files.

## On a Mac or Linux

1. Open a terminal.
2. Run this command:

   ```sh
   python3 -c "$(curl -fsSL https://raw.githubusercontent.com/urazalievf/agent-guards/main/install.py)"
   ```

3. Read the list, then type `y`. The last lines tell you that each part is on and that a test of one guard passed.
4. Restart Claude Code.

On a Mac with no Python, macOS asks to install the command line tools. Accept, wait for the end, then run the command
again.

## On Windows

1. If `python3` does not work in PowerShell, get the Python install manager from [python.org](https://www.python.org/downloads/) or the Microsoft Store. Then open a new PowerShell window.
2. Run these 2 lines:

   ```powershell
   irm https://raw.githubusercontent.com/urazalievf/agent-guards/main/install.py -OutFile "$env:TEMP\agent-guards-install.py"
   python3 "$env:TEMP\agent-guards-install.py"
   ```

3. Read the list, then type `y`.
4. Restart Claude Code.

The older Python installer adds only the commands `python` and `py`. The guards need `python3`, so use the install manager.
The focus guard has no effect on Windows, and the script leaves its rules out. These steps are not tested on a Windows
computer yet. If a step fails, please [open an issue](https://github.com/urazalievf/agent-guards/issues).

## On a work computer

Use the same command as above. It copies nothing from your other computer: no sign-in, no history and no project. Think
about these points first:

- **Your company can block it.** An administrator can block plugins or hooks. The script then stops, or it writes a note. Ask the administrator to permit the marketplace `urazalievf/agent-guards`.
- **A busy team repo moves all day.** The pull request guard stops each push while the branch is behind its base. In a repo with more than 2 people, leave it out: `--without pr`.
- **Some companies want the AI credit line.** Then leave the publish guard out: `--without publish`.
- **You can already have your own setup.** The script keeps your status line, your `CLAUDE.md` and all your other settings.

To leave out 2 parts on a Mac or Linux, put them at the end:

```sh
python3 -c "$(curl -fsSL https://raw.githubusercontent.com/urazalievf/agent-guards/main/install.py)" --without pr,publish
```

On Windows, put the same text after the second line.

### With no access to GitHub

1. On a computer with access, open [the repo](https://github.com/urazalievf/agent-guards), select Code, then Download ZIP.
2. Move the file to the work computer in a way that your company permits.
3. Unpack it in a folder that stays there. Claude Code reads the plugin from that folder.
4. In that folder, run `python3 install.py --from .`

## Leave parts out

Add `--without` and a comma list. These are the parts:

| Part | What you leave out |
| --- | --- |
| `focus` | The focus guard and its rules |
| `pr` | The pull request guard and its rules |
| `publish` | The publish guard and its rules |
| `reply` | The reply style check and its rules |
| `status-line` | The status line |
| `rules` | The file with working rules |

If a part is on already and you run the script again with `--without`, the script turns that guard off. It does not remove
a status line or a rules file that is there. To remove them, use `--undo`.

## Read it before you run it

```sh
git clone https://github.com/urazalievf/agent-guards.git
cd agent-guards
less install.py
python3 install.py
```

The script in the clone gets the plugin from GitHub. To use the files of the clone, add `--from .`

## For a team

Put this in `.claude/settings.json` of a repo. Claude Code then offers the plugin to each person who opens the repo and
trusts the folder.

```json
{
  "extraKnownMarketplaces": {
    "urazalievf": {
      "source": { "source": "github", "repo": "urazalievf/agent-guards" }
    }
  },
  "enabledPlugins": {
    "agent-guards@urazalievf": true
  }
}
```

At the start only the focus guard is on. Each person turns on more checks with
`/plugin configure agent-guards@urazalievf`.

## Your own version

1. Fork the repo.
2. Change `extras/rules.md`, or the guards in `scripts/`.
3. On each computer, run the script with `--from <your name>/agent-guards`.

If you change a guard, raise the version in `.claude-plugin/plugin.json`. Claude Code updates a plugin only when that
number changes.

## Update

Run the same command again. It gets the newest version, and it keeps the settings that you changed. It also keeps a rules
file that you changed.

If you used the ZIP file, download the new one, unpack it, and run `python3 install.py --from .` in the new folder. Then
you can delete the old folder. In the same way you can change from a folder to GitHub, or to your fork.

To update only the plugin:

```sh
claude plugin marketplace update urazalievf
claude plugin update agent-guards@urazalievf
```

## Remove it

```sh
python3 -c "$(curl -fsSL https://raw.githubusercontent.com/urazalievf/agent-guards/main/install.py)" --undo
```

On Windows, put `--undo` after the second line. This removes the plugin, its settings, its status line and its rules file.
A rules file that you changed stays, and the script tells you where it is.
