---
description: Build a "Wrapped" year in review of your own Claude Code usage as one HTML page
---

Build a "Claude Code Wrapped" for my year: one self-contained HTML page of full-screen story cards that I tap through, in the style of a music app year-end recap. Count everything from the files on this machine. Do not send my prompts or file contents anywhere.

## 1. Count

Write one Python script (standard library only) that reads these and writes `stats.json`:

- `~/.claude/history.jsonl`: every prompt I typed, with timestamp and project. This file is never pruned, so use it for anything that covers the whole year: prompts, active days, longest streak, prompts per hour and weekday, slash commands, words I use a lot ("go", "please", "thanks"), prompts per active day for each month.
- `~/.claude/projects/**/*.jsonl`: session transcripts. Claude Code deletes these after `cleanupPeriodDays` (default 30), so they cover only the recent weeks. Use them for tokens, tool calls, models and subagents, and print the first and last date you found.
- `~/.claude/stats-cache.json`, if it exists: older daily token totals.

Rules that matter:

- An assistant message is written once per content block. Count token usage once per `message.id` and tool calls once per `tool_use` id, or every total comes out several times too high.
- Fix a cutoff time at the start and ignore anything newer. This session writes to the same files while you count.
- Every number on a card must come from `stats.json`. If a period has no data, say so on the card. Never estimate without labelling it.
- Dollar value: multiply tokens by the current API list prices per model and token kind (input, output, cache read, cache write). Look the prices up, do not use remembered ones. Label it "at API list prices".
- If `gh` is logged in, count my merged pull requests per month (`gh search prs --author=@me --merged`) and compute prompts per merged pull request per month. That is the efficiency card.

## 2. Write

Ten to fifteen cards, one finding each, two or three spoken sentences per card. The narrator is the assistant itself: dry, teasing, fond of me. Every joke has to be true. Suggested cards: first day and streak, prompts and the hour I never work, tokens, the bill, top tools, models, agents, my manners, rate limits, how my usage changed from the first month to the last, a scorecard (effectiveness = work that landed, efficiency = effort per landed change), and a personality type to close.

Label each card with the period it covers. Do not put a December number under a "this year" heading.

## 3. Build

One `index.html`, no build step, no external scripts: a 9:16 stage, a progress bar with one segment per card, tap right for next and left for back, one large number per card with a small chart where it helps.

Optional sound, only if I have a text-to-speech key in my environment: one voice clip per card and one instrumental track looped quietly underneath. Start audio on the first tap, advance when a clip ends, and show the spoken sentence as a subtitle. Transcribe each clip back and compare it with the script, because voices misread large numbers.

## 4. Check

Have a fresh subagent that did not write the cards recompute every number on them from the raw files and report mismatches. Fix what it finds, then give me the path to `index.html` and a list of what the numbers do not cover.
