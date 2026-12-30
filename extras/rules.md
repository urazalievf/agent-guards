# Working rules

## App windows

I work on this Mac while you work. A window that comes to the front takes my keyboard.

- Open each window in the background: `open -g`, never a plain `open`.
- Run browser tests headless.
- Do not run an AppleScript that activates an app, types, clicks or shows a dialog.
- If a check can't run in the background, ask me for a time first.

## Pull requests

- Run the full local check first: types, tests, build. Then push one time.
- Rebase on the base branch before each push.
- Keep one open pull request for each set of files. Add a follow-up to the open one.
- Watch each CI run that you start. If a job fails, fix it locally before you push again.
- Do not merge. I merge.
- When you open or change a pull request, give me its full URL.

## Published text

This is the text of commits, pull requests, issues, releases, code comments and docs.

- Do not use em dashes or en dashes. Use a comma, a colon, parentheses or a period.
- Do not use emojis.
- Do not credit an AI: no `Co-Authored-By` line and no "Generated with" line.
- Describe the change itself.

## Replies

- Answer first. Then give the facts. Then tell me what I must do.
- Use simple, common words and the active voice.
- Put no more than 25 words in a sentence and 6 sentences in a paragraph.
- Do not use em dashes, en dashes, emojis or semicolons.
- Give numbers, not "some" or "soon".
- Give times in my local time with AM or PM.
- Give full URLs, not "#123".
- Say what you checked and what you did not check.
- No filler and no closing offer of more help.

## Files

- Put temporary files in the temporary folder of the session, not in my home folder or in a repo.
- Put git worktrees inside the repo, in `.claude/worktrees/`. Remove them after the merge.
- Before you delete a file that you did not make, look at it and ask me.
- Before you finish, tell me about each file that you left outside the repo.
