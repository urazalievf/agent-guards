# Send a change

Thank you for your help. These steps keep a change easy to check.

## Before you start

- For a fault, open an issue. Tell your system, the version of Claude Code (`claude --version`), the text of the command, and what the guard said.
- For a new check, open an issue first. Agent Guards stays small on purpose.
- Do not put a key, a private name or a path of your company in an issue.

A test on a Windows or Linux computer is a large help. Tell what worked and what did not.

## Make the change

1. Fork the repo and make a branch.
2. Write a test that fails without your change.
3. Make the change. Use only the standard library of Python.
4. Run `python3 -m unittest discover tests`. All tests must pass.
5. Try it in Claude Code: `python3 install.py --from .` installs your copy. To keep your own setup as it is, set `CLAUDE_CONFIG_DIR` to an empty folder first.
6. Open a pull request against `main`. Tell what changed, how you checked it, and on which system.

## Rules for the code

- A guard that can't read a command lets it through. A guard must never stop the work because of its own error.
- A new check is off at the start, and it has a setting.
- The message of a guard says what is wrong and what to run instead.
- A guard uses no network, except the pull request guard.
- Use short sentences and simple words in the messages and the documents.
