# Security

## Report a problem

Do not open a public issue for a security problem. Write to
[contacts@feruzurazaliev.com](mailto:contacts@feruzurazaliev.com).

Tell which version you use, what a person can do with the problem, and the steps to see it. Do not send a real key or a
private file.

Only the newest version gets corrections.

## What the design accepts

Agent Guards is not a security tool. It stops habits, not an attack:

- A command that hides what it does can get past a guard.
- A guard lets a command through if it can't read it.

These are security problems:

- A guard or the script runs a part of the text that it checks.
- The plugin sends data to a place that [Safety and privacy](README.md#safety-and-privacy) does not name.
- The script changes or removes a file that is not in [this list](docs/reference.md#the-script).
