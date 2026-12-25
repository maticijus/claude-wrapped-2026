# Claude Wrapped 2026

I asked Claude Code to make a "Wrapped" of my year with it, in the style of a music app year-end recap. It read its own logs on my machine and built a page of 15 story cards with narration and music. It was not kind.

This repository holds the result and the prompt, so you can make your own.

## Make your own

The prompt is in [`wrapped-command.md`](wrapped-command.md). Two ways to use it:

1. Paste the text into Claude Code.
2. Save the file as `~/.claude/commands/wrapped.md` and type `/wrapped`.

Your usage is counted from files on your own machine. Two things come from outside: current API prices, and your pull request counts through the `gh` command. The prompt tells Claude not to send your prompts or file contents anywhere.

Sound is optional. It needs your own text-to-speech key in your environment and your own choice of voices. No key of mine is in this repository, and the scripts read keys from the environment only.

## About the voices

The narration uses 11 voices. They are the voices I used in my own projects during 2026, so this recap is read by the same cast that worked with me all year. The voice ids are in [`script.json`](script.json). If you build your own, pick voices from your own account.

## What is here

| Path | What it is |
|---|---|
| `wrapped-command.md` | The prompt, ready to use as a slash command |
| `index.html` + `audio/` | My finished page. Download the repository and open `index.html` in a browser |
| `video/` | The same story as vertical video: a 2 minute cut and the full 5 minutes 40 seconds |
| `script.json` | Narration text and the voice for each card |
| `*.py` | The scripts Claude wrote for my run, with private names removed. Reference only |

The scripts will not run as they are. They read a `stats.json` built from my own logs, which stays private because it holds project names, and two more working files that are not here. The prompt is the way to repeat this, not the scripts.

## About the numbers

- 11,430 typed prompts between 4 April and 25 December 2026. This one is a plain count.
- About 60,000 dollars of tokens at API list prices. I pay a flat subscription, so I never paid this. 25,261 dollars of it is counted from logs. The rest is rebuilt from two older usage reviews and from how active I was, because Claude Code deletes old transcripts on a timer (`cleanupPeriodDays`).
- About 85 billion tokens, of which 31 billion are counted.
- Tool and agent counts are floors. Some months have no tool log.

`estimate.py` shows how the estimated part was built.
